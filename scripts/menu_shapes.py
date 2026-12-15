#!/usr/bin/env python3
"""Give mods a chest menu of a block's own shape: 3x3, 1x5, or rows of nine.

`PlayerRef::open_chest_menu` always asks for `minecraft:generic_9xN`, so a mod could not open a
dispenser's 3x3 or a hopper's 1x5: every nine-slot container came up as one row of nine, with the
slots in the wrong places. This adds a second entry point keyed by shape and leaves the old one
beeing `ChestMenu::Rows`.

Idempotent: a file that already mentions the shape enum is left alone.
"""

import pathlib
import sys

ROOT = pathlib.Path(".")

MENU_RS = "crates/sunrise-mod-vocab/src/item/menu.rs"
PLAYER_MENUS_RS = "crates/sunrise-mod-vocab/src/host/player_menus.rs"
EXPORTS_MENU_RS = "crates/sunrise-mod-vocab/src/exports/menu.rs"
NATIVE_MENUS_RS = "crates/sunrise-gameplay/src/game/modding/native_menus.rs"

CHEST_MENU = '''
/// The shape a chest-like menu opens with: rows of nine, or one of the two shapes whose slots
/// are not nine wide. A dispenser's, dropper's and crafter's nine slots sit in a 3x3 grid, and a
/// hopper's five in one row, so a menu that held them as nine rows showed every slot in the
/// wrong place.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
// exhaustive: one variant per screen the game has for a block's own grid
#[derive(sunrise_mod_api_macros::Wire)]
pub enum ChestMenu {
    /// `minecraft:generic_9xN`, `N` in `1..=6`: `N` rows of nine slots.
    Rows(u8),
    /// `minecraft:generic_3x3`: nine slots in a 3x3 grid, the dispenser's own screen.
    Grid3x3,
    /// `minecraft:hopper`: five slots in one row.
    Hopper,
}
'''

PLAYER_METHOD = '''
    /// Side: server.
    /// Opens a chest-like menu of shape `menu` — a dispenser's 3x3, a hopper's 1x5, or rows of
    /// nine — titled `title` for a connected player, showing `items` (one per slot, padded with
    /// empty ones, extra ones dropped), in place of the menu they had open. Everything else is
    /// [`Self::player_open_chest_menu`]'s: the same window counter, the same close of the old
    /// menu, the same slot handles, and the same errors.
    #[serialize_text]
    fn player_open_chest_menu_shaped(
        &mut self,
        player: PlayerRef,
        menu: ChestMenu,
        title: Text,
        items: Vec<Option<ItemStack>>,
        replace: MenuReplace,
    ) -> Result<MenuRef, OpenMenuError>;
'''


