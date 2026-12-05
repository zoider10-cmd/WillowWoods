# Squadala! (its table merge)

Squadala! is the co-op for the remake that Willow Woods ports (share/design-multiplayer-research.md): by **daurosk**,
with DrHammer79, cirnoice9, TheProjectNavi, snaildev99 (Snail), Scrunt123, SrAjoloteuwu, bmitch87, StarAppeal, Waso2101
and randellhansenbg-ctrl (CREDITS.md). GPL-3.0 (`LICENSE`, the repository's own).

These are files of <https://github.com/daurosk/oot-remake-multiplayer> at commit
`b836a2a871a16640eed23bee70e12b7f9771d590` (release v0.13.2, the one the co-op port is pinned to), unmodified, at their
paths in that repository: `tools/puppet_pack/merge_tables.py`, the 19 modules of `tools/puppet_pack` it imports, directly
or through each other (`__init__`, `autogen_flags`, `byml`, `charsel_names`, `evfl`, `eye_switches`, `msbt`,
`party_hud`, `pause_menu`, `rstb`, `sarc`, `snail_layout`, `snail_uiedit`, `tag_table`, `texture`, `title_menu`,
`tunic`, `tunic_extra`, `ui_pack`, `zs`), and `tools/puppet_pack/strings/` (the menus' words `ui_pack` reads). Each file
was taken from the commit's tree (`git show`), byte for byte; the rest of the repository (the co-op module, the server,
the pack builder) is left out. Outside the standard library it needs `zstandard`, which the randomizer's tools need too.

**What it does here.** `merge_tables.py --mods <game>\mods --romfs <game>\romfs` joins the co-op puppet pack's rows into
the tables of the mod the game reads them from (the randomizer seed's RSDB ActorInfo and GameActorInfo and its size
table), keeps that mod's own copies beside it and writes the notes (`coop-rows.txt`, `coop-merged.txt`) the co-op module
checks before it shows the other players as Links; `--undo` puts the copies back. `tools/coop/coop_prepare.py` runs it
(`--squadala`, or `<game>\coop\squadala` where `scripts/coop_install.py` puts this folder), and the launcher runs that at
Play when the game folder has the co-op module.

**A newer Squadala!** Take the same files from the new release's commit (and any module `merge_tables.py` newly
imports: the list above is what it imports at `b836a2a8`), change the commit here, run
`python -I scripts/check_third_party.py --update squadala`, and redo the two-game test (share/design-multiplayer-research.md).

tree-sha256: f6e4cbcc791a4dd5153a0a65a539f72c5c56d7d716276e33ae9a09a320b26edc
