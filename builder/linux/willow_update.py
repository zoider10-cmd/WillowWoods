"""Is there a newer Willow Woods? For willow_menu.py. It asks GitHub for Willow Woods' own releases, the list the Windows
launcher reads (launcher/Launcher.cs Fork.Api_Url), and never any other project's. It only looks: nothing is downloaded,
installed or written, and the one page it can open is the release's own,
named here and not by the answer. The version compared is the game's: hookshot_version.txt, written by its build.
user/hookshot_vk_version.txt is not read: it is the Windows renderer's, and an older folder's can name one of Mako's, whose
number is above all of ours. tests/test_willow_update.py. Python's standard library only.

linux_update.py is the project's old updater, from before Willow Woods: it is not used here."""
import json
import os
import re
import subprocess
import threading
import time
import urllib.request

RELEASES = "https://api.github.com/repos/zoider10-cmd/WillowWoods/releases?per_page=5"
PAGE = "https://github.com/zoider10-cmd/WillowWoods/releases/tag/"
ALL = "https://github.com/zoider10-cmd/WillowWoods/releases"   # (the page of them all)
AGENT = "WillowWoods-launcher"   # (as on Windows: nothing about the player or the PC)
TIMEOUT = 5        # seconds, of each wait for the network
ASKED_WAIT = 8     # seconds at most, when the player asks
START_WAIT = 1.0   # seconds at most before the first menu: later, the next menu shows it
LIMIT = 2 << 20
TAG = re.compile(r"v?\d{1,6}(?:\.\d{1,6}){1,3}(?:-[A-Za-z0-9.]{1,20})?", re.ASCII)


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None   # (an error, so "could not check": the list is at its own address or nowhere)


def fetch():
    request = urllib.request.Request(RELEASES, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.build_opener(_NoRedirects).open(request, timeout=TIMEOUT) as answer:
        data = answer.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("the answer is too long")
    return data


def number(tag):
    """(0, 1, 10) of "v0.1.10", without the zeros at its end (v1.2 is v1.2.0); None when it is no version"""
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        return None
    parts = [int(n) for n in re.match(r"v?([\d.]+)", tag, re.ASCII).group(1).split(".")]
    while parts and not parts[-1]:
        parts.pop()
    return tuple(parts)


def installed(game):
    """the version the game was built from, None when it does not say"""
    try:
        with open(os.path.join(game, "hookshot_version.txt"), encoding="utf-8", errors="replace") as f:
            for line in f.read(1 << 16).splitlines():
                key, _, value = line.partition("=")
                if key.strip() == "version":
                    return value.strip() if number(value.strip()) is not None else None
    except OSError:
        pass
    return None


def newest(data):
    """the list's first release, the newest, as on Windows (pre-releases too; a draft is not out); None when there is none"""
    releases = json.loads(data)
    if not isinstance(releases, list) or not all(isinstance(r, dict) for r in releases):
        raise ValueError("the answer is not a list of releases")
    out = [r for r in releases if not r.get("draft")]
    if not out:
        return None
    if number(out[0].get("tag_name")) is None:
        raise ValueError("the newest release's name is not a version")
    return out[0]["tag_name"]


class Check:
    """one look at the releases at a time, in the background: Play never waits for it"""

    def __init__(self, game, get=fetch):
        self.have, self.get = installed(game), get
        self.latest, self.done, self.thread = None, False, None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.latest, self.done = None, False
        self.thread = threading.Thread(target=self._look, daemon=True)
        self.thread.start()

    def _look(self):
        try:
            self.latest = newest(self.get())
            self.done = True
        except Exception as e:   # (no network, GitHub's limit, an answer that is none: never in the way of the menu)
            print("update check: %s: %s" % (type(e).__name__, e))

    def wait(self, seconds):
        if self.thread:
            self.thread.join(seconds)

    def newer(self):
        """the newer version's tag, None when there is none or it is not known"""
        if not self.done or self.latest is None or self.have is None:
            return None
        return self.latest if number(self.latest) > number(self.have) else None


def open_page(tag, popen=subprocess.Popen):
    """False when the release's page could not be opened"""
    return number(tag) is not None and open_address(PAGE + tag, popen)


def open_all(popen=subprocess.Popen):
    """False when the page of all the releases could not be opened"""
    return open_address(ALL, popen)


def open_address(address, popen):
    """(one of the two above.) The browser is not the menu's: it stays when the game starts"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and k != "LD_LIBRARY_PATH"}
    try:
        opener = popen(["xdg-open", address], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, env=env, start_new_session=True)
    except OSError:
        return False
    end = time.monotonic() + 3   # (some openers stay for as long as the browser does: that is one that worked)
    while opener.poll() is None and time.monotonic() < end:
        time.sleep(0.05)
    return not opener.poll()