def edit(relative, pairs):
    path = ROOT / relative
    text = path.read_text()
    if not pairs:
        return
    for old, new in pairs:
        if old not in text:
            if new.strip() and new.strip() in text:
                continue  # already applied
            sys.exit(f"menu shapes: anchor missing in {relative}:\n{old[:200]}")
        if text.count(old) != 1:
            sys.exit(f"menu shapes: anchor is not unique in {relative}:\n{old[:200]}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"menu shapes: {relative} done")


def main():
    # 1. the enum, above the drag kinds, next to the other menu types it belongs with.
    menu = ROOT / MENU_RS
    text = menu.read_text()
    if "pub enum ChestMenu" not in text:
        anchor = "/// How a complete drag distributes the carried stack.\n"
        if anchor not in text:
            sys.exit("menu shapes: drag-kind anchor missing")
        text = text.replace(anchor, CHEST_MENU.lstrip("\n") + "\n" + anchor, 1)
        menu.write_text(text)
        print(f"menu shapes: {MENU_RS} done")

    # 2. the backend method, right after the rows-of-nine one.
    edit(
        PLAYER_MENUS_RS,
        [
            (
                "        replace: MenuReplace,\n    ) -> Result<MenuRef, OpenMenuError>;\n",
                "        replace: MenuReplace,\n    ) -> Result<MenuRef, OpenMenuError>;\n"
                + PLAYER_METHOD,
            )
        ]
        if "player_open_chest_menu_shaped" not in (ROOT / PLAYER_MENUS_RS).read_text()
        else [],
    )

    # 3. the mod-facing re-export.
    exports = ROOT / EXPORTS_MENU_RS
    text = exports.read_text()
    if "ChestMenu" not in text:
        old = (
            "pub use crate::item::menu::{\n"
            "    ClickAction, DragKind, LogicalSide, MenuClick, MenuContainer, MenuReplace, MenuSlotContext,\n"
            "    MouseButton, StackResult, StackedOnOther, StackedOnOtherDirection, SwapWith,\n"
            "};"
        )
        new = (
            "pub use crate::item::menu::{\n"
            "    ChestMenu, ClickAction, DragKind, LogicalSide, MenuClick, MenuContainer, MenuReplace,\n"
            "    MenuSlotContext, MouseButton, StackResult, StackedOnOther, StackedOnOtherDirection, SwapWith,\n"
            "};"
        )
        if old not in text:
            sys.exit("menu shapes: export list anchor missing")
        exports.write_text(text.replace(old, new, 1))
        print(f"menu shapes: {EXPORTS_MENU_RS} done")

    # 4. the server: one opening both entry points share, keyed by shape or by rows.
    native = ROOT / NATIVE_MENUS_RS
    text = native.read_text()
    if "player_open_chest_menu_shaped" not in text:
        old_sig = (
            "        player: mod_api::PlayerRef,\n"
            "        rows: u8,\n"
            "        title: Text,\n"
            "        mut items: Vec<Option<ItemStack>>,\n"
            "        replace: MenuReplace,\n"
            "    ) -> Result<MenuRef, mod_api::OpenMenuError> {\n"
        )
        new_sig = (
            "        player: mod_api::PlayerRef,\n"
            "        rows: u8,\n"
            "        title: Text,\n"
            "        items: Vec<Option<ItemStack>>,\n"
            "        replace: MenuReplace,\n"
            "    ) -> Result<MenuRef, mod_api::OpenMenuError> {\n"
            "        let menu = format!(\"minecraft:generic_9x{rows}\");\n"
            "        self.player_open_chest_shaped(\n"
            "            player,\n"
            "            menu,\n"
            "            usize::from(rows) * 9,\n"
            "            title,\n"
            "            items,\n"
            "            replace,\n"
            "        )\n"
            "    }\n"
            "\n"
            "    /// Opens a chest-like menu of a shape other than rows of nine: a dispenser's 3x3, a\n"
            "    /// hopper's 1x5. Everything else is [`Self::player_open_chest_menu`]'s.\n"
            "    pub(in crate::game) fn player_open_chest_menu_shaped(\n"
            "        &mut self,\n"
            "        player: mod_api::PlayerRef,\n"
            "        menu: mod_api::ChestMenu,\n"
            "        title: Text,\n"
            "        items: Vec<Option<ItemStack>>,\n"
            "        replace: MenuReplace,\n"
            "    ) -> Result<MenuRef, mod_api::OpenMenuError> {\n"
            "        use mod_api::ChestMenu;\n"
            "        let (menu, slots) = match menu {\n"
            "            ChestMenu::Rows(rows) => {\n"
            "                (format!(\"minecraft:generic_9x{rows}\"), usize::from(rows) * 9)\n"
            "            }\n"
            "            ChestMenu::Grid3x3 => (\"minecraft:generic_3x3\".to_owned(), 9),\n"
            "            ChestMenu::Hopper => (\"minecraft:hopper\".to_owned(), 5),\n"
            "        };\n"
            "        self.player_open_chest_shaped(player, menu, slots, title, items, replace)\n"
            "    }\n"
            "\n"
            "    /// The one opening both entry points go through: `slots` is the menu's own slot count.\n"
            "    fn player_open_chest_shaped(\n"
            "        &mut self,\n"
            "        player: mod_api::PlayerRef,\n"
            "        menu: String,\n"
            "        slots: usize,\n"
            "        title: Text,\n"
            "        mut items: Vec<Option<ItemStack>>,\n"
            "        replace: MenuReplace,\n"
            "    ) -> Result<MenuRef, mod_api::OpenMenuError> {\n"
        )
        if text.count(old_sig) != 1:
            sys.exit("menu shapes: native menu signature anchor is not unique")
        text = text.replace(old_sig, new_sig, 1)

        old_body = '        let menu = format!("minecraft:generic_9x{rows}");\n        self.server'
        if text.count(old_body) != 1:
            sys.exit("menu shapes: native menu body anchor is not unique")
        text = text.replace(old_body, "        self.server", 1)

        old_resize = "        items.resize(usize::from(rows) * 9, None);\n"
        if text.count(old_resize) != 1:
            sys.exit("menu shapes: items resize anchor is not unique")
        text = text.replace(old_resize, "        items.resize(slots, None);\n", 1)

        native.write_text(text)
        print(f"menu shapes: {NATIVE_MENUS_RS} done")

    print("menu shapes: shaped chest menus installed")


if __name__ == "__main__":
    main()