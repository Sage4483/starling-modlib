#!/usr/bin/env python3
"""Frontier's world map: one finger drags the picture, two fingers zoom it.

`android_menu_touch` hands the map screen to `picture_touch` before its own gestures (a drag
turning into a wheel, a row's tap) ever see the finger, so the map never receives two ideas of
what a finger means. Nothing of the map's old control is kept: no drag flag, no key pans it,
and no finger reaches it as a wheel except the pinch this adds.
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
FILE = ROOT / "crates/sunrise-client-gameplay/src/game/starling/mobile_controls/mod.rs"

FIELD = '    pub touch_shield: bool,\n'
FIELD_NEW = "    /// Frontier's map under the fingers (`picture_touch`).\n    pub picture: PictureTouch,\n    pub touch_shield: bool,\n"

HOOK = '        self.android_sync_pointer();\n        let point = [t.location.x as f32, t.location.y as f32];\n'
HOOK_NEW = "        self.android_sync_pointer();\n        let point = [t.location.x as f32, t.location.y as f32];\n        // Frontier's world map is a picture: the fingers go there before any menu gesture can\n        // read them as a scroll or a row's press.\n        if self.picture_touch(t, events, id) {\n            self.android_menu_touch_release(t.phase);\n            return;\n        }\n"

BLOCK = r"""// --- Frontier's world map: one finger drags the picture, two fingers zoom it. ---
//
// The map is a picture, not a list: nothing on it scrolls, and a finger never means "wheel"
// there. So the whole of its touch control lives here, and `android_menu_touch` hands the map
// screen to it before any of the menu gestures (a drag turning into a wheel, a row's tap) can
// see the finger. That is what keeps one idea of what a finger does on that screen.

/// The fingers on Frontier's map, and how far they have moved since the last frame.
#[derive(Default)]
pub(super) struct PictureTouch {
    /// Every finger down, where it is, in window pixels.
    fingers: Vec<(u64, [f32; 2])>,
    /// The first finger holds the left button down on the picture.
    down: bool,
    /// The point the last frame put the cursor on.
    at: Option<[f32; 2]>,
    /// How far apart the two fingers were last frame, and how much that changed since the
    /// last wheel step was sent: a pinch steps the zoom, it does not slide it.
    span: Option<f32>,
    pinch: f32,
}

