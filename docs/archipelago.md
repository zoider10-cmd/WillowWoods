# Playing Willow Woods in Archipelago

[Archipelago](https://archipelago.gg) links randomizers together into one shared game, called a **multiworld**. Your
items can be in other players' games and theirs can be in yours. When you open a chest that holds a friend's item, it
goes to them. When they find one of yours, it shows up in your game. The other players can be playing Willow Woods or
any other game Archipelago supports.

This guide walks you through it from the start. You don't need to have used Archipelago before.

## Words you'll see

- **Room**: one shared game. One person makes it, and everyone connects to it.
- **Host**: the person who makes the room.
- **YAML** (`.yaml`): a small file with your name and settings. Everyone gives theirs to the host.
- **APWorld** (`.apworld`): the file that teaches Archipelago what Willow Woods is.
- **Client**: a small window ("Willow Woods Client") that passes items between your game and the room while you play.

## What you need

- Willow Woods v0.1.14 or newer, already built and working, with the **Randomizer** turned on.
- [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.8 or newer (the version it was tried with), installed on the same PC. On
  Windows, use the `Setup` file and install it with the default choices.
- Everyone in the room who plays Willow Woods must be on the **same Willow Woods version**. The launcher shows the
  version.

## Step 1: Make your Archipelago files (every Willow Woods player)

1. Open the Willow Woods launcher and go to the **Randomizer** page.
2. Choose your Randomizer settings now. **These settings are locked in for the whole room**, so pick what you want
   first.
3. On the **Archipelago** bar, press **Set up...**.
4. Type the name you want to use in the room (up to 16 letters, numbers, spaces, `-` or `_`) and press **Make files**.
5. The `archipelago` folder inside your game folder opens. It holds three files:
   - `willow_woods.apworld`: **don't share this one.** It's made from your own copy of the game.
   - `<your name>.yaml`: your entry for the room. This one is safe to send to the host.
   - `HOW-TO-PLAY.txt`: a short version of this guide.
6. Double-click `willow_woods.apworld` so Archipelago installs it. You can also use Archipelago's Launcher and choose
   **Install APWorld**. Then close and reopen Archipelago's Launcher.

On Linux, use **Archipelago**, then **Make my files** in the launcher's menu.

## Step 2: Make the room (the host only)

The room has to be made by **someone who has Willow Woods**, because making it needs their `.apworld`. If nobody in
the group plays Willow Woods except you, you're the host.

1. Collect everyone's `.yaml` files, including your own.
2. Open Archipelago's folder (on Windows usually `C:\ProgramData\Archipelago`) and put every `.yaml` straight into its
   **`Players`** folder. Don't put them in `Players\Templates`, which only holds examples.
3. In Archipelago's Launcher, press **Generate**. It takes a little while. Afterwards the **`output`** folder has a new
   `.zip` file.
4. Start the room, using one of these two ways:
   - **On archipelago.gg:** upload the `.zip` on the site's "Host Game" page. It gives you an address like
     `archipelago.gg:38281`.
   - **From your own PC:** in Archipelago's Launcher, press **Host** and pick the `.zip`. Players on your PC use
     `localhost`. Players elsewhere need your PC's address, and port `38281` opened on your router.
5. Give each Willow Woods player **their own** file from the `.zip`: the one whose name ends in `.apww.json` and holds
   their name. Send everyone the room's address too.

## Step 3: Load your room's game (every Willow Woods player)

1. Open the Willow Woods launcher and go to the **Randomizer** page.
2. On the **Archipelago** bar, press **Choose game file...** and pick your `.apww.json` file.
3. The bar now says **Playing <your name>'s Archipelago game**.

**Don't change anything on the Randomizer page** until the room is over: no settings, no **New seed**, no **Paste seed
ID**. The room was made from your settings exactly. If they change, Play says so and won't start. Put them back as
they were to play again.

## Step 4: Connect and play

1. In Archipelago's Launcher, open **Willow Woods Client**.
2. In the box at the top, **delete what's there** (it starts as `archipelago.gg`) and type the room's address, such as
   `archipelago.gg:38281`. If the room runs on your own PC, type `localhost`. Then press **Connect**. The client finds
   your game folder by itself.
3. In the Willow Woods launcher, press **Play**.
4. **Start a NEW save.** Don't press Continue on an old save. Only a save started from the room's seed sends and
   receives items. An older save does nothing, so nothing gets lost.
5. Play! Keep the client open while you play.

## While you play

- **Checks you find** are sent to the room. If one held another player's item, they get it.
- **Items from other players** arrive one at a time with the usual "You got" scene. A light blue line names who sent
  it, such as "Finder sent you Small Key Ring (Fire Temple)". They wait until you're not in a cutscene or loading a
  map.
- **Another player's item** in your world looks like a mask held up over Link, with the words "You found another
  player's item!". On shop shelves and Deku Scrubs, it looks like an ordinary cheap item for now.
- **The Tracker** in the in-game menu still shows your checks as usual.
- **Saving and quitting is fine.** When you load the same save again, anything you missed arrives, and nothing comes
  twice.
- **Your goal** is beating Ganon, or collecting the Triforce Pieces you need in a Triforce Hunt. The room is told
  when you finish.
- Entrance shuffle and Boss shuffle are always off in Archipelago games.

## When the room is over

On the **Archipelago** bar, press **Leave**. Your next **Play** makes ordinary seeds from your settings again. The
room's file is kept beside your game in case you want it back.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Your Archipelago game was made with other Randomizer settings..." | A setting changed after Set up. Put it back, or press **Leave**. |
| Nothing is sent or received | Make sure the client says it's connected, and that you started a **new** save after choosing the game file. |
| The client can't connect | Check the address and the port number. For a room on your own PC, use `localhost`. |
| Generate fails for the host | Check that each `.yaml` is directly in `Players` (not `Players\Templates`), and that the host installed the `.apworld`. |
| You can't find your `.apww.json` | It's inside the room's `.zip` in Archipelago's `output` folder. Each Willow Woods player has their own. |

To test on your own, host a room from your own PC with Archipelago's Launcher, then type commands in the host window.
For example, `/send "<your name>" Hookshot` gives you a Hookshot.

Still stuck? Ask in the [Willow Woods Discord](https://discord.gg/NvrtcfgACm). Include what you see and your game's log
from the game folder's `logs` folder.
