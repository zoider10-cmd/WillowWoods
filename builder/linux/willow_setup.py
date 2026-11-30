"""The install window (GTK 4 and libadwaita) for willow_install.py, as willow_settings.py is for the settings: a program of
its own, run with the system's Python. It only shows and asks. It opens no file and starts nothing: what is chosen goes to
willow_install.py, a line of JSON each, which checks and does it, and says how it goes in the same way. When this window is
gone, for whatever reason, a build still going is stopped.

    out: {"do": "shown" | "target" | "check" | "install" | "cancel" | "shortcut", ...}
    in:  {"event": "start" | "target" | "checked" | "progress" | "ended" | "shortcut", ...}
"""
import json
import os
import sys
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

# (before anything of it is used: an error in a window's start is only printed, and the program ends as if all were well)
if (Adw.get_major_version(), Adw.get_minor_version()) < (1, 5):
    sys.exit("This window needs libadwaita 1.5 or newer. This system has %d.%d."
             % (Adw.get_major_version(), Adw.get_minor_version()))

TITLE = "Install Willow Woods"
# (willow_install.py's AFTER)
AFTER = "\n\nChoose Play, and the menu helps you make your first randomizer seed. The first start also prepares the " \
        "game's graphics. That took about 5 minutes on a fast PC, and can take much longer on others. The window can stay " \
        "black meanwhile. Leave it running."


def label(text="", *classes, **more):
    made = Gtk.Label(label=text, wrap=True, xalign=0, **more)
    made.set_wrap_mode(2)   # (a long folder name is broken where it must be)
    for name in classes:
        made.add_css_class(name)
    return made


