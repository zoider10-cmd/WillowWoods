"""The randomizer's settings in a window (GTK 4 and libadwaita), for willow_menu.py. A program of its own, run with the
system's Python, which has PyGObject: it reads one line of JSON, and only ever answers with one. It opens no game file and
writes none, so closing it, or a crash, is Cancel; willow_menu.py checks the answer again before anything is changed.

    in:  {"values": {setting: value}, "start": [code], "save": name, "free": name, "fixed": [setting that moves no item],
          "locked": [one that would move none if this save's doors and bosses were not shuffled]}
    out: {"action": "new" | "apply", "values": {...}, "start": [...]}, or nothing: cancelled
"""
import json
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

# (before anything of it is used: an error in a window's start is only printed, and the program ends as if all were well)
if (Adw.get_major_version(), Adw.get_minor_version()) < (1, 5):
    sys.exit("This window needs libadwaita 1.5 or newer. This system has %d.%d."
             % (Adw.get_major_version(), Adw.get_minor_version()))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_ids as ids  # noqa: E402  (same folder; python -I leaves it off the path)
import willow_layout as layout  # noqa: E402

TITLE = "Randomizer settings"


def tested(key):
    """(the dot's style, its words)"""
    if key in layout.EXPERIMENTAL:
        return "error", "Experimental"
    return ("warning", "Should work, not fully tested") if key in layout.SHOULD_WORK else ("success", "Tested in play")


