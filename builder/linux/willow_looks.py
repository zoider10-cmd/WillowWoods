"""What the Cosmetics page has on Linux, and hookshot_cosmetics.ini's lines: the Windows launcher's page
(launcher/Launcher.cs CosmeticRows, ShieldRows, CharacterRows). tests/test_willow_cosmetics.py checks this against it and
against tools/rando/rando_cosmetics.py, which makes the mod of them at Play. They change how things look: no item, seed or
save. Plain data and functions: willow_cosmetics.py shows them, willow_menu.py checks what it answers and writes it."""

COLOURS = ("The game's", "Green", "Red", "Blue", "Purple", "Pink", "Orange", "Yellow", "Teal", "White", "Black")
# (a sample of each, for the page alone; the game's own has none: TunicSwatches)
SWATCHES = (None, "#40a83c", "#ce2c2c", "#305cde", "#8440cc", "#ee80b0", "#f08422", "#eed034", "#20b2a0", "#f2f2ee", "#1c1c1e")
SHIELD_LOOKS = ("Its own", "Deku Shield", "Hylian Shield", "Mirror Shield", "Dark Link's shield")
LOOKS = ("Its own", "Young Link", "Adult Link", "Young Zelda", "Adult Zelda", "Ganondorf", "Young Malon", "Adult Malon",
         "Talon", "Ingo")
SHIELD_HELP = " Only its look changes: it guards, burns and reflects as the shield it is, and is held as that shield is at " \
              "Link's age. No model is resized."
LOOK_HELP = " The character keeps its own moves on the other body, and is the same character in every other way. Parts " \
            "moved by cloth (Ganondorf's cape, Talon's scarf, Malon's skirt) can hang stretched."
MODEL = "cosmetic_model_"


def _all(names):
    return tuple(enumerate(names))


def _some(*numbers):
    """Link takes only the looks of his own age: a look's number is its place in LOOKS, not in this list"""
    return tuple((n, LOOKS[n]) for n in numbers)


