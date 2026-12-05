# Co-op: playing Willow Woods together (coming soon)

> **Not in a release yet.** Co-op is being built and tested now. This page says how it will work, so you know what
> to expect. Steps you can follow will be added when it ships. Until then, no Willow Woods download includes co-op.

Co-op lets two or more people play the same randomizer seed at the same time, each on their own PC. You see each
other's Link running around Hyrule, and progress like opened chests is shared.

Co-op in Willow Woods is a port of **[Squadala!](https://github.com/daurosk/oot-remake-multiplayer)** by **daurosk**
and its contributors (GPL-3.0). Most of what co-op does is their work.

## How it differs from Archipelago

| | Co-op | [Archipelago](archipelago.md) |
|---|---|---|
| Who you play with | Others in **the same** Willow Woods seed | Players in any games Archipelago supports, each in their own world |
| See each other | Yes, the other Links appear in your game | No |
| Items | Shared progress in one world | Your items can be in their games, and theirs in yours |
| Available | Coming soon | Now (v0.1.14 and newer) |

## What you'll need

- Willow Woods on every player's PC, all on the **same version**, each built from **that player's own copy** of the
  game.
- **The same seed:** every player makes it in their own launcher with the same seed number and the same Randomizer
  settings. Copy the seed's ID from the launcher and share it. Nobody sends seed files or game files, ever.
- One player runs a small **co-op server** program, and everyone else connects to it.

## How it will work

Everything is on the launcher's **Co-op** page.

1. **Host.** One player makes the seed they want to play, picks a join password, and presses **Copy invite**. The invite
   is one line holding their address, the password and the seed ID. They send it to the others.
   - On one home network it works as is.
   - Over the internet the host opens the co-op port on their router (UDP, 27570), or the group uses a VPN.
2. **Join.** Each other player presses **Paste invite**. Their launcher switches to joining the host and takes the
   host's seed (it asks first if they had another seed chosen).
3. **Play.** Everyone presses **Play** as usual. The first player to join is the host, and everyone follows the
   host's save.

If someone's seed doesn't match the host's, the server turns them away. Pasting the invite again fixes it.

## What's shared

- **Each other's Link**, in each player's own tunic colour.
- **Where everyone is:** each player shows as a coloured dot on the minimap and the Map page (in testing now).
- **The world:** opened chests, keys, Gold Skulltulas, one-time pickups and many story scenes.
- **Item counts** such as hearts and keys.
- **Enemies and objects** in the map you're in together.

Each player keeps their own save file. Voice chat is not part of Willow Woods' co-op.

## Known limits (for now)

- **Tested with 2 players.** Squadala! allows up to 16.
- **Opening the same chest, or buying from the same shelf, at the same moment** gave the item to both players. A fix
  is now working in testing: the chest shows as open, or the shelf as empty, for everyone else as soon as one player
  takes it.
- **One game per PC.** Two games on one PC need more graphics memory than most cards have, and only one launcher
  opens at a time.
- **The Tracker:** a pot another player breaks doesn't tick on your Tracker. Chests they open should tick; that hasn't
  been tried yet.
- **Not with Master Quest**, and **not with Archipelago** in the same game. Neither has been tried.

## Please don't

- **Send anyone your game files, seed files or anything built from your game.** Every player builds their own.
- **Share the join password in public.**
- **Mix Willow Woods versions or seed settings** in one group.

Questions or want to help test? Ask in the [Willow Woods Discord](https://discord.gg/NvrtcfgACm).
