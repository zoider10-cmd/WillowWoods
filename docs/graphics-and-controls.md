# Settings

Everything you can change is in Hookshot's in-game menu: graphics, sound, gameplay and controls. Pick a starting point
below, then look up any single setting in the list at the bottom.

## Open the menu

| Input | Open or close the menu | Move around it |
|---|---|---|
| **Keyboard** | <kbd>F1</kbd>, <kbd>Insert</kbd> or <kbd>Esc</kbd> | <kbd>Q</kbd> and <kbd>E</kbd> (or <kbd>Tab</kbd> and <kbd>Shift</kbd>+<kbd>Tab</kbd>) switch tabs, the arrow keys choose and change, <kbd>Esc</kbd> goes back |
| **Controller** | **Home**, or **Select** and **Start** together (or click the touchpad on a DualShock 4 or DualSense) | LB and RB switch tabs, the D-pad chooses and changes, A opens a page, B goes back |
| **Mouse** | | Click a tab or a row, click the left or right half of a value to lower or raise it, right-click to go back |

<kbd>F1</kbd> always works to open the settings menu. **Controls → Menu shortcut** can take <kbd>Esc</kbd> or
<kbd>Insert</kbd> off the list.

<a href="images/guide/settings-graphics.png">

![Graphics tab with Quality preset selected, setting rows on the left, help on the right, and keyboard navigation along the bottom.](images/guide/settings-graphics.png)

</a>

*UI-only example from development build 54d25c79 on Linux. The Custom values shown are illustrative, not recommended defaults.*

Your choices are saved as you go, in `hookshot_options.ini`: with your saves when the launcher starts the game on Windows, the
same file for every version, else in the game folder. A setting marked **After a restart**
applies the next time the game starts: when you close the menu it asks whether to restart. **Later** keeps the change
for next time; **Restart now** starts the game again, and you lose any progress since your last save.

To choose which display fullscreen uses, open **Graphics → Screen → Fullscreen monitor**. **Auto (current monitor)**
keeps the window on its current screen. A named choice applies when you enter fullscreen, or moves the fullscreen
window immediately. If that display is disconnected, the saved choice is retained while a connected screen is used.

## Good starting points

A first start uses the **Auto (this PC)** quality preset. It picks settings from your graphics card and its video memory,
then adjusts the render resolution during the first minute of play. If you change nothing, that is what you get. The
Output resolution starts at the game's own 2560x1440, or at your screen's size where that is smaller (a Steam Deck's
1280x800, a 1080p monitor), in your screen's shape: a 2560x1080 ultrawide starts at 2560x1080 and a 2256x1504 laptop at
2256x1504, pixel for pixel. 2048x1152, marked "(reduced)", is the game's own smaller picture, lighter on the GPU.

| Your PC | Quality preset | Upscaler and render resolution | Frame rate cap | Frame generation |
|---|---|---|---|---|
| **Steam Deck, handheld, integrated GPU or a 4 to 6 GB card** | Auto (this PC) picks Minimum (4GB); Low (6GB) on a 6 GB card | Game's own, as the preset sets it, or AMD FSR 3.1 at Performance | 60 | Off |
| **Most PCs (8 GB card)** | Auto (this PC) | What Auto chooses: NVIDIA DLSS on an RTX card, AMD FSR 4 on an RX 9000 where the build has it, otherwise the game's own | 60 | Off |
| **A fast PC with a high-refresh monitor** | High (12GB) or Ultra (16GB+) | DLSS or FSR 4 at Quality, or Native (DLAA or FSR 4 Native AA) for the sharpest picture | 60 | 2x or Auto, up to your monitor's refresh rate |

- **Keep the frame rate cap at 60.** Caps from 90 to 240 and Uncapped are experimental: some bosses and cutscenes
  still count frames and can misbehave. For smoother motion, use frame generation instead.
