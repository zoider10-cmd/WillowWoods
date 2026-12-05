"""The Willow Woods client: between a game folder playing an Archipelago game and the room (started 2026-12-04).

It reads the folder's files, as the game writes them, once a second (mailbox.py): every check the game's record
(rando/collected.txt) has collected is sent to the room, by the table the seed tool wrote beside the seed
(archipelago_checks.txt); every item the room sends this player is written to the mailbox, rando/ap_inbox.txt, for the
game to give (host/hos_main.c oot_ap_mailbox: one at a time, by a count kept in the save). A Triforce Hunt is won when
the pieces of the checks found and those other worlds sent are the number it asks for, as the game counts them; any other
seed when the game says Ganon was beaten in a save of this room (rando/ap_goal.txt).

It sends nothing when the folder plays no Archipelago game, or another room's (the seed's stamp names the room's seed:
rando_seed.py ap_mark), and nothing from a record of another seed. The slot's name is the game file's
(rando/archipelago.apww.json), so it need not be typed.

Run it with Archipelago's own Python, from Archipelago's folder (the world copied into its worlds folder):
    python -m worlds.willow_woods.client --game "<game folder>" --connect localhost:38281
or from Archipelago's Launcher, "Willow Woods Client", then /game <game folder> in its window.
"""
import asyncio
import json
import os

from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, handle_url_arg, logger, server_loop
from NetUtils import ClientStatus

from . import mailbox

GAME = "Willow Woods"
GAME_FILE = "rando/archipelago.apww.json"   # (rando_seed.py AP_GAME_FILE, in the game folder's rando)
LOOK_EVERY = 1.0


class WillowCommands(ClientCommandProcessor):
    def _cmd_game(self, folder: str = "") -> bool:
        """The game folder (with hookshot.exe) this client watches: /game <folder>"""
        if folder:
            self.ctx.set_folder(folder)
        self.output("Game folder: %s" % (self.ctx.folder or "none chosen (/game <folder>)"))
        return True

    def _cmd_status(self) -> bool:
        """What the game folder plays, and how many of its checks were sent"""
        self.output(self.ctx.status())
        return True


