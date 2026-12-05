# Willow Woods in Archipelago (started 2026-12-04: not playable yet)

`willow_woods/` is an [Archipelago](https://github.com/ArchipelagoMW/Archipelago) world for the randomizer. It
decides where every player's items go in a multiworld. **The game cannot play its result yet**: the seed tool builds
a seed from it (below), and the client (below) sends the checks found and puts the items received in a mailbox, but
the game does not yet give what is in the mailbox. The plan, and what the other two randomizers of this remake do: `share/design-archipelago-research.md`
(on the PC; not in the repository).

## Building a seed from a generated game

`rando_seed.py <romfs> --game <game folder> --ap-placements <out>/AP_<seed>_P<n>_<name>.apww.json` builds that
player's seed from Archipelago's placements instead of its own shuffle. The game folder's settings must be the ones
the player's list was made with (it compares them, and stops otherwise). Each of our own items goes to its check.
Another player's item has **a look of its own**, "Archipelago Item" (`Item_ArchipelagoItem`: the Princess Mask's
model, which no seed gives otherwise, made as the Triforce Piece is, so nothing goes in Link's pouch; "You found another
player's item!"). On a shelf or a scrub it is still a junk stand-in, the first junk item the check may hold, as the
Triforce Piece is not on those yet. Each is listed in `mods/rando-seed/archipelago.txt` (the check's hash, its area,
the item, its player, what the check holds here) for the client to come. The spoiler says the items were placed by Archipelago, whose own spoiler has the play order.
Dungeon entrances and Boss shuffle are off, as for the list.

**Playing it in a game folder:** `rando_seed.py <romfs> --game <game folder> --ap-use <the .apww.json>` copies it to
`<game folder>/rando/archipelago.apww.json`. From then on every run of the seed tool, the launcher's Play too, builds
from it, and the seed's stamp carries the game's mark (`archipelago <seed>-<the file's hash>`), so Play keeps it and
never shuffles a plain seed over it, and a save on it is told apart from a plain seed of the same settings. Settings
changed in the launcher since the list was made: Play's seed step stops and says so, writing nothing.
`--ap-leave` sets the file aside (`.left`) and the next run shuffles as the settings say. **In the launcher** (Windows):
the Randomizer page's Archipelago bar, over the seed's buttons, says what the folder plays; Choose game file... puts a
file there and Leave sets it aside. With settings changed since the list, Play says so and doesn't start. The Linux
launcher has no bar yet (the seed tool's side works there as it is).

Not for a game being played yet: nothing sends
another player's item. Seen without a window on a test copy (2026-12-04): a chest's "You found another player's item!"
and "Archipelago sends it to its player." (the camera hid the mask there); a pot at Zora's Fountain dropped the
Princess Mask, which lay on the ground and, touched, was held up turning over Link with those words; no crash. Tried only into a scratch folder (2026-12-04): a game of the owner's settings and
ChecksFinder; 931 checks given their items, 25 of them ChecksFinder's; every one of our items the Tracker's list
shows (783) was where Archipelago put it.

## The client and the mailbox (started 2026-12-04)

`willow_woods/client.py`, "Willow Woods Client" in Archipelago's Launcher, or from Archipelago's folder:
`.venv/Scripts/python -m worlds.willow_woods.client --game "<game folder>" --connect <host:port>` (`/game <folder>` in
its window). It connects as the game file's slot and looks at the game folder once a second:

- **Checks:** the game's record of the checks found, `rando/collected.txt`, by its Tracker line numbers; the seed tool
  writes `mods/rando-seed/archipelago_checks.txt` beside an Archipelago seed, each line's check by its id. Each one
  collected is sent to the room. Nothing is sent from a plain seed, another room's seed (the stamp's mark names the
  room), or a record of another seed.
- **Items:** every item the room sends (the other players' finds and the starting items) is written, whole each time, to
  `rando/ap_inbox.txt`: `<n>|<the game's item>|<who sent it>|<its name>`, a key with its dungeon (`@FireTemple`).
  The game gives them (below).
- **Goal:** a Triforce Hunt is won when the pieces of the checks found and those other worlds sent are the number asked
  for (as the game counts them); any other seed when Ganon is beaten (below).

`willow_woods/mailbox.py` reads and writes those files without Archipelago (`tests/test_ap_mailbox.py`). Tried
2026-12-04 on this PC with a local room (Archipelago's MultiServer, the owner's settings and ChecksFinder) and a
made-up record of five checks in a scratch game folder: the five were sent (three of them ChecksFinder's items, which
the room gave it), and all 25 items ChecksFinder's checks held for us came into the mailbox, each with its game item.

The list leaves out the child's copy of a Gerudo Valley chest no child reaches (it is not on the Tracker either), and
the rainy Kakariko's windmill chest, there only for a while, takes no other player's item anyone needs. Lists made
before (version 4) are refused: make them again with `--ap-export`.

## The game gives the mailbox's items (2026-12-04)

A seed of an Archipelago game has two things more (`rando_seed.py`, `AP_GET`): a whole number of its own in the save,
`WillowApReceived`, the count of the mailbox's items given so far (added to the game's list of flags, the save 8 bytes
larger), and an event for each item the room may send, `WillowApGet000`..., which plays the game's own "You got" scene
with that item (`mods/rando-seed/ap_events.txt` lists them). The game (`host/hos_main.c`, `oot_ap_mailbox`) looks at
the mailbox each second and gives the item of the save's count, one at a time, when no event plays and no map loads:

- the count is raised in the save as the item is added, so a save loaded again is given what it lacks and nothing twice;
- the Tracker marks no check for it;
- a dungeon's key, map or compass is counted in its dungeon (`@FireTemple`), a ring as its keys;
- a family's item is the family's next, and its window names that one;
- a Triforce Piece sent counts with the pieces found (the game's count and the client's);
- an item with no event (`-`, nothing of this game's) is passed over, and said in the log.

Seen without a window on the test copy, 2026-12-04, with a made-up mailbox of eight: the Hookshot, the Fire Temple's
key ring (counted there), a red rupee, an unknown item (passed over), a Triforce Piece ("1 of 20"), a second Hookshot
(the Longshot, named so), the Fairy Ocarina (as its held item: the ocarina itself held up crashes the game, bug 162)
and the Water Temple's Boss Key; the save that run made, loaded again, said "given 6" of the six it had then and was
given nothing. Not tried: a real room with the game open, a map change in the middle of a give, who sent an item said on
the screen (only the log says it), Ganon's goal. Not in the owner's game.

## Ganon's goal (2026-12-04)

The last Ganon's fall moves the game's quest Defeat_Ganon to Complete (the dream world's rematch does not), and the save
keeps it. In a save begun with the room's seed, the game then writes `rando/ap_goal.txt`, `seed <the room's seed>
ganon`, and the client tells the room the game is won (a Triforce Hunt's goal stays its pieces). The file stays, so a
client started later still sees it. Seen without a window on the test copy: a new game with the quest set to Complete by
a test switch (`HOS_OOT_SETENUM=746f47c0=4c0a63f4`) wrote the file. Not seen: Ganon beaten by play, and the client
telling a room (the test room's seed is a Triforce Hunt; the client's part is in `tests/test_ap_mailbox.py`).

## Who sent it, on the screen (2026-12-04)

As each item's scene begins, a line over it names who sent it and the item's name in Archipelago ("Finder sent you
Small Key Ring (Fire Temple)"), light blue, for 9 seconds or until the next item's scene replaces it (the game tells the
menu the item's number, `OOT_AP_GAVE`; the menu reads that line of the mailbox: `gpu/vk/vk_menu.cpp` draw_ap_notice). The
game's own window under it still names the item as the game gives it (the Longshot for a second Hookshot). Seen without a
window on the test copy with a new game and a mailbox of eight.

## Only a save begun with the room's seed counts (2026-12-04)

Found with a real local room (the test copy, the game open, the client and ChecksFinder connected: all 25 items sent
were given, 69 checks went out): the save loaded was an older one of another seed, the Tracker marked that save's shop
shelves and chests, and 63 of the 69 checks sent were ones nobody found. A check sent cannot be taken back.

So the seed has a second saved number, `WillowApRoom`, starting at 0. When a new game begins (its opening is asked for)
the game writes the room's mark into it (`ap_events.txt`'s `room` line), and the game's saves keep it. With every update
of Link's, before the Tracker reads the save, the game writes `rando/ap_save.txt`: `seed <the room's seed> ok`, or
`... other` for any other save; the file is taken away at the game's start. The client sends nothing without `ok`, and
the game gives the mailbox's items to no other save.

Seen without a window on the test copy: the older save was refused ("other", no item given); a new game was marked, said
"ok" and was given the mailbox's items; its save loaded again said "ok". (The mark is not the number's starting value: a
save from before the number existed is read with the starting value, and so passed for the room's in a first try.)
Not tried: the client itself against these files with a room (its part is in `tests/test_ap_mailbox.py`).

## How it gets its checks

Archipelago needs every name and id before it reads a player's settings. Two files give them, both made by the seed
tool from the game's files, so **both stay on the PC that has the game** (no game files or anything made from them
leave it: CONTRIBUTING.md):

- **The catalog**, `willow_woods/data/catalog.json`: the export with every setting that adds checks on (Chests: All,
  Gold Skulltulas, Quest rewards, Shops with every shelf, Pots, Pieces of Heart, Songs, the ocarinas, the Master
  Sword, Dampe's Hookshot...). Its names are the ones every player sees. `data/` is ignored by git.
- **Each player's list**: `rando_seed.py <romfs> --game <a folder with that player's hookshot_options.ini>
  --ap-export <file>`. It reads only (it sets `--dry-run`). Dungeon entrances and Boss shuffle are turned off for
  Archipelago (the owner's choices, 2026-12-04). The player's options name it:

```yaml
name: Player1
game: Willow Woods
Willow Woods:
  list_file: C:/path/to/the/list.json
```

## What the world does

- Items: the list's pool, named in words. Each dungeon's keys are "<dungeon> Small Key" (or "Key Ring") and "<dungeon>
  Boss Key"; with Progressive items an upgrade is "Progressive Strength / Wallet / Scale / Hookshot".
- Checks: every shuffled check of the list, by its catalog name, its id from its actor's hash. A check that keeps
  its own item is an event: it counts for the rules and sends nothing.
- Rules: each check's ways from the seed tool (any way; every item of it). Tokens counted, keys counted, an upgrade
  counted by its family, Talon's milk as a bottle. The goal: Triforce Hunt's pieces, else every gating item
  (Ganon's Castle asks for all of them).
- Where items may go: a check's own list (a pot or a Gold Skulltula holds what its drop can be), the songs' and the
  rewards' groups, another player's item where a junk item of ours may go. With Dungeon keys: Own dungeon, the keys,
  maps and compasses stay where the game has them (for now).
- The lessons' spots, which hold one of a few one-of-a-kind items and no junk (the seed tool's `only`), are filled
  first (`pre_fill`), each with an item it may hold, by Archipelago's fill so the rules still hold. Without that
  the junk left at the end found no lesson to go to.
- Output: `<name>.apww.json` per player, what each check holds: our item, or another player's item and their name.

## Checks

`tests/test_ap_world_logic.py` checks `logic.py` (names, ids, rules, pool) on made-up lists, without Archipelago.
**Generated in Archipelago 0.6.8 (2026-12-04)**, from its source with the world copied into its `worlds` folder:
the owner's settings alone (931 checks filled, nothing where its check may not hold it, the lessons given
one-of-a-kind items, a playthrough to the goal), and three times a room of three (the owner's settings, a second
Willow Woods player on Ganon's goal with own-dungeon keys, and ChecksFinder): each Willow Woods world held hundreds of
the other's items, key items among them, and ChecksFinder held ours. Archipelago's own unit tests were not run (they
make a world without a list_file).

To generate again on this PC (Archipelago in `C:/Users/beerc/Tools/Archipelago`, its packages in its own `.venv`,
without the window's packages; copy the world in again after a change):

```
cp -r tools/rando/archipelago/willow_woods <Archipelago>/worlds/willow_woods
cd <Archipelago>
SKIP_REQUIREMENTS_UPDATE=1 .venv/Scripts/python Generate.py --player_files_path <players folder> --outputpath <out folder>
```

Before that (2026-12-04), with a
small fill of the same kind as Archipelago's (an assumed fill over `logic.py`, the lessons first; a scratch script,
not kept): the owner's settings (Triforce Hunt 20 of 30, keys anywhere with rings, progressive) filled 931 of 931
checks five times, every check reachable and the goal met; Ganon's goal with keys in their own dungeons and no
progressive items, 900 of 900 three times, the same.