class Window(Adw.ApplicationWindow):
    def __init__(self, app, send):
        super().__init__(application=app, title=TITLE, default_width=680, default_height=640)
        self.send, self.languages = send, []
        self.source = self.folder = None
        self.building, self.leaving, self.started = False, False, 0
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        for name, page in (("choose", self.choose_page()), ("checked", self.checked_page()),
                           ("build", self.build_page()), ("end", self.end_page())):
            self.pages.add_named(page, name)
        view.set_content(self.pages)
        self.set_content(view)
        self.connect("close-request", self.closing)
        self.refresh()

    # ---- the pages ----
    def page(self, title, *widgets, buttons=()):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=18, margin_bottom=18, margin_start=18,
                      margin_end=18)
        box.append(label(title, "title-2"))
        for widget in widgets:
            box.append(widget)
        scrolled = Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=620), vexpand=True,
                                      hscrollbar_policy=Gtk.PolicyType.NEVER)
        bottom = Gtk.Box(spacing=8, halign=Gtk.Align.END, margin_top=10, margin_bottom=10, margin_start=14, margin_end=14)
        for button in buttons:
            bottom.append(button)
        whole = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        whole.append(scrolled)
        whole.append(bottom)
        return whole

    def button(self, text, act, *classes):
        made = Gtk.Button(label=text)
        for name in classes:
            made.add_css_class(name)
        made.connect("clicked", lambda _button: act())
        return made

    def row(self, title, act):
        row = Adw.ActionRow(use_markup=False, title=title, subtitle_lines=0)
        button = self.button("Choose…", act)
        button.set_valign(Gtk.Align.CENTER)
        row.add_suffix(button)
        row.set_activatable_widget(button)
        return row

    def choose_page(self):
        group = Adw.PreferencesGroup()
        self.source_row = self.row("Your copy of the game", self.pick_source)
        self.folder_row = self.row("Where to install it", self.pick_folder)
        self.language = Gtk.DropDown(valign=Gtk.Align.CENTER)
        language = Adw.ActionRow(use_markup=False, title="The game's language")
        language.add_suffix(self.language)
        for row in (self.source_row, self.folder_row, language):
            group.add(row)
        self.next = self.button("Check", self.ask_check, "suggested-action")
        return self.page(TITLE, label("The game is built on this PC, from your own copy. Your game file is only read, and "
                                      "nothing is uploaded. It can take a long time, and needs about 60 GB free."), group,
                         label("Only a new or empty folder is used, or one whose install didn't finish. Another game, and "
                               "its saves, are never changed.", "dim-label"),
                         buttons=(self.button("Cancel", self.close), self.next))

    def checked_page(self):
        self.checked_title = label("", "title-4")
        self.checked_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.install = self.button("Install", self.ask_install, "suggested-action")
        return self.page("Before installing", self.checked_title, self.checked_list,
                         buttons=(self.button("Back", lambda: self.show_page("choose")), self.install))

    def build_page(self):
        self.stage = label("", "title-4")
        self.bar = Gtk.ProgressBar(show_text=True)
        self.time = label("", "dim-label")
        self.stop = self.button("Cancel the install", self.ask_cancel, "destructive-action")
        return self.page("Installing Willow Woods", self.stage, self.bar, self.time,
                         label("You can use your PC meanwhile, but it may be slow. Keep it on, and plugged in if it's a "
                               "laptop."), buttons=(self.stop,))

    def end_page(self):
        self.end_title, self.end_text = label("", "title-4"), label("", selectable=True, can_focus=False)
        self.shortcut = self.button("Add to the applications menu", self.ask_shortcut)
        self.shortcut.set_halign(Gtk.Align.START)
        self.shortcut_text = label("")
        self.again = self.button("Back", lambda: self.show_page("choose"))
        self.finish = self.button("Close", self.close, "suggested-action")
        return self.page(TITLE, self.end_title, self.end_text, self.shortcut, self.shortcut_text,
                         buttons=(self.again, self.finish))

    def show_page(self, name):
        self.pages.set_visible_child_name(name)
        self.refresh()

    def refresh(self):
        self.source_row.set_subtitle(self.source or "A .nup or .nx file")
        self.folder_row.set_subtitle(self.folder or "")
        self.next.set_sensitive(bool(self.source and self.folder and self.languages))

    # ---- what is chosen ----
    def pick_source(self):
        files = Gtk.FileFilter()
        files.set_name("Game files (.nup, .nx)")
        for suffix in ("nup", "nx"):
            files.add_suffix(suffix)
        dialog = Gtk.FileDialog(title="Choose your copy of the game", default_filter=files)
        dialog.open(self, None, lambda d, result: self.picked(d.open_finish, result, self.picked_source))

    def pick_folder(self):
        dialog = Gtk.FileDialog(title="Choose where to install Willow Woods")
        dialog.select_folder(self, None, lambda d, result: self.picked(d.select_folder_finish, result, lambda path:
                                                                       self.send({"do": "target", "folder": path})))

    def picked(self, finish, result, use):
        try:
            path = finish(result).get_path()
        except GLib.Error:
            return   # (closed)
        if path:
            use(path)
        else:
            self.say("That place can't be used", "Choose one on this PC or on a drive connected to it.")

    def picked_source(self, path):
        self.source = path
        self.refresh()

    def choice(self, do):
        return {"do": do, "source": self.source, "folder": self.folder,
                "language": self.languages[self.language.get_selected()][0]}

    def ask_check(self):
        self.asked = self.choice("install")   # (what is checked is what is installed)
        self.checked_title.set_label("Checking…")
        self.fill([])
        self.install.set_sensitive(False)
        self.install.set_label("Install")
        self.show_page("checked")
        self.send(dict(self.asked, do="check"))

    def fill(self, items):
        while self.checked_list.get_first_child():
            self.checked_list.remove(self.checked_list.get_first_child())
        for icon, kind, text in items:
            box = Gtk.Box(spacing=10)
            picture = Gtk.Image(icon_name=icon, valign=Gtk.Align.START)
            picture.add_css_class(kind)
            box.append(picture)
            box.append(label(text, hexpand=True))
            self.checked_list.append(box)

    def ask_install(self):
        self.building, self.started = True, time.monotonic()
        self.stage.set_label("Starting…")
        self.bar.set_fraction(0)
        self.stop.set_sensitive(True)
        self.tick()
        GLib.timeout_add_seconds(1, self.tick)
        self.show_page("build")
        self.send(self.asked)

    def tick(self):
        seconds = int(time.monotonic() - self.started)
        self.time.set_label("Time so far: %d:%02d:%02d" % (seconds // 3600, seconds // 60 % 60, seconds % 60))
        return self.building

    # ---- what willow_install.py says ----
    def told(self, message):
        event = message.get("event")
        if event == "start":
            self.languages = message["languages"]
            self.language.set_model(Gtk.StringList.new([name for _, name in self.languages]))
            codes = [code for code, _ in self.languages]
            self.language.set_selected(codes.index(message["language"]) if message["language"] in codes else 0)
            self.folder = message["folder"]
        elif event == "target":
            self.folder = message["folder"]
        elif event == "checked":
            wrong, maybe = message["wrong"], message["maybe"]
            self.checked_title.set_label("Willow Woods can't be installed yet" if wrong else
                                         "Ready, but please read this first" if maybe else "Everything looks ready")
            self.fill([("dialog-error-symbolic", "error", t) for t in wrong] +
                      [("dialog-warning-symbolic", "warning", t) for t in maybe] +
                      ([] if wrong else [("folder-symbolic", "dim-label", "It will be installed in " + self.asked["folder"])]))
            self.install.set_label("Install anyway" if maybe and not wrong else "Install")
            self.install.set_sensitive(not wrong)
        elif event == "progress" and self.building:
            self.bar.set_fraction(min(1.0, max(0.0, message["share"])))
            if "text" in message and self.stop.get_sensitive():
                self.stage.set_label(message["text"])
        elif event == "ended":
            self.ended(message)
        elif event == "shortcut":
            self.shortcut_text.set_label(message["text"])
            self.shortcut.set_sensitive(not message["ok"])
        self.refresh()

    def ended(self, message):
        self.building = False
        ok = message["ok"]
        if self.leaving and not ok:
            self.close()
            return
        self.leaving = False
        self.end_title.set_label("Willow Woods is installed" if ok else "The install was cancelled" if message["cancelled"]
                                 else "The install didn't finish")
        self.end_text.set_label(message["text"] + (AFTER if ok else ""))
        self.shortcut.set_visible(ok)
        self.shortcut.set_sensitive(True)
        self.shortcut_text.set_label("")
        self.again.set_visible(not ok)
        self.finish.set_label("Continue" if ok else "Close")
        self.show_page("end")

    def ask_shortcut(self):
        self.shortcut.set_sensitive(False)
        self.send({"do": "shortcut"})

    # ---- stopping ----
    def say(self, heading, body):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("ok", "OK")
        dialog.present(self)

    def ask_cancel(self):
        dialog = Adw.AlertDialog(heading="Cancel the install?",
                                 body="What was made so far stays in the game folder, so you can continue later.")
        dialog.add_response("keep", "Keep installing")
        dialog.add_response("stop", "Cancel the install")
        dialog.set_response_appearance("stop", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("keep")
        dialog.set_close_response("keep")
        dialog.connect("response", self.cancel_answered)
        dialog.present(self)

    def cancel_answered(self, _dialog, response):
        if response == "stop" and self.building:
            self.stop.set_sensitive(False)
            self.stage.set_label("Stopping…")
            self.send({"do": "cancel"})
        elif self.stop.get_sensitive():   # (once it is being stopped, it is)
            self.leaving = False

    def closing(self, _window):
        if not self.building:
            return False
        if self.stop.get_sensitive() and self.get_visible_dialog() is None:
            self.leaving = True
            self.ask_cancel()
        return True


def main():
    lock = threading.Lock()

    def send(message):
        with lock:
            print(json.dumps(message), flush=True)
    app = Adw.Application(application_id="io.github.zoider10_cmd.WillowWoods.Install", flags=Gio.ApplicationFlags.NON_UNIQUE)

    def listen(window):
        for line in sys.stdin:
            GLib.idle_add(lambda m: window.told(m) and False, json.loads(line))
        GLib.idle_add(app.quit)   # (willow_install.py is gone)

    def activate(_app):
        window = Window(app, send)
        window.present()
        send({"do": "shown"})
        threading.Thread(target=listen, args=(window,), daemon=True).start()
    app.connect("activate", activate)
    code = app.run([])
    sys.stdout.flush()
    os._exit(code)   # (the thread that listens is still waiting for a line)


if __name__ == "__main__":
    main()