class WillowContext(CommonContext):
    game = GAME
    command_processor = WillowCommands
    items_handling = 0b101   # (items of the other worlds and the starting items: our own checks give theirs in the game)

    def __init__(self, server_address, password, folder=None):
        super().__init__(server_address, password)
        self.folder = None
        self.receive = {}
        self.slot_name = None
        self.said = set()
        self.sent = 0
        self.inbox_count = -1
        if folder:
            self.set_folder(folder)

    def set_folder(self, folder):
        self.folder = os.path.abspath(folder)
        self.receive, self.slot_name, self.inbox_count = {}, None, -1
        try:
            with open(os.path.join(self.folder, GAME_FILE), encoding="utf-8") as f:
                data = json.load(f)
            self.receive = data.get("receive") or {}
            self.slot_name = data.get("slot")
        except (OSError, ValueError):
            logger.info("%s plays no Archipelago game (no %s): choose its game file in the launcher's Archipelago bar first." % (self.folder, GAME_FILE))
            return
        if not self.auth and self.slot_name:
            self.auth = self.slot_name
        logger.info("Watching %s (%s's game)." % (self.folder, self.slot_name))

    def say_once(self, key, text):
        if key not in self.said:
            self.said.add(key)
            logger.info(text)

    def status(self):
        if not self.folder:
            return "No game folder chosen (/game <folder>)."
        first = mailbox.stamp(self.folder)
        return "%s: room %s, %d check(s) sent by this client, %d item(s) in the mailbox." % (
            self.folder, mailbox.room_seed(first) or "none (a plain seed)", self.sent, max(self.inbox_count, 0))

    async def server_auth(self, password_requested: bool = False):
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict):
        if cmd == "Connected":
            self.inbox_count = -1
            settings = (args.get("slot_data") or {}).get("settings")
            first = mailbox.stamp(self.folder) if self.folder else None
            if settings and first and not first.startswith(settings + " archipelago "):
                logger.info("The game folder's seed was not made with this slot's settings: is it the right folder?")

    async def look(self):
        """once a second: send the checks collected, write the mailbox"""
        if not self.folder or self.slot is None:
            return
        first = mailbox.stamp(self.folder)
        seed = mailbox.room_seed(first)
        if seed is None:
            self.say_once(("plain", first), "The game folder's seed is a plain one, not this room's: nothing is sent. "
                                            "Choose the room's game file in the launcher's Archipelago bar, then Play once.")
            return
        if self.server_seed_name and seed != self.server_seed_name:
            self.say_once(("other", seed), "The game folder plays another room's game (%s, this room is %s): nothing is sent." % (seed, self.server_seed_name))
            return
        ids = mailbox.table(self.folder)
        # (the game's word on the save, read before the record and again after: a save of another seed is never sent from)
        ours = mailbox.save_ok(self.folder, seed)
        done = mailbox.collected(self.folder, first) if ours else None
        ours = ours and mailbox.save_ok(self.folder, seed)
        if not ours:
            done = None
            self.say_once(("save", seed, bool(mailbox._lines(self.folder, mailbox.SAVE))),
                          "Waiting for the game: nothing is sent until it plays a save begun with this room's seed "
                          "(start a new game with this seed; an older save's finds are never sent).")
        if ids is None:
            self.say_once(("table", first), "The seed has no table of its checks (archipelago_checks.txt): Play once with this seed tool.")
        elif done is not None:
            new = await self.check_locations({ids[n] for n in done if n in ids})
            if new:
                self.sent += len(new)
                logger.info("Sent %d check(s) found in the game." % len(new))
            sent = sum(1 for it in self.items_received
                       if (self.receive.get(self.item_names.lookup_in_game(it.item, GAME)) or "").split("@")[0] == mailbox.PIECE)
            won = mailbox.pieces(self.folder, done, sent)
            if won and won[0] >= won[1] and not self.finished_game:
                await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
                self.finished_game = True
                logger.info("Triforce Hunt won: %d of %d pieces. The room is told." % won)
            elif won is None and not self.finished_game and mailbox.ganon_beaten(self.folder, seed):   # (Ganon's goal)
                await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
                self.finished_game = True
                logger.info("Ganon is beaten: the game is won. The room is told.")
        if len(self.items_received) != self.inbox_count:
            items = [(self.receive.get(self.item_names.lookup_in_game(it.item, GAME)), self.player_names.get(it.player, str(it.player)),
                      self.item_names.lookup_in_game(it.item, GAME)) for it in self.items_received]
            if mailbox.write_inbox(self.folder, self.server_seed_name or seed, self.auth or "", items):
                logger.info("The mailbox holds %d item(s) from the room." % len(items))
            self.inbox_count = len(self.items_received)

    def run_gui(self):
        from kvui import GameManager

        class WillowManager(GameManager):
            logging_pairs = [("Client", "Archipelago")]
            base_title = "Archipelago Willow Woods Client"

        self.ui = WillowManager(self)
        self.ui_task = asyncio.create_task(self.ui.async_run(), name="UI")


async def watch(ctx: WillowContext):
    while not ctx.exit_event.is_set():
        try:
            await ctx.look()
        except Exception:   # (a file half written, a room gone: tried again in a second)
            logger.exception("Willow Woods client: reading the game folder")
        try:
            await asyncio.wait_for(ctx.exit_event.wait(), LOOK_EVERY)
        except asyncio.TimeoutError:
            pass


def own_game():
    """the game folder of the PC that made this world (data/local.json, ap_setup.py), or None"""
    try:
        import pkgutil
        raw = pkgutil.get_data(__package__ or "worlds.willow_woods", "data/local.json")
        game = json.loads(raw.decode("utf-8")).get("game") if raw else None
    except (OSError, ValueError, ImportError):
        game = None
    return game if game and os.path.isdir(game) else None


def launch(*args: str):
    async def main(a):
        ctx = WillowContext(a.connect, a.password, a.game or own_game())
        if a.name:
            ctx.auth = a.name
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
        watcher = asyncio.create_task(watch(ctx), name="Willow Woods watcher")
        if gui_enabled:
            ctx.run_gui()
        ctx.run_cli()
        await ctx.exit_event.wait()
        await watcher
        await ctx.shutdown()

    import colorama
    parser = get_base_parser(description="Willow Woods client: sends a game folder's checks, receives its items.")
    parser.add_argument("--game", default=None, help="The game folder (with hookshot.exe) playing the room's game.")
    parser.add_argument("--name", default=None, help="The slot's name (default: the game file's).")
    parser.add_argument("url", nargs="?", help="Archipelago connection url")
    a = handle_url_arg(parser.parse_args(args), parser=parser)
    colorama.just_fix_windows_console()
    asyncio.run(main(a))
    colorama.deinit()


if __name__ == "__main__":
    import sys
    import Utils
    Utils.init_logging("WillowWoodsClient", exception_logger="Client")
    launch(*sys.argv[1:])
