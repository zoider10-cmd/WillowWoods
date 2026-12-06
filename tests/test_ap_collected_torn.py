"""The Willow Woods client never reads a check the game is still writing (tools/rando/archipelago/willow_woods/mailbox.py
collected).

The game writes rando/collected.txt whole each time a check is found (host/hos_main.c oot_tracker_save: fopen "w", the
lines, fclose), and the client reads it every second. A read in the middle of that write saw the file cut anywhere: its
last line "12" of a "123" being written, and the client told the room check 12 was found. A check sent can't be taken back:
another world's item lost for good (found reading the v0.1.14 candidate, 2026-12-05). Every line the game writes ends with
its line end, so a last line without one is a line still being written: left out until the next read.

    python -I -B tests/test_ap_collected_torn.py
"""
import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando", "archipelago", "willow_woods"))
import mailbox  # noqa: E402


def put(game, text):
    path = os.path.join(game, mailbox.RECORD)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def main():
    first = "willow 1405 archipelago 12345678901234567890"
    bad = []
    with tempfile.TemporaryDirectory() as game:
        whole = "seed %s\n4\n12\n123\n7:2\n" % first
        put(game, whole)
        if mailbox.collected(game, first) != {4, 12, 123, 7}:
            bad.append("a whole record reads %r" % mailbox.collected(game, first))
        put(game, whole.replace("\n", "\r\n"))
        if mailbox.collected(game, first) != {4, 12, 123, 7}:
            bad.append("a whole record with Windows line ends reads %r" % mailbox.collected(game, first))
        # (every cut the write can leave: none may name a check the whole record doesn't, nor a number cut short)
        for cut in range(len(whole)):
            put(game, whole[:cut])
            got = mailbox.collected(game, first)
            if got is not None and not got <= {4, 12, 123, 7}:
                bad.append("the record cut after %d characters (%r) reads %r" % (cut, whole[:cut][-12:], got))
        put(game, "seed %s\n4\n12" % first)   # ("12" of a "123" being written: 12 is not in the record)
        got = mailbox.collected(game, first)
        if got is not None and 12 in got:
            bad.append("a last line cut short (%r of '123') is read as check 12" % "12")
    for b in bad[:8]:
        print("FAIL: " + b)
    if bad:
        return 1
    print("PASS: the client reads only whole lines of the record: a write it reads in the middle of names no other check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
