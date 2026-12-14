"""Keycode tables: keyboard page, consumer-media page, modifiers.

Keyboard usages follow the WonKey/xfkey table (HID keyboard/keypad page
0x07, usages 0x04..0x91). Consumer media = HID consumer page 0x0c.
Raw-usage escape hatches live in :mod:`padforge.core.protocol` callers.
"""

# ---------------------------------------------------------------- keyboard

_KEY_ROWS = {
    # name: usage
    **{n: 0x04 + i for i, n in enumerate("abcdefghijklmnopqrstuvwxyz")},
    **{n: 0x1E + i for i, n in enumerate("1234567890")},
    "enter": 0x28, "esc": 0x29, "backspace": 0x2A, "tab": 0x2B, "space": 0x2C,
    "minus": 0x2D, "equal": 0x2E, "leftbracket": 0x2F, "rightbracket": 0x30,
    "backslash": 0x31, "nonushash": 0x32,
    "semicolon": 0x33, "apostrophe": 0x34, "grave": 0x35, "comma": 0x36,
    "period": 0x37, "slash": 0x38, "capslock": 0x39,
    **{f"f{i}": 0x3A + i - 1 for i in range(1, 13)},
    "printscreen": 0x46, "scrolllock": 0x47, "pause": 0x48, "insert": 0x49,
    "home": 0x4A, "pageup": 0x4B,
    "delete": 0x4C, "end": 0x4D, "pagedown": 0x4E,
    "right": 0x4F, "left": 0x50, "down": 0x51, "up": 0x52,
    "numlock": 0x53, "keypaddivide": 0x54, "keypadmultiply": 0x55,
    "keypadminus": 0x56, "keypadplus": 0x57, "keypadenter": 0x58,
    **{f"keypad{i}": 0x59 + i - 1 for i in range(1, 10)},
    "keypad0": 0x62, "keypadperiod": 0x63,
    "nonusbackslash": 0x64, "application": 0x65, "power": 0x66,
    "keypadequal": 0x67,
    **{f"f{i}": 0x68 + i - 13 for i in range(13, 25)},
    "execute": 0x74, "help": 0x75, "menu": 0x76, "select": 0x77,
    "stop": 0x78, "again": 0x79, "undo": 0x7A,
    "cut": 0x7B, "copy": 0x7C, "paste": 0x7D, "find": 0x7E,
    "mute": 0x7F, "volumeup": 0x80, "volumedown": 0x81,
    "lockingcapslock": 0x82, "lockingnumlock": 0x83,
    "lockingscrolllock": 0x84,
    "keypadcomma": 0x85, "keypadequalas400": 0x86,
    **{f"international{i}": 0x87 + i - 1 for i in range(1, 10)},
    "lang1": 0x90, "lang2": 0x91,
}

_KEY_ALIASES = {
    "escape": "esc", "pgup": "pageup", "pgdn": "pagedown",
    "arrowright": "right", "arrowleft": "left",
    "arrowdown": "down", "arrowup": "up",
    "return": "enter",
}

KEYBOARD_USAGES = {k.lower(): v for k, v in _KEY_ROWS.items()}
KEYBOARD_BY_USAGE = {v: k for k, v in KEYBOARD_USAGES.items()}

# ---------------------------------------------------------------- consumer

_CONSUMER = {
    "playpause": 0x00CD, "next": 0x00B0,
    "prev": 0x00B1, "previous": 0x00B1, "stop": 0x00B2, "eject": 0x00B3,
    "volumeup": 0x00E9, "volumedown": 0x00EA, "mute": 0x00E2,
}

CONSUMER_MEDIA = {k.lower(): v for k, v in _CONSUMER.items()}
CONSUMER_BY_USAGE = {v: k for k, v in CONSUMER_MEDIA.items()}

# ---------------------------------------------------------------- modifiers

MODIFIERS = {
    "lctrl": 0x01, "lshift": 0x02, "lalt": 0x04, "lmeta": 0x08,
    "rctrl": 0x10, "rshift": 0x20, "ralt": 0x40, "rmeta": 0x80,
}
_MOD_ALIASES = {"ctrl": "lctrl", "shift": "lshift", "alt": "lalt",
                "super": "lmeta", "win": "lmeta", "cmd": "lmeta",
                "lwin": "lmeta", "rwin": "rmeta"}

MODIFIER_BY_BIT = {v: k for k, v in MODIFIERS.items()}


def modifier_mask(names) -> int:
    """``["ctrl", "shift"]`` -> 0x03."""
    mask = 0
    for n in names:
        n = n.lower()
        bit = MODIFIERS.get(n) or MODIFIERS.get(_MOD_ALIASES.get(n, ""))
        if bit is None:
            raise ValueError(f"unknown modifier: {n}")
        mask |= bit
    return mask


def modifier_names(mask: int):
    """0x03 -> ["lctrl", "lshift"] (stable order)."""
    return [MODIFIER_BY_BIT[b] for b in sorted(MODIFIER_BY_BIT) if mask & b]


# ---------------------------------------------------------------- resolution

def resolve_key(expr: str):
    """``"ctrl+shift+f13"`` -> ``(0x03, 0x68)``. Base key last, `+`-joined."""
    parts = [p.strip().lower() for p in expr.split("+") if p.strip()]
    if not parts:
        raise ValueError("empty key expression")
    base = parts[-1]
    base = _KEY_ALIASES.get(base, base)
    if base not in KEYBOARD_USAGES:
        raise ValueError(f"unknown key: {base}")
    mods = [modifier_mask([p]) for p in parts[:-1]]
    return sum(mods), KEYBOARD_USAGES[base]


def key_name(usage: int) -> str:
    """Usage -> name, distinguishing keyboard vs consumer page."""
    if usage in KEYBOARD_BY_USAGE:
        return KEYBOARD_BY_USAGE[usage]
    if usage in CONSUMER_BY_USAGE:
        return CONSUMER_BY_USAGE[usage]
    if usage in MODIFIER_BY_USAGE_SAFE:
        return MODIFIER_BY_USAGE_SAFE[usage]
    return f"0x{usage:02X}"


MODIFIER_BY_USAGE_SAFE = {v: f"+{k}" for k, v in MODIFIERS.items()}


def media_usage(name_or_raw: str) -> int:
    """``"playpause"`` or ``"0x00CD"`` -> 0x00CD."""
    s = name_or_raw.strip().lower()
    if s in CONSUMER_MEDIA:
        return CONSUMER_MEDIA[s]
    if s.startswith("0x"):
        return int(s, 16) & 0xFFFF
    raise ValueError(f"unknown media action: {name_or_raw}")


def mouse_name(button: int) -> str:
    return {1: "left", 2: "right", 4: "middle", 8: "back",
            16: "forward", 0: "none"}.get(button, f"0x{button:02X}")