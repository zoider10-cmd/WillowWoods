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

1. **Host.** One player makes the seed they want to play and presses **Copy invite**. This opens the **co-op server's
   window** (keep it open while you play) and copies the invite: one line holding the host's internet address, their
   address at home, a join password and the seed ID. They send it to the others in a private message.
   - It works from anywhere: players over the internet and players in the same house. Nobody changes router settings.
   - The server asks the host's router to open its port while it runs (UPnP), and learns the host's internet address
     from a public STUN server (Google's or Cloudflare's: they see the address, nothing of the game).
   - The invite stops working when the server's window closes. If it's started again, press Copy invite again and
     send the new invite.
2. **Join.** Each other player presses **Paste invite**. Their launcher switches to joining the host and takes the
   host's seed (it asks first if they had another seed chosen).
3. **Play.** Everyone presses **Play** as usual. A joining game finds the host by itself a few seconds after it
   starts: straight in when it can, or through the home network when the players are in the same house. Everyone
   follows the host's save.
4. **An answer code (only if needed).** When a router blocks the way in, the joining player's game says so on screen
   and copies an **answer code** for them (F1 shows it too). They send it to the host, who pastes it into the server's
   window (right-click) and presses Enter. A few seconds later both routers let the game through.

### When it still can't connect

Some internet connections can't be reached this way from either side. Many mobile networks, dorms and some providers
share one internet address between many homes (CGNAT), or give every address its own port (symmetric NAT). When both
the host's and a player's connections are like that, the player's game waits 3 minutes for the way through and then
says it found none.

Then use a free VPN, which puts both PCs on one private network over the internet:

1. Both players install the same free VPN: **[Radmin VPN](https://www.radmin-vpn.com/)** or
   **[Tailscale](https://tailscale.com/)**.
2. Both join the same network in it: in Radmin VPN, one player makes a network and the other joins it with its name
   and password; in Tailscale, the host shares their PC with the other player.
3. The host presses **Copy invite** again and sends the new invite. It now holds the host's VPN address too (the
   Co-op page shows it beside the home address).
4. The player presses **Paste invite** and **Play**. The page says "Joining the host through Radmin VPN" (or
   Tailscale), and the game goes through the VPN by itself.

If Windows asks whether coop_server may use the network, tick both Private and Public networks: Windows often calls
a VPN's network Public.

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
- **The Tracker:** chests another player opens and pots they break tick on your Tracker too. That has been checked
  in tests, not yet in a real game on two PCs.
- **Over the internet:** joining by the invite has been tested with two games on one PC. A test between two homes is
  still to do.
- **Not with Master Quest**, and **not with Archipelago** in the same game. Neither has been tried.

## Please don't

- **Send anyone your game files, seed files or anything built from your game.** Every player builds their own.
- **Share the join password in public.**
- **Mix Willow Woods versions or seed settings** in one group.

Questions or want to help test? Ask in the [Willow Woods Discord](https://discord.gg/NvrtcfgACm).