class Window(Adw.ApplicationWindow):
    def __init__(self, app, state, answer):
        super().__init__(application=app, title=TITLE, default_width=820, default_height=860)
        self.before, self.values = dict(state["values"]), dict(state["values"])
        self.start_before, self.start = list(state["start"]), list(state["start"])
        self.save, self.fixed, self.answer = state["save"], frozenset(state["fixed"]), answer
        self.locked = frozenset(state["locked"])
        self.pickers = {}   # (each setting's switch or list)
        self.rows, self.start_rows, self.groups, self.words = {}, {}, [], {}
        self.filling, self.done = False, False
        self.labels = {key: (label, every) for key, label, every in ids.table()}
        self.helps = ids.helps()

        view = Adw.ToolbarView()
        bar = Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=TITLE, subtitle="Now playing: %s" % self.save))
        view.add_top_bar(bar)
        self.search = Gtk.SearchEntry(placeholder_text="Find a setting", hexpand=True, margin_start=12, margin_end=12,
                                      margin_bottom=8)
        self.search.connect("search-changed", lambda entry: self.filter())
        view.add_top_bar(self.search)

        self.page = Adw.PreferencesPage()
        self.add_first_group()
        for title, about, keys in layout.sections():
            group = Adw.PreferencesGroup(title=title, description=about)
            for key in keys:
                group.add(self.setting(key))
            self.page.add(group)
            self.groups.append((group, keys))
        view.set_content(self.page)

        self.said = Gtk.Label(xalign=0, hexpand=True, wrap=True)
        self.said.add_css_class("dim-label")
        self.apply = Gtk.Button(label="Save for this run")
        self.new = Gtk.Button(label="New seed with these settings…",
                              tooltip_text="It goes to an empty save, \"%s\". You are asked before it is made." % state["free"])
        self.new.add_css_class("suggested-action")
        self.apply.connect("clicked", lambda button: self.finish("apply"))
        self.new.connect("clicked", lambda button: self.finish("new"))
        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda button: self.close())
        buttons = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        for button in (cancel, self.apply, self.new):
            buttons.append(button)
        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10, margin_bottom=10, margin_start=14,
                         margin_end=14)
        bottom.append(self.said)
        bottom.append(buttons)
        view.add_bottom_bar(bottom)
        self.set_content(view)
        self.connect("close-request", self.closing)
        self.refresh()

    # ---- the rows ----
    def add_first_group(self):
        group = Adw.PreferencesGroup(
            description="Settings marked \"Moves no item\" can change during a run. Any other needs a new seed, which "
                        "always goes to an empty save: your runs are never started over.")
        self.preset = Adw.ComboRow(title="Preset", subtitle="Sets every setting below. Change any of them after.",
                                   model=Gtk.StringList.new(["Your settings"] + [name for name, _ in layout.PRESETS]))
        self.preset.connect("notify::selected", self.preset_chosen)
        group.add(self.preset)
        self.start_row = Adw.ExpanderRow(title="Starting items", use_markup=False)
        for code, name in layout.START_ITEMS:
            row = Adw.SwitchRow(title=name, use_markup=False, active=code in self.start)
            row.connect("notify::active", self.start_changed)
            self.start_row.add_row(row)
            self.start_rows[code] = row
        group.add(self.start_row)
        self.page.add(group)
        self.first = group

    def setting(self, key):
        """a setting's row: its name, its marks and the start of what it does (all of it in the i button's bubble)"""
        label, every = self.labels[key]
        style, words = tested(key)
        marks = ["Moves no item"] if key in self.fixed else []
        if style != "success":
            marks.append(words)
        does = self.helps[key]
        if key in self.locked:   # (its own words are for a seed without shuffled doors or bosses)
            does = does.replace("Moves no item.", "").strip()
        about = does
        if key in layout.NEEDS:
            other, wanted = layout.NEEDS[key]
            name, names = self.labels[other]
            about += "\n\nOnly counts when %s is %s." % (name, "not Off" if wanted is None else
                                                         " or ".join(names[v] for v in wanted))
        if key in self.locked:
            marks.insert(0, "Needs a new seed here")
            about += "\n\n\"%s\" has its dungeon doors or bosses shuffled, and where they lead depends on this setting. " \
                     "Changing it would move the items of that run, so it needs a new seed." % self.save
        row = Adw.ActionRow(use_markup=False, title=label, subtitle_lines=3,
                            subtitle=(" · ".join(marks) + "\n" if marks else "") + does)
        dot = Gtk.Label(label="●", tooltip_text=words)
        dot.add_css_class(style)
        row.add_prefix(dot)
        text = Gtk.Label(label=about, wrap=True, xalign=0, width_chars=48, max_width_chars=60, selectable=True, can_focus=False,
                         margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
        more = Gtk.MenuButton(icon_name="dialog-information-symbolic", valign=Gtk.Align.CENTER,
                              tooltip_text="All about %s" % label, popover=Gtk.Popover(child=text))
        more.add_css_class("flat")
        row.add_suffix(more)
        if every == ["Off", "On"]:
            picker = Gtk.Switch(active=self.values[key] == 1, valign=Gtk.Align.CENTER)
            picker.connect("notify::active", lambda p, _p: self.set_value(key, int(p.get_active())))
        else:
            picker = Gtk.DropDown(model=Gtk.StringList.new(layout.choices(key, self.values[key])), selected=self.values[key],
                                  valign=Gtk.Align.CENTER)
            picker.connect("notify::selected", lambda p, _p: self.set_value(key, p.get_selected()))
        row.add_suffix(picker)
        row.set_activatable_widget(picker)
        self.rows[key], self.pickers[key] = row, picker
        self.words[key] = " ".join([label, about, *marks, *every]).casefold()
        return row

    def show_value(self, key):
        picker = self.pickers.get(key)
        if isinstance(picker, Gtk.Switch):
            picker.set_active(self.values[key] == 1)
        elif picker is not None:
            picker.set_selected(self.values[key])

    # ---- what is chosen ----
    def set_value(self, key, value):
        if self.filling or not 0 <= value < len(self.labels[key][1]):
            return
        self.values[key] = value
        self.filling = True
        self.preset.set_selected(0)
        self.filling = False
        self.refresh()

    def preset_chosen(self, row, _param):
        if self.filling:
            return
        number = row.get_selected()
        self.values = layout.preset(number - 1) if number else dict(self.before)
        self.filling = True
        for key in self.rows:
            self.show_value(key)
        self.filling = False
        self.refresh()

    def start_changed(self, _row, _param):
        self.start = [code for code, _ in layout.START_ITEMS if self.start_rows[code].get_active()]
        self.refresh()

    def filter(self):
        words = self.search.get_text().casefold().split()
        for group, keys in self.groups:
            shown = 0
            for key in keys:
                match = all(word in self.words[key] for word in words)
                self.rows[key].set_visible(match)
                shown += match
            group.set_visible(shown > 0)
        self.first.set_visible(not words)

    def refresh(self):
        for key in layout.NEEDS:
            if key in self.rows:
                self.pickers[key].set_sensitive(layout.counts(key, self.values))
        names = [name for code, name in layout.START_ITEMS if code in self.start]
        self.start_row.set_subtitle(", ".join(names) or "None")
        different = layout.changed(self.before, self.values)
        moving = [self.labels[key][0] for key in different if key not in self.fixed]
        if self.start != self.start_before:
            moving.append("Starting items")
        self.dirty = bool(different or moving)
        self.apply.set_sensitive(self.dirty and not moving)
        if moving:
            shown = ", ".join(moving[:4]) + (" and %d more" % (len(moving) - 4) if len(moving) > 4 else "")
            said = "Needs a new seed: %s." % shown
        elif different:
            said = "%d changed. None moves an item, so \"%s\" can keep its seed." % (len(different), self.save)
        else:
            said = "Nothing is changed."
        self.said.set_label(said)
        self.apply.set_tooltip_text("These changes need a new seed." if moving else "Saved for \"%s\"; its items stay where "
                                    "they are." % self.save)

    # ---- the end ----
    def finish(self, action):
        self.answer.append({"action": action, "values": self.values, "start": self.start})
        self.done = True
        self.close()

    def closing(self, _window):
        if self.done or not self.dirty:
            return False
        ask = Adw.AlertDialog(heading="Discard your changes?", body="Nothing has been saved, and no seed has been made.")
        ask.add_response("keep", "Keep editing")
        ask.add_response("discard", "Discard")
        ask.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        ask.set_default_response("keep")
        ask.set_close_response("keep")
        ask.connect("response", self.discarded)
        ask.present(self)
        return True

    def discarded(self, _dialog, response):
        if response == "discard":
            self.done = True
            self.close()


def main():
    state, answer = json.loads(sys.stdin.readline()), []
    app = Adw.Application(application_id="io.github.zoider10_cmd.WillowWoods.Settings")

    def activate(a):
        (a.get_active_window() or Window(a, state, answer)).present()
        print(json.dumps({"shown": True}), flush=True)   # (willow_menu.py: without it, this failed and wasn't cancelled)
    app.connect("activate", activate)
    code = app.run([])
    if answer:
        print(json.dumps(answer[0]), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