- **Frame generation** adds frames between the game's own. Motion is smoother, but the game itself doesn't run any
  faster and input delay goes up a little. **Auto** matches your display's refresh rate. On an NVIDIA RTX 40 card or
  newer, with DLSS, DLAA or FSR as the upscaler, NVIDIA DLSS Frame Generation makes the frames; otherwise AMD FSR 3.1
  frame generation does, on any GPU. **Frame generation by** chooses: DLSS FG, FSR 3.1 FG, or Built-in FG (Hookshot's
  own, made from the finished picture alone). **NVIDIA Reflex** and **AMD Anti-Lag 2** cut the added delay; they only appear on
  cards that support them.
- **DLSS and DLAA look softer** than the game's own upscaler: set **Sharpness** to around 80% with them.
- **Ultrawide and 4:3:** leave **Aspect ratio** on your monitor's shape (the default). The 3D fills the screen while the
  HUD and movies stay in the middle.
- **HDR:** turn on **HDR** (Expanded or Native), then set **HDR peak brightness** to your monitor's.

## Every setting

The menu's own descriptions, with the choices and defaults from the [settings table](#settings-table) below. Labels on
a setting say when it applies: **After a restart**, only on some GPUs or builds, only while HDR is on, or set for you by a
quality preset.

<!-- graphics-settings -->

### Settings table

Every row of the menu, tab by tab, in the menu's order. "After a restart" means the change applies the next time the game
starts. The Debug tab's rows, at the end, are for testing.

