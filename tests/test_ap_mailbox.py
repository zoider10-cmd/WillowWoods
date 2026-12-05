"""The Willow Woods client's files (tools/rando/archipelago/willow_woods/mailbox.py), on a made-up game folder, without Archipelago.

The room's seed is read from the stamp's mark as rando_seed.py writes it (ap_mark), none from a plain seed's; the table
gives each Tracker line its check's id as the world numbers them (logic.location_id); the record counts only when it
is of this seed, pots' "<n>:<progress>" lines too; a Triforce Hunt's pieces are counted from the checks the record
holds and the pieces other worlds sent; the mailbox is written whole, and not again when nothing changed. The client registers in Archipelago's Launcher
and asks for the other worlds' items and the starting items.

    python -I -B tests/test_ap_mailbox.py
"""
import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando", "archipelago", "willow_woods"))
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import logic  # noqa: E402
import mailbox  # noqa: E402
import rando_seed as S  # noqa: E402


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def put(game, tail, text):
    path = os.path.join(game, tail)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    check(mailbox.LOCATION_BITS == logic.LOCATION_BITS, "the client numbers checks otherwise than the world")
    check((mailbox.TABLE, mailbox.RECORD) == ("mods/rando-seed/" + S.AP_CHECKS, "rando/collected.txt") and
          mailbox.TRIFORCE == "mods/rando-seed/" + S.TRIFORCE_FILE, "the client reads other files than the seed tool and the game write")
    with tempfile.TemporaryDirectory() as game:
        first = "placement 61 seed 1 chests 3 triforce 2 of 3 archipelago 36354179391299068864-6051b3a729"
        put(game, mailbox.STAMP, first + "\nfixes 131\n")
        check(mailbox.stamp(game) == first and mailbox.room_seed(first) == "36354179391299068864", "the room's seed is not read from the stamp")
        check(mailbox.room_seed("placement 61 seed 1 chests 3") is None, "a plain seed is taken for a room's")
        check(mailbox.table(game) is None, "a seed without the table has one")
        hashes = [0xFFF0000000000001, 0x0000000000000abc, 0x123456789abcdef0]
        put(game, mailbox.TABLE, "\n".join(S.ap_check_lines(hashes + [None])) + "\n")
        ids = mailbox.table(game)
        check(ids == {i: logic.location_id("%016x" % h) for i, h in enumerate(hashes)}, "the table's ids are not the world's: %r" % ids)
        check(mailbox.collected(game, first) is None, "a missing record counts")
        # (Ganon's goal: the game's word, for this room only)
        check(not mailbox.ganon_beaten(game, "363"), "a game that has said nothing is taken as won")
        for word, won in (("seed 364 ganon", False), ("seed 363 other", False), ("seed 363 ganon", True)):
            put(game, mailbox.GOAL, word + "\n")
            check(mailbox.ganon_beaten(game, "363") is won, "the game's word %r on Ganon is read as %s" % (word, not won))
        # (the game's word on the save being played: nothing is sent without "ok" for this room)
        check(not mailbox.save_ok(game, "36354179391299068864"), "a game that has said nothing of its save is sent from")
        for word, ok in (("seed 36354179391299068864 other", False), ("seed 111 ok", False), ("", False), ("seed 36354179391299068864 ok", True)):
            put(game, mailbox.SAVE, word + "\n")
            check(mailbox.save_ok(game, "36354179391299068864") is ok, "the game's word %r on its save is read as %s" % (word, not ok))
        put(game, mailbox.RECORD, "seed placement 61 seed 1 chests 3\n0\n2\n")
        check(mailbox.collected(game, first) is None, "a record of another seed counts")
        put(game, mailbox.RECORD, "seed %s\n0\n2:17\n" % first)
        done = mailbox.collected(game, first)
        check(done == {0, 2}, "the record's checks, a pot's among them: %r" % done)
        check(mailbox.pieces(game, done) is None, "a seed without Triforce Hunt counts pieces")
        put(game, mailbox.TRIFORCE, "2 3\n")
        row = lambda item: "Area|Chest|Folder|CA|0.0 0.0 0.0|-|0000000000000001|%s" % item
        put(game, mailbox.CHECKS, "# kinds\n%s\n%s\n%s\n" % (row(mailbox.PIECE), row(mailbox.PIECE), row("Item_Bottle")))
        check(mailbox.pieces(game, done) == (1, 2), "the pieces found: %r" % (mailbox.pieces(game, done),))
        check(mailbox.pieces(game, {0, 1}) == (2, 2), "two pieces of two do not win")
        check(mailbox.pieces(game, {2}, 2) == (2, 2), "the pieces other worlds sent are not counted with those found")
        items = [("Item_Hookshot", "Finder", "Hookshot"), (None, "Fin|der", "Some\nthing")]
        check(mailbox.write_inbox(game, "363", "Owner", items) == 1, "the mailbox was not written")
        with open(os.path.join(game, mailbox.INBOX), encoding="utf-8") as f:
            lines = f.read().splitlines()
        check(lines[1:] == ["seed 363 Owner", "0|Item_Hookshot|Finder|Hookshot", "1|-|Fin/der|Some thing"], "the mailbox: %r" % lines)
        check(mailbox.write_inbox(game, "363", "Owner", items) == 0, "an unchanged mailbox is written again")
        check(not os.path.exists(os.path.join(game, mailbox.INBOX + ".new")), "the mailbox's new file is left behind")
    src = open(os.path.join(ROOT, "tools", "rando", "archipelago", "willow_woods", "client.py"), encoding="utf-8").read()
    world = open(os.path.join(ROOT, "tools", "rando", "archipelago", "willow_woods", "__init__.py"), encoding="utf-8").read()
    check("ours = mailbox.save_ok(self.folder, seed)" in src and "done = mailbox.collected(self.folder, first) if ours else None" in src and
          "ours = ours and mailbox.save_ok(self.folder, seed)" in src, "the client sends from a save the game has not said is this room's")
    check("elif won is None and not self.finished_game and mailbox.ganon_beaten(self.folder, seed):" in src,
          "Ganon's goal is not told to the room, or is told for a Triforce Hunt")
    check("items_handling = 0b101" in src and 'GAME_FILE = "rando/%s"' % S.AP_GAME_FILE in src, "the client asks for other items, or reads another game file")
    check('Component("Willow Woods Client", func=launch_client' in world, "the client is not in Archipelago's Launcher")
    print("ok: the Willow Woods client's files")


if __name__ == "__main__":
    main()
