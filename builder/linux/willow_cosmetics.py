"""The cosmetics in a window (GTK 4 and libadwaita), for willow_menu.py, as willow_settings.py is for the settings: a
program of its own, run with the system's Python. It opens no file of the game's and writes none, so closing it, or a crash,
is Cancel; willow_menu.py checks its answer before anything is written.

    in:  {"values": {a line's key: its number}}
    out: {"values": {...}}, or nothing: cancelled
"""
import json
import os
import random
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

# (before anything of it is used: an error in a window's start is only printed, and the program ends as if all were well)
if (Adw.get_major_version(), Adw.get_minor_version()) < (1, 5):
    sys.exit("This window needs libadwaita 1.5 or newer. This system has %d.%d."
             % (Adw.get_major_version(), Adw.get_minor_version()))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_looks as looks  # noqa: E402  (same folder; python -I leaves it off the path)

TITLE = "Cosmetics"
CSS = ".swatch { min-width: 16px; min-height: 16px; border-radius: 9px; border: 1px solid alpha(currentColor, 0.45); }\n" + \
    "".join(".swatch-%d { background: %s; }\n" % (i, colour) for i, colour in enumerate(looks.SWATCHES) if colour)


def colour_factory():
    """a colour's name with its sample before it (the game's own has none: an empty place, so the names line up)"""
    def setup(_factory, item):
        box = Gtk.Box(spacing=8)
        box.append(Gtk.Box(valign=Gtk.Align.CENTER))
        box.append(Gtk.Label(xalign=0))
        item.set_child(box)

    def bind(_factory, item):
        swatch = item.get_child().get_first_child()
        number = looks.COLOURS.index(item.get_item().get_string())
        swatch.set_css_classes(["swatch", "swatch-%d" % number] if looks.SWATCHES[number] else [])
        swatch.set_size_request(18, 18)
        swatch.get_next_sibling().set_label(looks.COLOURS[number])
    factory = Gtk.SignalListItemFactory()
    factory.connect("setup", setup)
    factory.connect("bind", bind)
    return factory