| Tab | Option | Choices | Default |
|---|---|---|---|
| Graphics | Quality preset | Custom, Minimum (4GB), Low (6GB), Balanced (8GB), High (12GB), Ultra (16GB+), Auto (this PC) | Auto (this PC) on a first start; Custom in an options file from before it |
| | Aspect ratio | The shapes your screen's resolutions have, narrowest first (5:4, 4:3, 16:10, 16:9, 21:9, 32:9, ...), your monitor's own marked "(monitor's)" (after a restart) | Your monitor's |
| | Output resolution | The Aspect ratio's sizes: your screen's resolutions and the common ones (1440p, 4K, 5K at 16:9; 1920x1200, 2560x1600 at 16:10; 3440x1440 at 21:9; ...), and 2048x1152 (the game's own reduced size, marked "(reduced)") at 16:9; your screen's own size is marked "(native)" (after a restart) | 2560x1440, the game's own picture, or your screen's size where it is smaller (a Steam Deck's 1280x800, a 1080p monitor), at its own shape; Auto (this PC) leaves it as it is |
| | Custom output size | A size of your own, typed as `<width>x<height>` (after a restart) | None |
| | Profile | Docked, Handheld (after a restart) | Docked; a quality preset sets it |
| | Upscaler | Game's own, NVIDIA DLSS (only in builds with NVIDIA's DLSS SDK, on NVIDIA RTX GPUs), AMD FSR 3.1 (on GPUs it runs on), AMD FSR 4 (only in builds with FSR 4, on GPUs AMD's files cover), Off (no upscaling), Intel XeSS (Windows, with Intel's `libxess.dll` beside the game). NVIDIA DLAA, AMD FSR 4 Native AA and Intel XeSS Native AA are DLSS's, FSR 4's and XeSS's Native, chosen on the Render resolution row | Game's own; Auto (this PC) chooses DLSS or FSR 4 where they run, never XeSS |
| | DLSS model | Transformer (K), Transformer 2 (M), Transformer 2 (L), NVIDIA default, CNN (E), CNN (F) (shown where DLSS runs; used by DLSS and DLAA) | Transformer (K); CNN (E) on cards with less than 7 GB of video memory |
| | Render resolution | Auto (the game's own dynamic resolution), 100%, 75%, 67%, 50% (each with its size). With DLSS or FSR 4: Auto, Native (DLAA or FSR 4 Native AA: the 3D at full size), 92%, 83%, 75%, Quality (67%), Balanced (58%), Performance (50%), Ultra Performance (33%). With Intel XeSS the same stops, named by the XeSS mode each runs under. With FSR 3.1: Auto, 100% (its native AA), then the same as DLSS from 92%. With Off: Auto, 100%, 75%, 67%, 50%, 33% | Auto; a quality preset sets it |
| | Sharpness | 0 to 100%, in steps of 10 | 0%; a quality preset sets it |
| | Frame generation | Off, Auto (up to your display's refresh rate), 2x to 8x | Off |
| | Frame generation by | Shown while Frame generation is on. DLSS FG (NVIDIA DLSS Frame Generation: RTX 40 and newer, with DLSS, DLAA or FSR as the Upscaler; offered only where it runs), FSR 3.1 FG (AMD FSR 3.1's frame generation: any GPU), Built-in FG (Hookshot's own, made from the finished picture). Changes at once | DLSS FG where it runs, else Built-in FG |
| | Game frame rate cap | 30, 60 (the console's), 90, 120, 144, 165, 240, Uncapped (changes at once; past 60 is experimental) | 60 |
| | NVIDIA Reflex | Off, On, On + Boost (shown only on NVIDIA GPUs with `VK_NV_low_latency2`) | Off |
| | AMD Anti-Lag 2 | Off, On (shown only on AMD GPUs with `VK_AMD_anti_lag`) | Off |
| | Fullscreen | Off, On (the same as <kbd>F11</kbd>) | Off |
| | Fullscreen monitor | Auto (current monitor), or a named connected screen. While windowed, chooses the next fullscreen screen; while fullscreen, moves the game there. A screen that is not connected stays chosen while another is used | Auto (current monitor) |
| | V-Sync | Auto, On, Off (changes at once) | Auto |
| | Window scaling filter | Off, Catmull-Rom, Lanczos (shows "Not needed (window = output)" while the window is the Output resolution's size) | Off; a quality preset sets it |
| | CRT filter | Off, Lottes aperture grille, Lottes consumer TV, Hyllian Fast, zfast CRT (changes at once; Native HDR bypasses it) | Off |
| | CRT lines | 240, 480, 720 virtual lines (shown with a CRT filter on; changes at once; at most half the screen's height) | 240 |
| | Ultrawide menus | Full width; Centred, blurred sides; Centred, black bars (with the Aspect ratio at the monitor's shape; changes at once) | Centred, blurred sides |
| | HUD layout | Screen's edges; Middle 16:9 (on a screen that is not 16:9; changes at once; `HOS_WIDE_UI`, when set, decides) | Screen's edges |
| | HDR | Off, Expanded, Native (the game's) | Off |
| | HDR paper white | 80 to 400 nits, in steps of 10 (while HDR is on) | 200 nits |
| | HDR peak brightness | 400 to 4000 nits, in steps of 100 (while HDR is on) | 1000 nits |
| | HDR contrast | 50% to 200% around mid grey, in steps of 5 (while HDR is on) | 100% |
| | HDR tone mapper | Vanilla (the game's own curve), PsychoV35 (RenoDX's tone mapper, highlights that roll off into the peak brightness; with HDR set to Native) | Vanilla |
| | Anisotropic filtering | Game's, 2x, 4x, 8x, 16x | 16x |
| | Shadow resolution | Auto (for the card's memory), Game's, High, Highest: the size of the sun's shadow maps (applies at once) | Auto |
| | Volumetric fog | Off, On: the haze in the distance and the forests' mist; Off is lighter on the GPU (after a restart) | On |
| | GPU device | Auto, or each graphics card by name (after a restart) | Auto |
| Audio | Volume | 0 to 100%, in steps of 5 | 100% |
| | Mute in background | Off, On | Off |
| | Output device | Default, or a named playback device (changes at once) | Default |
| | Speaker layout | Auto, Stereo, 5.1, Mono (5.1 and back after a restart; Mono and Stereo at once on stereo output) | Auto |
| | Microphone | Off, Default, or each microphone by name | Default |
| | Microphone gain | 0% to 400%, in steps of 10: the game's own input level, not the system's volume | 100% |
| | Test microphone | Starts or stops a test of the microphone; its live level shows in the help beside the rows | Stopped |
| Gameplay | FPS counter | Off, FPS, Frame time, Graph, Breakdown, Dev | Off |
| | FPS counter position | Top right, Top left, Bottom right, Bottom left | Top right |
| | Performance monitor | Off, On (CPU, frame time, video memory, GPU time, RAM and FPS in panels on the left of the screen) | Off |
| | In-game clock | Off, On (the game's time of day at the top of the screen) | Off |
| | Damage numbers | Off, On (the damage each hit does, rising over the enemy; gold when the hit defeats it) | Off |
| | Health bars | Off, On (a bar over each enemy you hit; a boss's at the bottom of the screen for the whole fight) | Off |
| | Minimap checks | Off, On (the randomizer's checks left in the area, as dots on the minimap: green ones in logic; outdoor areas only) | Off |
| | Boss health | Bar, Hearts (how a boss's health shows with Health bars on) | Bar |
| | Item wheel | Off, On (hold R or L for a wheel of your items; let go to put the one you point at on ZR) | Off |
| | Cycle items | Off, Last used, Basic, +Bombs, +Tools (a tap of R or L changes the item on ZR) | Off |
| | Item buttons | Off, L and R slots (L and R each hold an item of their own; Cycle items is off while this is on) | Off |
| | FPS counter size | Auto, Small, Medium, Large | Auto |
| | FPS counter details | Opens the FPS counter details page: Version and hardware at every level (Off, On; Off), then a line each of the Dev level (VRAM, Textures, Draws, Dispatches, Render passes, Draws skipped, Texture uploads, Pipelines built, GPU slot waits, Queue submits, Write-backs) and the CPU and GPU lines (Off, On; On) | Version and hardware off, every line on |
| | Menu size | Small, Medium, Large | Medium |
| | Game speed | Per frame, Real time | Real time |
| | Field of view | 50% to 150%, in steps of 5 (changes at once in play; cutscenes keep their own view) | 100% (original) |
| | Text speed | Normal, 2x, 4x, Instant | Normal |
| | Fast forward | Off, Hold, Toggle (the key under <kbd>Esc</kbd>, or both sticks clicked in, runs the game four times as fast) | Off |
| | Text size | Original, 110%, 125%, 150%, 175% (dialogue, Navi and signs) | Original |
| | Skip title screen | Off, On (after a restart) | Off |
| | Game language | The game's 16 languages, each by its own name (after a restart) | `language.txt`'s, else English (US) |
| | Menu language | Auto (the game's language), or English, Português (Brasil), Español (Latinoamérica), Español (España), Français, Deutsch, Italiano, Nederlands, Polski, Русский, 日本語, 한국어, 简体中文, 繁體中文 | Auto |
| | Discord status | Off, On ("Playing Hookshot" and the time played in your Discord status, while Discord runs on this PC) | On |
| | Skip opening | Off, On (skips the new-game opening: the story movie and Navi waking Link; later cutscenes and the title screen stay) | Off |
| | Bug report | Saves a report into a new folder in `bug-reports` in the game folder; nothing is sent | |
| Controls | Controller in background | Off, On | Off |
| | Mouse camera | As the stick, Native, Off | As the stick |
| | Disable camera centering | Off, On | Off |
| | Mouse sensitivity | 0.10 to 5.00, in steps of 0.10 | 1.00 |
| | Invert mouse vertical | Off, On | Off |
| | Invert mouse horizontal | Off, On | Off |
| | Invert camera X | Off, On | Off |
| | Invert camera Y | Off, On | Off |
| | Camera speed | 50% to 400%, in steps of 25 | 100% |
| | Stick dead zone | Default (24%), 5%, 10%, 15%, 20%, 30% | Default (24%) |
| | Rumble strength | Off, 25% to 150%, in steps of 25 | Off |
| | Layout preset | Nintendo (Def), Xbox / PC, Swap Face; Custom once you bind a button yourself (on the Controls page) | Nintendo (Def) |
| | Button prompts | Auto, Switch, Xbox, PlayStation 4, PlayStation 5, Steam Deck, Steam Controller, Keyboard (on the Controls page; changes at once where the game allows it, else after a restart) | Auto |
| | Motion | Opens the Motion page: Motion controls (Off, On; On), Motion sensitivity X (10% to 600%) and Y (10% to 300%), in steps of 10 (100%), Invert motion X and Y (Off, On; Off), Motion deadzone (Low, Standard, High; Standard) | |
| | Walk mode | Hold, Toggle | Hold |
| | Walk speed | 15% to 90%, in steps of 5 | 45% |
| | Controls | Opens the Controls page | |
| | Menu shortcut | Insert or F1; F1 only; Insert, F1 or Esc | Insert, F1 or Esc |
| | Compact menu key | Right Shift, Right Ctrl | Right Shift |
| Debug | Debug tools | Off, On (while on, the tools below it: Heart protection, No-clip flight, Mark position, Return to mark, Set time, Inventory item, Change quantity, Free camera, Teleport, Switch age, Inventory, Movement speed, Infinite magic, Fly) | Off |
| | Autosave: | Off, On (works with Debug tools off; Off skips the game's autosaves, and you can still save yourself) | On |
| | Player: Damage taken | Half, Normal, Double, Quadruple (changes at once, while Debug tools is on; Half rounds damage up to a quarter heart; Heart protection wins) | Normal |
| | Developer: Save my pipeline list | Saves a zip of the pipelines your play built into Downloads, for the "Submit your pipelines" issue; nothing is uploaded | |
| | Developer: Frame pacing | Off, On | On; a quality preset sets it |
| | Developer: Threaded rendering | Auto, On, Off (after a restart). Auto is On with 12 or more processor threads for the game | Auto |
| | Developer: Descriptor reuse | Off, On (changes at once) | On |
| | Developer: Sampler cache | Off, On (changes at once) | Off |
| | Developer: Robust buffers | Auto, Off, On (after a restart) | Auto |
| | Developer: ASTC as RGBA8 | Off, On (after a restart) | Off |
| | Developer: Intel shader compiles | Auto, Side by side, One at a time (after a restart; Intel graphics on Windows only) | Auto |
| | Developer: Intel quick compute builds | Off, On (changes at once; Intel graphics on Windows only) | On |
| | Developer: Set up for a weak laptop | Sets the rows for integrated graphics with 4 processor threads or fewer at once (integrated graphics only; the handheld profile after a restart) | |

### About some settings

- **Threaded rendering:** On draws the picture on threads of its own, beside the game's, so the game can go on to its
  next frame sooner: a higher frame rate on a processor with threads to spare. It is still being tested and can show
  flashes. Off draws it on the game's own thread. Auto chooses by your processor: On with 12 or more threads for the
  game, Off with fewer, and Off wherever it is not safe. It applies after a restart.
- **Walk mode** and **Walk speed:** on the keyboard the movement keys push the stick all the way, so Link runs. While
  the Walk key is held (<kbd>Caps Lock</kbd> unless you change it on the Controls page), they push it only Walk speed of
  the way, and he walks; with Walk mode on Toggle, one press walks and the next runs again. 15% is his slowest walk, 45%
  to 50% his fastest; from 55% up he jogs, then runs. Controllers, the mouse and the camera keys are not changed. In
  `hookshot_options.ini` the Walk key is `key_walk` (the control's name is `walk`).
- **HUD layout:** on a screen that is not 16:9, Screen's edges puts the hearts, buttons and minimap at the screen's own
  edges and corners; Middle 16:9 keeps them where they are at 16:9, in the middle. **Ultrawide menus** does the same
  for the pause, item and map menus.
- **Rumble strength** is off until you turn it up: 100% is the game's own rumble.

## Change one thing at a time

When something looks or runs wrong, change a single setting and compare the same place in the game. To report a
performance problem, follow the [common issues](common-issues.md); for bindings and controller
layouts, see the Controls tab in the [settings table](#settings-table).
