#!/usr/bin/env python3
"""Frontier's map moves under the fingers like a picture.

Three edits to the staged tree, applied after `structure_scan.py`:

1. `crates/sunrise-client/src/touch.rs`: `TouchPointer` learns the pinch. A second finger
   that lands while the pointer finger is down turns the span between them into wheel
   steps (spreading zooms in, closing zooms out), and the pointer finger stays out of it
   until it lifts.
2. `crates/sunrise-client-gameplay/src/game/starling/touch/mod.rs`: on Frontier's own
   screen the first finger drags from the moment it lands, so the map pans in every
   direction instead of a vertical drag turning into a wheel (which zoomed).
3. The Frontier mod's source, packed into `mods-0.9.2/frontier.smod` (outside this
   script): its waypoint list scrolls under a dragged finger, which the second edit
   would otherwise take away.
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

# The fields of a pinch.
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

# The pinch itself, beside the long press.
edit(
    TOUCH,
    """    /// Each frame: a pointer held still past [`HOLD`] presses (a long press, then a drag).""",
    """    /// The pinch, when `id` is one of its two fingers: the pointer finger is held to nothing
    /// until it lifts, and the second finger's distance from it turns into wheel steps, which
    /// the screen below reads as a zoom (Frontier's map zooms about the cursor).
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
            return Some(self.zoom_to(dist(p, self.pinch_at)));
        }
        match phase {
            TouchPhase::Started if self.pinch.is_none() => {
                self.pinch = Some(id);
                self.pinch_at = p;
                self.pinch_span = dist(p, self.last);
                self.pinch_wheel = 0.0;
                self.pinched = true;
                Some(Vec::new())
            }
            TouchPhase::Moved if self.pinch == Some(id) => {
                self.pinch_at = p;
                Some(self.zoom_to(dist(p, self.last)))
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
    /// steps.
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
            out.push(Pointer::Scroll(step));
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
const PINCH_PIXELS_PER_STEP: f32 = 40.0;
/// The game turns this many wheel pixels into one wheel step...""",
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

print("map gestures: done")