class Window(Adw.ApplicationWindow):
    def __init__(self, app, state, answer):
        super().__init__(application=app, title=TITLE, default_width=760, default_height=820)
        self.before, self.values, self.answer = dict(state["values"]), dict(state["values"]), answer
        self.rows, self.pickers = {}, {}
        self.filling, self.done = False, False
        css = Gtk.CssProvider()
        css.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        view = Adw.ToolbarView()
        bar = Adw.HeaderBar()
        bar.set_title_widget(Adw.WindowTitle(title=TITLE, subtitle="How things look: no item moves"))
        view.add_top_bar(bar)

        page = Adw.PreferencesPage()
        everything = Adw.PreferencesGroup(
            description="What you save here is for every save, and no seed changes. The next Play makes it, so that start "
                        "takes longer.")
        both = Gtk.Box(spacing=8, homogeneous=True)
        self.randomize = Gtk.Button(label="Randomize all", tooltip_text="A random colour or look for every colour and shield. "
                                                                         "The characters' looks stay as they are.")
        self.reset = Gtk.Button(label="Reset all", tooltip_text="Everything back to the game's own look.")
        self.randomize.connect("clicked", lambda button: self.show_all(looks.randomized(self.values, random.choice)))
        self.reset.connect("clicked", lambda button: self.show_all({key: 0 for key in self.values}))
        both.append(self.randomize)
        both.append(self.reset)
        everything.add(both)
        page.add(everything)
        for title, about, rows in (("Colours", "Tunics, hearts, magic, shields and swords", looks.COLOUR_ROWS),
                                   ("Shields", "One shield shown as another", looks.SHIELD_ROWS)):
            group = Adw.PreferencesGroup(title=title, description=about)
            for row in rows:
                group.add(self.choice(*row))
            page.add(group)
        group = Adw.PreferencesGroup(title="Experimental", description="The characters' looks: most of them do not work yet")
        self.swaps = Adw.SwitchRow(use_markup=False, title="Character model swaps", subtitle_lines=0,
                                   subtitle="Shows Link, Zelda, Malon and the others as other characters. Most swaps do not work "
                                            "yet and can look broken. Off puts every character back to its own look.")
        dot = Gtk.Label(label="●", tooltip_text="Experimental")
        dot.add_css_class("error")
        self.swaps.add_prefix(dot)
        self.swaps.connect("notify::active", self.swaps_changed)
        group.add(self.swaps)
        for row in looks.CHARACTER_ROWS:
            group.add(self.choice(*row))
        page.add(group)
        view.set_content(page)

        self.said = Gtk.Label(xalign=0, hexpand=True, wrap=True)
        self.said.add_css_class("dim-label")
        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda button: self.close())
        self.save = Gtk.Button(label="Save")
        self.save.add_css_class("suggested-action")
        self.save.connect("clicked", lambda button: self.finish())
        bottom = Gtk.Box(spacing=8, margin_top=10, margin_bottom=10, margin_start=14, margin_end=14)
        for widget in (self.said, cancel, self.save):
            bottom.append(widget)
        view.add_bottom_bar(bottom)
        self.set_content(view)
        self.connect("close-request", self.closing)
        self.show_all(self.values)

    def choice(self, key, label, choices, about):
        row = Adw.ActionRow(use_markup=False, title=label, subtitle=about, subtitle_lines=2)
        text = Gtk.Label(label=about, wrap=True, xalign=0, width_chars=44, max_width_chars=56, selectable=True, can_focus=False,
                         margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
        more = Gtk.MenuButton(icon_name="dialog-information-symbolic", valign=Gtk.Align.CENTER,
                              tooltip_text="All about %s" % label, popover=Gtk.Popover(child=text))
        more.add_css_class("flat")
        picker = Gtk.DropDown(model=Gtk.StringList.new([name for _, name in choices]), valign=Gtk.Align.CENTER)
        if len(choices) == len(looks.COLOURS) and choices[1][1] == looks.COLOURS[1]:
            picker.set_factory(colour_factory())
        # (the list's place is not the file's number: Young Link's choices are 0, 3 and 6)
        picker.connect("notify::selected", lambda p, _p: self.chosen(key, p.get_selected()))
        row.add_suffix(more)
        row.add_suffix(picker)
        row.set_activatable_widget(picker)
        self.rows[key], self.pickers[key] = row, picker
        return row

    # ---- what is chosen ----
    def chosen(self, key, place):
        if not self.filling and place < len(looks.ALLOWED[key]):
            self.values[key] = looks.ALLOWED[key][place]
            self.refresh()

    def swaps_changed(self, _row, _param):
        if not self.filling:
            if not self.swaps.get_active():
                self.show_all({key: 0 if key.startswith(looks.MODEL) else value for key, value in self.values.items()}, False)
            self.refresh()

    def show_all(self, values, swaps=None):
        """the rows made these values; the switch on when a character has another's look, unless swaps says"""
        self.filling = True
        self.values = dict(values)
        for key, picker in self.pickers.items():
            picker.set_selected(looks.ALLOWED[key].index(self.values[key]))
        any_swap = any(value for key, value in self.values.items() if key.startswith(looks.MODEL))
        self.swaps.set_active(any_swap if swaps is None else swaps)
        self.filling = False
        self.refresh()

    def refresh(self):
        for key, _, _, _ in looks.CHARACTER_ROWS:
            self.rows[key].set_visible(self.swaps.get_active())
        different = sum(self.values[key] != self.before[key] for key in self.values)
        self.dirty = different > 0
        self.save.set_sensitive(self.dirty)
        self.said.set_label("%d changed. Nothing is saved until you press Save." % different if different
                            else "Nothing is changed.")

    # ---- the end ----
    def finish(self):
        self.answer.append({"values": self.values})
        self.done = True
        self.close()

    def closing(self, _window):
        if self.done or not self.dirty:
            return False
        ask = Adw.AlertDialog(heading="Discard your changes?", body="Nothing has been saved.")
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
    app = Adw.Application(application_id="io.github.zoider10_cmd.WillowWoods.Cosmetics")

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
