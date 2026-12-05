# Credits

Willow Woods is put together from other people's work. Most of what it has was made by the people below, not by Willow
Woods. Each borrowed change also names its source commit in its own commit message. This list was made from those
commit messages and the source projects' own records (2026-12-04). Where a project squashes its history, only the
project and its release author can be named.

## The engine

- **sharkiix**: [Mako](https://github.com/Shakoquo/Mako), the engine Willow Woods is built on: its AMD fixes, launcher and
  builder. Mako's own credits are in [README.md](README.md#credits) (further down, under "The engine: Mako").
- **NotRexed**: Hookshot, the static recompilation that Mako and the projects below grew from. The people Hookshot credits
  (Eden, Eglantine, suyu, EvilBoyce / EvilOOT, Lichii, Mesa and others) are in [docs/hookshot-readme.md](docs/hookshot-readme.md#credits).

## Engine fixes and features from other ports

### [Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot) (GPL-3.0-or-later)

- **HumanBean**: many renderer fixes (the shader cache kept, page-table lookups, swapchain fixes, texture tiling, VRAM
  floors, the renderer threads) and Longshot's merges.
- **snaildev99**, from HumanBean's draft: the mod loader (mods.json, ExeFS code patches).
- **llun**: the write-back diff, lock-on arrows, the Forest Temple fog fence, the Gerudo Valley rock wall, trigger debounce.
- **Veix (omgitsgela)**: handle tables, readbacks, depth clears, the lift's vector forms.
- **PirateKingIsh**: box light, the model heap, 16:9 movies.
- **dyst**: the GPU-store page bitmap, pipelines re-warmed after a driver update, `tests/srccut.py`.
- **jcabarca (juliotec)**: texel buffer formats, BC3 copies, the compute pipeline fix.
- **d4nkn3ss (dankman42)**: the stack at the commit limit, movie sound at 240 fps.
- **SadTransGirl**: texel copies give up the core, texture heap compaction.
- **Jordan (madebyjordan)**: BC/ASTC copy fixes on AMD, the sky light.
- **Jer9**: the 5 times faster GPU ASTC decoder.
- **klimovich008**: fullscreen keeps its caption style (AMD clocks).
- **futondestroyer**, **neotoxic**, **nyannoying**, **twisted89**, **Apollyon**, **Daazed J McFarland**, **dazemc**,
  **NeoLoger**, **nachochee3e (cozyblaze)**, **Oscar**, **gmourao**, **proci**, **TrashPanda**, **mooki (Michael
  Schienbein)**, **Arkex-ai** and **greenwafflezz (Davi Bezerra)**: fixes listed with their commits in our history.
- **Stellarznith** (with YG and HumanBean) and **HumanBean** (with BeanBot): DualSense HD haptics and an Xbox pad's four motors. It uses
  **RenHDrum** by **Three-Dola** ([trzz1214/RenHDrum](https://github.com/trzz1214/RenHDrum), MIT/Apache-2.0).

### [HeyListen](https://github.com/Sacrappy/HeyListen) (GPL-3.0-or-later)

- **Sacrappy**: the memory guard and CPU texture decoding for AMD integrated GPUs, 33% render resolution, the Volumetric
  fog setting, pool and import fixes, compile threads off the replay core, the background thread cap and more.
- **Mooseca**: flat per-draw caches, changed vertex bindings only, no core held while writing files.
- **Yanis MANSEUR**: capture misses re-marked.
- Hookshot pull requests that came through HeyListen: **NotRexed** with **pixl27**, **Hugo Claria**, **dukenheimer**,
  **Corentin Bonjour**, **bubblesnout**.

### [ProjectReLink](https://github.com/pixl27/ProjectReLink) (GPL-3.0-or-later)

- **pixl27**: XInput on its own thread, texture and pool fixes, the upscaler reset at cuts, the RTX 50 water hang, the
  builder's version check, native zstd, and more (some through Mako).
- **Chad- (RootChad)**: a pipeline rebuilt without the optimizer, the AMD start-up hang.

### [Triforce](https://git.triforceproject.com/triforce/source) (GPL-3.0-or-later)

- **Evil (EvilBoyce)**, its creator and lead, and the people of Triforce and NX2navi (chrg6 and others): Jabu-Jabu's
  tentacle bars, the movie frame count, the query ring, the render-target cap, lifted floats, descriptor reuse and
  capture spares. Its releases are squashed (authored by ruckus7382sfgsgdf), so who made each change isn't recorded.

### [Squadala!](https://github.com/daurosk/oot-remake-multiplayer) (GPL-3.0)

- **daurosk**: online co-op, the co-op bridge and puppet guard (being brought in now, from its v0.13.2, b836a2a8), with
  **StarAppeal** (Linux exports). Squadala!'s other contributors: DrHammer79, cirnoice9, TheProjectNavi, snaildev99,
  Scrunt123, SrAjoloteuwu, bmitch87, Waso2101, randellhansenbg-ctrl and the others in its README.

### Others

- **[Reborn](https://github.com/misterrageguy-cyber/OoT2026-PC-Recomp)** (GPL-3.0-or-later), by **misterrageguy-cyber**:
  the core waiter escape, GPU unswizzling for imported pools, and parts of the fixes above. Most of its commits are
  anonymous.
- **[Rekarina](https://git.rekarina.dev/rekarina/rekarina)** (GPL-3.0), by **hooxielooxie**: the lock-free queue's sites.
- **[Fritchii](https://github.com/Frizti/Fritchii)**, by **Frizti**: the idea for descriptor update templates (written anew).
- **[NX2Saria](https://github.com/Larbaco/NX2Saria)**, by **Larbaco**: ideas only; none of its code is used.

## The randomizer

- **[OotrR](https://github.com/Mozencaz/OotrR)** (MIT), by **Mozencaz** (with waze3174, scloutkst2889, Tyeia, Robophill,
  ryanou812 and others): the logic engine and world in `tools/rando/ootrr/oot_rando`. Its world is the Archipelago
  Ocarina of Time world by **espeon65536**, from the original **OoT Randomizer** by **Amazing Ampharos** (both MIT).
- **[OOTRR](https://github.com/ootrando/ootrr)** (GPL-3.0-or-later; MIT before v0.4.0), by **REALAZK**, **Ontico**,
  **OruizGl (Oscar Ruiz)**, **Dean Rather** and **Matthew-Whisenant**: dungeon region logic, the No low-health warning
  setting, skipped first-pickup text, the Fire Temple's jailed Gorons, Bombchu Bowling and the Bombchu Shop open, the
  Water Temple gate switch, Malon's song, and logic and quest-reward fixes.
- **[Ocarina-Atlas](https://github.com/antonioalvromero/Ocarina-Atlas)** (MIT at the version used), by **Antonio Alvarez
  Romero**: the list of the Tracker's check locations (which checks, ages, by night). The first direction text was
  **Lucas Riondel**'s ([oot-remake-map](https://github.com/lucasriondel/oot-remake-map)); as that project has no license,
  the directions were written anew for Willow Woods on 2026-12-04.
- **[Archipelago](https://github.com/ArchipelagoMW/Archipelago)** (MIT): the multiworld framework that the Willow Woods
  world plugs into. None of its code is copied here.

## Co-op

- **[Squadala!](https://github.com/daurosk/oot-remake-multiplayer)** (GPL-3.0), by **daurosk**, with **DrHammer79**,
  **cirnoice9**, **TheProjectNavi**, **snaildev99 (Snail)**, **Scrunt123**, **SrAjoloteuwu**, **bmitch87**, **StarAppeal**,
  **Waso2101** and **randellhansenbg-ctrl**: the whole of co-op, side by side on separate PCs. Its co-op module, server and
  puppet tool (release v0.13.2, with Willow Woods' changes: their source is in the game folder's `coop\source`), its table
  merge (`third_party/squadala`), and its game-side patches (the bridge, the puppet guard, the other players on the maps),
  redone on Willow Woods.

## Other

- **DoctorTwitch**: the controller pictures ([GameBanana mod 737074](https://gamebanana.com/mods/737074), CC BY-NC-ND 4.0).
- **captainducky66 (Ducky)**: Discord Rich Presence, .nx support, the performance monitor (through Mako).

Willow Woods' own changes were written with Claude (Anthropic) at the request of its owner.
