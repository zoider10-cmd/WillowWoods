# Can a Willow Woods seed play on Longshot? Audit, 2026-12-03

Read-only: Willow Woods at `8458b48`, OOTRR (github.com/ootrando/ootrr, GPL-3.0) at nightly `12b7518`. Nothing built or
run. Question: what of a seed (`mods/rando-seed`) works on a recomp that loads RomFS mods but has none of our `host/`
code, and how OOTRR (which only targets Longshot) does the same thing with files.

Short names: **hm** `host/hos_main.c`, **or** `host/oot_rando.c`, **op** `nx2/oot_patches.py`; OOTRR paths are under
`randomizer/core/src/`. "Not read" means the OOTRR file exists by name but its approach was not checked.

## Why: the goal

The owner's idea (2026-12-03, for later): make seeds the way OOTRR's website does (ootrando.github.io/ootrr), so a
player picks settings in the browser, gives it their own copy of the game, downloads the seed as a mod zip, and plays it
on **Longshot without Willow Woods' build**. Today the seed is made by the launcher's Play and needs our build's code.

What we know about the website half (from OOTRR's README and `site/README.md`; the site itself was not reachable here):

- It all runs in the player's browser: nothing is uploaded, so the rule that game files never leave the PC still holds.
  OOTRR compiles its Rust randomizer to WebAssembly (`wasm32-wasip1`), mounts the game folder read-only in a virtual
  file system, writes the mod in memory and zips it (`zz_OOTRR-<seed>`). Static page on GitHub Pages, no server.
- Ours: `tools/rando/rando_seed.py` is plain Python (about 17,000 lines across the tools) whose only outside
  dependency is `zstandard`, so **Pyodide** could run it nearly unchanged. First check: whether `zstandard` loads in
  Pyodide, else a small stand-in over a WebAssembly zstd.
- Input: the `romfs` folder of a built game (Chrome/Edge read only the files asked for; Firefox lists the whole folder
  first, minutes for OOTRR's ~187,000 files). Reading a `.nup` directly would mean decrypting in the browser: avoid.
- A settings form matching the launcher's Randomizer page, with the same seed ID format, and a check that the browser
  makes the same files as `rando_seed.py` for the same ID.
- Rough size: a prototype in a few days (Pyodide, read a romfs in Chrome, download the zip); the form and IDs about a
  week. But the zip only plays on Longshot once the seed stops needing our code, which is what the rest of this audit
  is about: **do the Longshot mode (section 5) first, the website after.**

## The answer

Placement itself is files and travels. What breaks is the code that turns placed items into the right *result* and the
open-world settings. Seven things can make a seed **unwinnable** on Longshot as it is: progressive items, magic, Open
Door of Time / Master Sword, keys and boss keys "Anywhere" / key rings, Heart Pieces holding a gating item, starting
items, and a Bow or Slingshot found with no ammo bag. OOTRR has a file-only answer for nearly all of them; the gaps are
either age's items, faster crawling, infinite ammo, separate saves and model swaps.

## 1. Works on Longshot as it is (the seed's files alone)

Chests, Gold Skulltulas (but see bug 87 below), Quest rewards / Frogs / Light Arrows, Songs, Deku Scrubs, Dungeon
rewards, Dungeon keys = Own dungeon, Major items, Open Deku Tree, Open forest exit, Skip opening, Starting rupees, Shuffle
sword and shield, Gold Skulltulas by day, Gossip Stone and house hints, Either age's swords, Chest size, Epona by Epona's
Song, Castle and Gerudo guards, Shuffle the ocarinas, Any fish wins, Faster Skull Kid game, Skip the tower escape, Great
Fairy prices, Archery games won, Faster block pushing, Soil Skulltulas without bugs (empty bottle only), the logic,
spoiler and seed IDs. Cosmetic **colours** (textures in `mods/cosmetics`).

## 2. Breaks on Longshot; OOTRR shows a file-only way (port these)

| Feature (ours) | Ours needs | Without it | OOTRR's file-only way | OOTRR source |
|---|---|---|---|---|
| **Progressive items** | hm:6739 `oot_progressive_give`, shelf hooks hm:6378 | Placed tier given as is (Large Quiver, no Bow): **unwinnable** | Chest flows get a `Success_Prog_<Family>` entry: a chain of `EventQueryCheckIsGet` that gives the next tier; chests' `GetEventName` points at it; RSDB `EventSetting`/`GameAnalyzedEventInfo` rows. Gifts wrapped the same way. Shops: a `DisplayShop` entry writes the next tier into `Shop_SelectItemName`. Get window names the real actor, so text matches. | `progressive.rs`, `pickup_tiers.rs`, `shelf/hook.rs`, `slice/tier_*.rs` |
| **Magic as two items** | hm:5434/5444 | No meter: Lens, spells, magic arrows unusable: **unwinnable** | Family `Item_FairyBless_MP` > `Item_FairyBless_MPDouble`; `MPMax` stripped from ~25 `PouchActorInfo` rows; fairy flows cut to their give routine | `pickup_pack/meter.rs`, `story_skip.rs` |
| **Open Door of Time** (On / by Song of Time) and **Master Sword shuffle** | hm:1747 `oot_time_door`, hm:6310, hm:3545 | Door moved but the sword does nothing before the story step: **unwinnable** | Door and pedestal ainb modules patched; BoolExp flags rewritten in GameDataList; `DoorOfTime.bfevfl` song check edited | `door_gate.rs`, `door_open.rs`, `door_fix.rs`, `master_sword.rs` |
| **Kakariko gate Open** | hm:2118 | Gate shut; logic assumed open: possibly unwinnable | New-game default `Npc_Hylia_Soldier_003_GateOpen=true` | `start_defaults.rs`, `open_world.rs` |
| **Ganon's bridge** (Open / medallions) | hm:2056 | Vanilla bridge (setting simply off) | Bridge ainb pointed at unused `Defeat_Ganon_IsAfter_Step03_Exp`, rewritten as "n of these flags" (marked untested) | `rainbow_bridge.rs`, `medal_gate.rs` |
| **Water Temple gate** | hm:4127 (+ Hookshot ring fix hm:5706) | Open does nothing | Air wall's Presence flag set to an always-false one | `water_gate.rs`, `always.rs` |
| **Starting items** | hm:1145 reads `start_items.txt` | None given; logic assumed them: possibly unwinnable | Written into the new-game save values (GameDataList) | `start_items.rs`, `start_state.rs` |
| **Skip cutscenes** (timeline part) | hm:4734 | Timeline scenes play; flow talk still skipped | Story scenes replaced at new game by their flag writes; `IsDisableSkip` flipped so the rest can be skipped; waits scaled; big chests use the small-chest animation | `story_skip.rs`, `qol/skip.rs`, `fast.rs`, `qol/chest_anim.rs` |
| **Day 15:00 clock cap** (bug 58) | op `patch_clock_cap` | No night before Zelda's escape: night checks blocked unless Skulltulas by day | New-game flags run the clock from the start (a 15:00 cap specifically: not found) | `open_world/zelda.rs`, `start_state.rs` |
| **R wheel with one item** (bug 57) | op `patch_wheel_fewest` | R does nothing with one item (annoyance) | `UI_GetAssignableItemNum=2` and the guide flags at new game | `start_items/dpad.rs` |
| **Ammo bundle with no bag** (bug 87; Bomb Bag withheld; bombs need a bag) | op `patch_pickup_room`, hm:6563, 6641, 6713 | Bundle refused, Skulltula back; a chest's bombs can give a free Bomb Bag | Chests and gifts: `AmmoGuard_` entry gives rupees when there is no bag. Ground and Skulltula drops: `IsPlayGetEventPouchMax` off; refused silently (still a limit for them) | `progressive.rs` (`NO_BAG`), `no_bag_view.rs`, `bomb_pickup.rs` |
| **A bag found comes full; Bow/Slingshot with no ammo bag** | hm:3473, 4861 | Empty bags; a shuffled Bow with 0 arrows: possible softlock | Starter bags (not read) | `starter_bags.rs` |
| **Rupees fill the wallet** | hm:4814 | Off | Flows add 1000 rupees after a wallet give | `full_wallet.rs` |
| **Heart Pieces / boss Heart Containers holding another item** | hm:6653/6671, reads `checks.txt` | Player gets the heart; a gating item there is lost: **unwinnable** | Boss hearts (not read) | `boss_heart.rs` |
| **Pots** | hm:6552, 6537, 4580 | Renamed drops: result uncertain; pots refill | Pots (not read) | `pots.rs`, `pot_slice/`, `pickup_persist.rs` |
| **Keys / Boss Keys / Maps "Anywhere", key rings** | hm:4646, 4630 | Key counted for the wrong dungeon; ring = 1 key: **softlock** | Dungeon credit (not read) | `dungeon_credit.rs`, `dungeon_grant.rs`, `gift_keys.rs` |
| **Blue-warp exit with entrance / boss shuffle** | hm:2422 | Warp lands at the boss's own dungeon, maybe the wrong age | Blue warps (not read) | `entr/blue_warp.rs` |
| **Gerudo's Card** (bug 189) | hm:4300 | The card does nothing | (not read) | `gerudo_card.rs` |
| **Shop shelves sold once** | hm:3056 | Shuffled shelves can be bought again (no softlock) | (not checked) | `shops.rs`, `shelf/` |
| **Tracker** | vk_menu.cpp | Gone in the game | Outside the game: reads `progress.sav` every 500 ms, or Longshot's memory every 100 ms | `web/src/watch.rs`, `web/src/live.rs` |

## 3. Breaks on Longshot; OOTRR has nothing (drop in a Longshot mode, or invent)

| Feature | Ours needs | Without it |
|---|---|---|
| Either age's items (boots) and tunics | op `patch_boots_child`, `patch_tunic_menu`, `patch_equip_name` | Child can't use boots or tunics: seeds mixing ages break. Force off, and the logic must not expect it. |
| Ammo pick-ups, Infinite ammo, Link crawls faster | hm:3451, 740; or:65 | Simply off. |
| Separate rando saves (`save_rando`), seed only with the randomizer on | or:130, mods.c:182 | Saves mix with the normal game's; OOTRR just says use a new slot. |
| Adult into Bottom of the Well | hm:2521 | Adult can't enter: dungeons behind that door unreachable as adult (entrance shuffle). |
| A filled bottle counts as a bottle (bug 187), Ruto's Letter flag | hm:4277, 6708 | Soil Skulltulas without bugs need an empty bottle; the letter may not count (uncertain). |
| Older-save flags, minimap "visited" | hm:4067-4157 | New games fine; minimaps missing after skipped intros (cosmetic). |
| Progressive / dungeon names in the get window | op `patch_drop_name`, `patch_get_name` | The real actor's name shows (cosmetic; OOTRR's tiers make this right anyway). |
| Cosmetic model swaps (shields' looks) | op `patch_bone_fallback`, `patch_model_swap` | Crashed the game without the hook: leave out. |
| Gossip Stone heard, run stats, Go there, Return home | hm:3583-5048 | Gone; Return home was a way out of the Colossus. |

## 4. Longshot's side (from OOTRR's docs)

- Game 1.1.1 (`Product.111`), as ours. Mods go flat in `mods/<name>/romfs` (latest Longshot, no title-ID folder); `_`
  turns one off.
- One size table wins, so OOTRR folds every enabled mod's table into its own (max per entry) and names the seed
  `zz_OOTRR-<seed>` to load last. Ours would need the same: a name that sorts last, and a folded table.
- OOTRR marks much of the above "not tested in the game" (`data/items_coverage.md`, nightly changelogs): their ways
  are leads, to be checked here as the port surveys are.

## 5. What a Longshot-compatible seed would take, in order

1. A **Longshot mode** in `rando_seed.py` that forces off section 3's settings, and a logic variant that assumes vanilla
   behaviour for them, with game-free tests that seeds stay beatable.
2. **Port the unwinnable set first**: progressive items, magic, Door of Time / Master Sword, starting items, Heart
   Pieces, keys Anywhere / rings, starter bags. Each as a file change in the seed, reading OOTRR's code (GPL-3.0,
   notice kept).
3. Then the open-world and QoL rows (Kakariko gate, bridge, Water gate, clock, cutscenes, R wheel, wallet).
4. Output for Longshot: a name that sorts last, the folded size table, no reliance on `rando-seed`'s special handling.
5. Test in Longshot (when the PC is free) and only then the website.

Willow Woods' own build would keep its code paths; ideally the file-only versions replace the code ones where they
work, so there is one way to do each thing.
