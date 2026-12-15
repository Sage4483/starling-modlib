#!/usr/bin/env python3
"""Frontier's world map moves under the fingers like a picture, and nothing else moves it.

Three edits to the staged tree, applied after `structure_scan.py`:

1. `crates/sunrise-client/src/touch.rs`: `TouchPointer` learns the pinch and a "picture" mode.
   In picture mode the first finger always drags (a vertical drag never turns into a wheel,
   which zoomed), and a second finger turns the span between them into wheel steps: spreading
   zooms in, closing zooms out, one step per `PINCH_PIXELS_PER_STEP`. Each step is exactly one
   wheel step, the zoom turns about the two fingers' middle, and the first finger lets go of
   the picture before the pinch starts so a pinch never pans as well.
2. `crates/sunrise-client-gameplay/src/game/starling/touch/mod.rs`: Frontier's own screen puts
   the pointer in that picture mode, and the first finger drags from the moment it lands.
3. The Frontier mod's source (`mods-0.9.2/frontier.smod`, packed in this repository): its map
   keeps only what the gestures feed it — a finger moving moves the picture, a wheel step zooms
   about it. Its own keyboard panning is gone.
"""

import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(path: str, old: str, new: str) -> None:
    file = ROOT / path
    text = file.read_text()
    if old not in text:
        raise SystemExit(f"{path}: anchor not found: {old.splitlines()[0]!r}")
    if text.count(old) != 1:
        raise SystemExit(f"{path}: anchor is not unique: {old.splitlines()[0]!r}")
    file.write_text(text.replace(old, new))
    print(f"patched {path}")


TOUCH = "crates/sunrise-client/src/touch.rs"

# The fields of a pinch, and of the picture mode.
edit(
    TOUCH,
    """    /// A finger held still presses ([`TouchPointer::set_hold_presses`]).
    hold_presses: bool,
}""",
    """    /// A finger held still presses ([`TouchPointer::set_hold_presses`]).
    hold_presses: bool,
    /// The second finger of a pinch, and where it was last seen.
    pinch: Option<u64>,
    pinch_at: [f32; 2],
    /// The span between the two fingers when the last zoom step was counted.
    pinch_span: f32,
    /// Wheel pixels a pinch has made that no step has spent yet.
    pinch_wheel: f32,
    /// A pinch took the pointer finger over: it does nothing until it lifts.
    pinched: bool,
    /// The screen under the fingers is a picture to move (Frontier's map): the first finger
    /// always drags, so it never turns into a wheel, and two fingers zoom about their middle.
    picture: bool,
}""",
)

# The step of a pinch, before the pointer's own.
edit(
    TOUCH,
    """        now: Instant,
    ) -> Vec<Pointer> {
        match phase {""",
    """        now: Instant,
    ) -> Vec<Pointer> {
        if let Some(out) = self.pinch_step(id, phase, p) {
            return out;
        }
        match phase {""",
)

# A picture's finger never scrolls: it drags, whichever way it goes.
edit(
    TOUCH,
    """                    if self.scroll_only || (!sideways && !self.drag) {""",
    """                    if self.picture && !self.scroll_only {
                        self.gesture = Gesture::Drag;
                        out.push(Pointer::Press);
                    } else if self.scroll_only || (!sideways && !self.drag) {""",
)

# Lifting the pointer finger after a pinch leaves nothing behind.
edit(
    TOUCH,
    """            TouchPhase::Ended | TouchPhase::Cancelled if self.owns(id) => {
                self.finger = None;
                self.drag = false;
                self.scroll_only = false;""",
    """            TouchPhase::Ended | TouchPhase::Cancelled if self.owns(id) => {
                self.finger = None;
                self.pinch = None;
                self.pinched = false;
                self.drag = false;
                self.scroll_only = false;""",
)

# A window that loses its fingers keeps no pinch either.
edit(
    TOUCH,
    """        let held = self.finger.is_some() && self.gesture == Gesture::Drag;
        self.finger = None;
        self.drag = false;""",
    """        let held = self.finger.is_some() && self.gesture == Gesture::Drag;
        self.finger = None;
        self.pinch = None;
        self.pinched = false;
        self.drag = false;""",
)

# The picture mode, beside the other landing rules.
edit(
    TOUCH,
    """    /// The finger that just landed scrolls whichever way it moves (it is on a list's button, which""",
    """    /// The screen shows a picture that moves under the fingers: the first finger drags whichever
    /// way it goes (never a wheel), and a pinch zooms about the two fingers' middle. Set on the
    /// event, so closing the screen puts the pointer back to its plain ways.
    pub fn set_picture(&mut self, on: bool) {
        self.picture = on;
    }

    /// The finger that just landed scrolls whichever way it moves (it is on a list's button, which""",
)