impl crate::game::ClientGame<'_> {
    /// Deals with a touch on Frontier's map, and says whether it was the map's.
    ///
    /// One finger presses at once and then drags the picture one to one, whichever way it
    /// goes: no slop, no axis, no wheel. A second finger lets go of the button (so the
    /// picture stops following the first) and pinches: every 48 pixels the fingers move apart
    /// is one wheel step about the point between them, which the map zooms about, keeping what
    /// is under the fingers under them.
    fn picture_touch(
        &mut self,
        t: &Touch,
        events: &dyn super::event_loop::EventLoopCtl,
        id: WindowId,
    ) -> bool {
        const PINCH_STEP: f32 = 48.0;
        const WHEEL_STEP: f32 = 30.0;
        let map = self.mod_screen() == Some("frontier") && !self.client.mobile.ui.virtual_mouse;
        if !map {
            // The map closed under the fingers: let go of the picture, or the game would keep
            // a button down on whatever screen came next.
            self.picture_let_go(events, id, t.device_id);
            return false;
        }
        let point = [t.location.x as f32, t.location.y as f32];
        let ending = matches!(t.phase, TouchPhase::Ended | TouchPhase::Cancelled);
        {
            let p = &mut self.client.mobile.picture;
            match t.phase {
                TouchPhase::Started => {
                    p.fingers.retain(|(f, _)| *f != t.id);
                    p.fingers.push((t.id, point));
                }
                _ => match p.fingers.iter_mut().find(|(f, _)| *f == t.id) {
                    Some(f) => f.1 = point,
                    // A finger that was not the map's when it landed is not the map's now.
                    None => return true,
                },
            }
            if ending {
                p.fingers.retain(|(f, _)| *f != t.id);
            }
        }
        let mut go = None;
        let mut button = None;
        let mut wheel = 0.0f32;
        {
            let p = &mut self.client.mobile.picture;
            if p.fingers.len() >= 2 {
                // Two fingers: the picture holds still under neither of them and the pinch
                // zooms. The button goes up first, so a pan cannot ride along with the zoom.
                if p.down {
                    p.down = false;
                    button = Some(false);
                }
                let a = p.fingers[0].1;
                let b = p.fingers[1].1;
                let mid = [(a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0];
                let span = (a[0] - b[0]).hypot(a[1] - b[1]);
                let last = p.span.unwrap_or(span);
                p.span = Some(span);
                p.pinch += span - last;
                while p.pinch >= PINCH_STEP {
                    p.pinch -= PINCH_STEP;
                    wheel += WHEEL_STEP;
                }
                while p.pinch <= -PINCH_STEP {
                    p.pinch += PINCH_STEP;
                    wheel -= WHEEL_STEP;
                }
                p.at = Some(mid);
                go = Some(mid);
            } else if let Some((_, finger)) = p.fingers.first().copied() {
                p.span = None;
                p.pinch = 0.0;
                // The first finger presses where it landed: from there it drags the picture.
                if t.phase == TouchPhase::Started && !p.down {
                    p.down = true;
                    button = Some(true);
                }
                p.at = Some(finger);
                go = Some(finger);
            }
            if p.fingers.is_empty() {
                p.span = None;
                p.pinch = 0.0;
                p.at = None;
                if p.down {
                    p.down = false;
                    button = Some(false);
                }
            }
        }
        if let Some(at) = go {
            self.picture_cursor(events, id, t.device_id, at);
        }
        if let Some(down) = button {
            self.picture_button(events, id, t.device_id, down);
        }
        if wheel != 0.0 {
            self.handle_window_event(
                events,
                id,
                WindowEvent::MouseWheel {
                    device_id: t.device_id,
                    delta: MouseScrollDelta::PixelDelta(winit::dpi::PhysicalPosition::new(
                        0.,
                        f64::from(wheel),
                    )),
                    phase: TouchPhase::Moved,
                },
                InputOrigin::User,
            );
        }
        true
    }

    /// Puts the cursor at `at`, where the game's mouse would be under a finger.
    fn picture_cursor(
        &mut self,
        events: &dyn super::event_loop::EventLoopCtl,
        id: WindowId,
        device_id: winit::event::DeviceId,
        at: [f32; 2],
    ) {
        self.handle_window_event(
            events,
            id,
            WindowEvent::CursorMoved {
                device_id,
                position: winit::dpi::PhysicalPosition::new(f64::from(at[0]), f64::from(at[1])),
            },
            InputOrigin::User,
        );
    }

    /// Presses or lets go of the left button, as a finger on the picture would.
    fn picture_button(
        &mut self,
        events: &dyn super::event_loop::EventLoopCtl,
        id: WindowId,
        device_id: winit::event::DeviceId,
        down: bool,
    ) {
        self.handle_window_event(
            events,
            id,
            WindowEvent::MouseInput {
                device_id,
                button: MouseButton::Left,
                state: if down {
                    ElementState::Pressed
                } else {
                    ElementState::Released
                },
            },
            InputOrigin::User,
        );
    }

    /// Lets go of the picture when the map is gone, with the cursor where it was.
    fn picture_let_go(
        &mut self,
        events: &dyn super::event_loop::EventLoopCtl,
        id: WindowId,
        device_id: winit::event::DeviceId,
    ) {
        let (down, at) = {
            let p = &mut self.client.mobile.picture;
            let was = (p.down, p.at);
            p.fingers.clear();
            p.span = None;
            p.pinch = 0.0;
            p.at = None;
            p.down = false;
            was
        };
        if let (true, Some(at)) = (down, at) {
            self.picture_cursor(events, id, device_id, at);
            self.picture_button(events, id, device_id, false);
        }
    }
}"""


def main() -> int:
    text = FILE.read_text()
    if "picture_touch" in text:
        print("map gestures: already applied")
        return 0
    for old, new in ((FIELD, FIELD_NEW), (HOOK, HOOK_NEW)):
        if text.count(old) != 1:
            raise SystemExit(f"map gestures: anchor not found once: {old[:60]!r}")
        text = text.replace(old, new)
    text = text.rstrip("\n") + "\n\n" + BLOCK.rstrip("\n") + "\n"
    FILE.write_text(text)
    print("map gestures: picture mode installed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