# (a line's key, its label, its choices [(the number in the file, its name)], the first the game's own, what it does)
COLOUR_ROWS = (
    ("cosmetic_tunic_kokiri", "Kokiri Tunic", _all(COLOURS),
     "The colour of the green tunic's cloth, vest and hat, as an adult and as a child. Mido's clothes are the same cloth and "
     "change with it."),
    ("cosmetic_tunic_goron", "Goron Tunic", _all(COLOURS),
     "The colour of the red tunic's cloth and hat. Its gold trim and leather keep their own."),
    ("cosmetic_tunic_zora", "Zora Tunic", _all(COLOURS),
     "The colour of the blue tunic's cloth and hat. Its trim and leather keep their own."),
    ("cosmetic_hearts", "Hearts", _all(COLOURS), "The colour of the hearts in the corner of the screen."),
    ("cosmetic_magic", "Magic meter", _all(COLOURS), "The colour of the magic meter under the hearts."),
    ("cosmetic_colour_shield_deku", "Deku Shield emblem", _all(COLOURS),
     "The colour of the red spiral painted on the Deku Shield. Its wood keeps its own."),
    ("cosmetic_colour_shield_hylian", "Hylian Shield face", _all(COLOURS),
     "The colour of the Hylian Shield's blue face. Its red bird, gold Triforce and metal keep their own."),
    ("cosmetic_colour_shield_mirror", "Mirror Shield rim", _all(COLOURS),
     "The colour of the Mirror Shield's red rim. Its mirror keeps its own; the leather of its back takes a little of the "
     "colour."),
    ("cosmetic_colour_sword_kokiri", "Kokiri Sword hilt", _all(COLOURS),
     "The colour of the Kokiri Sword's wooden hilt and guard. Its blade takes a faint tint of it; the red gems keep their "
     "own."),
    ("cosmetic_colour_sword_master", "Master Sword hilt", _all(COLOURS),
     "The colour of the Master Sword's purple hilt, in Link's hand and in its pedestal. Its blade and gold keep their own."),
    ("cosmetic_colour_sword_biggoron", "Biggoron's Sword grip", _all(COLOURS),
     "The colour of the blue grip of Biggoron's Sword. Its gold and its blade keep their own."),
    ("cosmetic_navi", "Navi", _all(COLOURS),
     "The colour of Navi's glow and trail. Her middle and wings stay white, and she still turns yellow or green on a "
     "target."),
)
SHIELD_ROWS = (
    ("cosmetic_shield_deku", "Deku Shield looks like", _all(SHIELD_LOOKS),
     "The model shown for the Deku Shield, on Link's back and held up." + SHIELD_HELP),
    ("cosmetic_shield_hylian", "Hylian Shield looks like", _all(SHIELD_LOOKS),
     "The model shown for the Hylian Shield." + SHIELD_HELP),
    ("cosmetic_shield_mirror", "Mirror Shield looks like", _all(SHIELD_LOOKS),
     "The model shown for the Mirror Shield." + SHIELD_HELP),
)
CHARACTER_ROWS = (
    (MODEL + "young_link", "Young Link looks like", _some(0, 3, 6),
     "Young Link shown as another young character." + LOOK_HELP + " His sword and shield are not shown."),
    (MODEL + "adult_link", "Adult Link looks like", _some(0, 4, 5, 7, 8, 9),
     "Adult Link shown as another grown-up character." + LOOK_HELP + " His sword and shield are not shown."),
    (MODEL + "young_zelda", "Young Zelda looks like", _all(LOOKS), "Young Zelda shown as another character." + LOOK_HELP),
    (MODEL + "adult_zelda", "Adult Zelda looks like", _all(LOOKS),
     "Zelda as an adult shown as another character." + LOOK_HELP),
    (MODEL + "ganondorf", "Ganondorf looks like", _all(LOOKS),
     "Ganondorf shown as another character, in his scenes and his fight." + LOOK_HELP + " Not tried in his fight yet."),
    (MODEL + "young_malon", "Young Malon looks like", _all(LOOKS), "Young Malon shown as another character." + LOOK_HELP),
    (MODEL + "adult_malon", "Adult Malon looks like", _all(LOOKS),
     "Malon as an adult shown as another character." + LOOK_HELP),
    (MODEL + "talon", "Talon looks like", _all(LOOKS), "Talon shown as another character." + LOOK_HELP),
    (MODEL + "ingo", "Ingo looks like", _all(LOOKS), "Ingo, young and grown, shown as another character." + LOOK_HELP),
)
ROWS = COLOUR_ROWS + SHIELD_ROWS + CHARACTER_ROWS
ALLOWED = {key: tuple(number for number, _ in choices) for key, _, choices, _ in ROWS}


def read(lines):
    """{every line's key: its number} of hookshot_cosmetics.ini's lines, as rando_cosmetics.py reads them: the last of a key
    counts, one that is no number is passed over, and a number the key can't have is 0, the game's own"""
    got = {key: 0 for key in ALLOWED}
    for line in lines:
        key, eq, value = line.partition("=")
        key = key.strip()
        if eq and key in got:
            try:
                number = int(value.strip())
            except ValueError:
                continue
            got[key] = number if number in ALLOWED[key] else 0
    return got


def changed_lines(lines, values):
    """the file's lines with these values: only the keys that change are written, every other line is as it was"""
    before = read(lines)
    new = {key: values[key] for key in ALLOWED if values[key] != before[key]}
    out, done = [], set()
    for line in lines:
        key = line.partition("=")[0].strip()
        if "=" in line and key in new:
            line = "%s=%d" % (key, new[key])
            done.add(key)
        out.append(line)
    return out + ["%s=%d" % (key, new[key]) for key in new if key not in done]


def randomized(values, choice):
    """Launcher.cs OnRandomCosmetics: every colour and shield one of its others, never the game's own; the characters'
    looks as they are. choice: random.choice"""
    return {key: value if key.startswith(MODEL) else choice(ALLOWED[key][1:]) for key, value in values.items()}


def checked(answer):
    """{every key: its number} of the window's answer; ValueError when it is not one"""
    values = answer.get("values") if isinstance(answer, dict) and set(answer) == {"values"} else None
    if not isinstance(values, dict) or set(values) != set(ALLOWED) or \
            any(type(v) is not int or v not in ALLOWED[key] for key, v in values.items()):
        raise ValueError("the cosmetics window's answer could not be read, so nothing was changed")
    return values