# The pinch itself, beside the long press.
edit(
    TOUCH,
    """    /// Each frame: a pointer held still past [`HOLD`] presses (a long press, then a drag).""",
    """    /// The pinch, when `id` is one of its two fingers: the pointer finger is held to nothing
    /// until it lifts, and the second finger's distance from it turns into wheel steps, which
    /// the screen below reads as a zoom about the two fingers' middle.
    ///
    /// `None` when `id` is not the pointer and not a pinch's second finger, or when there is no
    /// pinch and no pointer to pinch with: the plain step handles it then.
    fn pinch_step(&mut self, id: u64, phase: TouchPhase, p: [f32; 2]) -> Option<Vec<Pointer>> {
        let pointer = self.finger?;
        if id == pointer {
            if !self.pinched {
                return None;
            }
            self.last = p;
            if matches!(phase, TouchPhase::Ended | TouchPhase::Cancelled) {
                // The pointer finger lets go: the pinch ends with it, and nothing is clicked.
                self.finger = None;
                self.pinch = None;
                self.pinched = false;
                self.drag = false;
                self.scroll_only = false;
                self.slider = false;
                return Some(Vec::new());
            }
            if self.pinch.is_none() {
                return Some(Vec::new());
            }
            let mut out = vec![Pointer::Move(midway(p, self.pinch_at))];
            out.extend(self.zoom_to(dist(p, self.pinch_at)));
            return Some(out);
        }
        match phase {
            TouchPhase::Started if self.pinch.is_none() => {
                self.pinch = Some(id);
                self.pinch_at = p;
                self.pinch_span = dist(p, self.last);
                self.pinch_wheel = 0.0;
                self.pinched = true;
                let mut out = Vec::new();
                if self.gesture == Gesture::Drag {
                    // The picture lets go of the first finger before it zooms, so a pinch never
                    // drags the map as well.
                    self.gesture = Gesture::Undecided;
                    out.push(Pointer::Release);
                }
                out.push(Pointer::Move(midway(self.last, p)));
                Some(out)
            }
            TouchPhase::Moved if self.pinch == Some(id) => {
                self.pinch_at = p;
                let mut out = vec![Pointer::Move(midway(self.last, p))];
                out.extend(self.zoom_to(dist(p, self.last)));
                Some(out)
            }
            TouchPhase::Ended | TouchPhase::Cancelled if self.pinch == Some(id) => {
                self.pinch = None;
                Some(Vec::new())
            }
            _ => Some(Vec::new()),
        }
    }

    /// The wheel steps the span between the fingers has made since the last one: spreading
    /// zooms in (the wheel turns up), closing zooms out. One step every
    /// [`PINCH_PIXELS_PER_STEP`] pixels, so a slow pinch does not race the zoom through its
    /// steps, and each step is exactly one wheel step, so the screen below zooms one step.
    fn zoom_to(&mut self, span: f32) -> Vec<Pointer> {
        let change = span - self.pinch_span;
        self.pinch_span = span;
        self.pinch_wheel += change;
        let mut out = Vec::new();
        while self.pinch_wheel.abs() >= PINCH_PIXELS_PER_STEP {
            let step = if self.pinch_wheel > 0.0 {
                PINCH_PIXELS_PER_STEP
            } else {
                -PINCH_PIXELS_PER_STEP
            };
            self.pinch_wheel -= step;
            out.push(Pointer::Scroll(if step > 0.0 {
                WHEEL_PIXELS_PER_STEP
            } else {
                -WHEEL_PIXELS_PER_STEP
            }));
        }
        out
    }

    /// Each frame: a pointer held still past [`HOLD`] presses (a long press, then a drag).""",
)

# How far the fingers spread for one zoom step.
edit(
    TOUCH,
    """/// The game turns this many wheel pixels into one wheel step...""",
    """/// How far two fingers spread, in window pixels, for the screen to see one wheel step when
/// they pinch (Frontier's map zooms a step at a time).
const PINCH_PIXELS_PER_STEP: f32 = 48.0;
/// The game turns this many wheel pixels into one wheel step...""",
)

# The middle of two fingers, beside `dist`.
edit(
    TOUCH,
    """fn dist(""",
    """/// The point between two fingers: a pinch zooms about it, so the picture stays under them.
fn midway(a: [f32; 2], b: [f32; 2]) -> [f32; 2] {
    [(a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5]
}

fn dist(""",
)

# The first finger of Frontier's screen drags from the start.
TOUCH_MOD = "crates/sunrise-client-gameplay/src/game/starling/touch/mod.rs"
edit(
    TOUCH_MOD,
    """        if t.phase == TouchPhase::Started && !self.client.touch.pointer.down() {
            if self.on_scrollbar(p) {""",
    """        if t.phase == TouchPhase::Started && !self.client.touch.pointer.down() {
            if self.map_pans_under_a_finger() {
                // Frontier's map moves like a picture: a finger drags it whichever way it goes
                // (a vertical drag used to turn into a wheel, which zoomed), two fingers pinch.
                self.client.touch.pointer.prefer_drag();
            } else if self.on_scrollbar(p) {""",
)

edit(
    TOUCH_MOD,
    """    pub(super) fn touch_menu_pointer(
        &mut self,
        events: &dyn EventLoopCtl,
        id: WindowId,
        t: &winit::event::Touch,
        p: [f32; 2],
        slop: f32,
    ) {""",
    """    /// Whether the open screen is Frontier's, whose map is moved like a picture under a finger.
    fn map_pans_under_a_finger(&self) -> bool {
        self.mod_screen() == Some("frontier")
    }

    pub(super) fn touch_menu_pointer(
        &mut self,
        events: &dyn EventLoopCtl,
        id: WindowId,
        t: &winit::event::Touch,
        p: [f32; 2],
        slop: f32,
    ) {""",
)

# The picture mode follows the open screen, on every event.
edit(
    TOUCH_MOD,
    """        for mouse in self.client.touch.pointer.event(t, slop, Instant::now()) {""",
    """        // The picture mode follows the screen: Frontier's map takes every touch as a picture's.
        self.client.touch.pointer.set_picture(self.map_pans_under_a_finger());
        for mouse in self.client.touch.pointer.event(t, slop, Instant::now()) {""",
)

print("map gestures: done")