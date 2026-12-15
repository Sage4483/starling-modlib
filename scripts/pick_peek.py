#!/usr/bin/env python3
"""Fire the pick-block hook even when nothing is under the crosshair.

`Minecraft.pickBlockOrEntity` asks for an entity first, then a block, and only calls
the interaction hook once one of them answered. A projection is drawn in the air, so
nothing answers there and a mod's middle-button handler never ran at all.

The hook now runs first, on every press. A handler that cancels keeps vanilla's pick
from reaching the server; one that does not cancel changes nothing.
"""

import pathlib
import sys

PATH = pathlib.Path("crates/sunrise-client-gameplay/src/game/network/remote/mod_client.rs")

OLD = """    fn pick(&mut self) {
        // Minecraft.pickBlockOrEntity: an entity before the block is asked
        // for (`handlePickItemFromEntity`), else the block.
        if let Some(hit) = self.0.crosshair_entity_hit() {
            if self
                .0
                .native_interaction(
                    InteractionKey::PickBlock,
                    Hand::Main,
                    mod_api::InteractionAttempt::Press,
                )
                .canceled
            {
                return;
            }
            self.0.send(S::PickItemFromEntity(play::PickItemFromEntity {
                id: hit.id,
                include_data: self.0.has_control_down(),
            }));
        } else if let Some(hit) = self.0.pick() {
            if self
                .0
                .native_interaction(
                    InteractionKey::PickBlock,
                    Hand::Main,
                    mod_api::InteractionAttempt::Press,
                )
                .canceled
            {
                return;
            }
            self.0.send(S::PickItemFromBlock(play::PickItemFromBlock {
                pos: hit.pos,
                include_data: self.0.has_control_down(),
            }));
        }
    }
"""

NEW = """    fn pick(&mut self) {
        // Minecraft.pickBlockOrEntity: an entity before the block is asked
        // for (`handlePickItemFromEntity`), else the block. The hook fires before either
        // answer: a projection is drawn in the air, where neither finds anything, so a
        // mod's middle-button handler used to never run at all.
        if self
            .0
            .native_interaction(
                InteractionKey::PickBlock,
                Hand::Main,
                mod_api::InteractionAttempt::Press,
            )
            .canceled
        {
            return;
        }
        if let Some(hit) = self.0.crosshair_entity_hit() {
            self.0.send(S::PickItemFromEntity(play::PickItemFromEntity {
                id: hit.id,
                include_data: self.0.has_control_down(),
            }));
        } else if let Some(hit) = self.0.pick() {
            self.0.send(S::PickItemFromBlock(play::PickItemFromBlock {
                pos: hit.pos,
                include_data: self.0.has_control_down(),
            }));
        }
    }
"""


def main() -> int:
    if not PATH.exists():
        print(f"pick_peek: {PATH} is missing", file=sys.stderr)
        return 1
    text = PATH.read_text()
    if NEW in text:
        print("pick_peek: already applied")
        return 0
    if OLD not in text:
        print("pick_peek: the pick() body did not match", file=sys.stderr)
        return 1
    PATH.write_text(text.replace(OLD, NEW, 1))
    print("pick_peek: the pick hook now fires before the hit tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())