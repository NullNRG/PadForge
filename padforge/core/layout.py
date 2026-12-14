"""Layouts — physical control geometry of the pad family.

A Layout describes how many keys and knobs a unit has and which control
IDs (wire addresses) each physical control maps to. The 3-key + knob
"MINI KeyBoard" uses control IDs 1..3 for keys and 13/14/15 for the knob
(ccw / press / cw — verified against a real 1189:8890 flash).

The ``variant_row`` bytes (``03 fc fc <keys> <knobs>``) declare the
geometry to units that need it; a wrong declaration makes keys misbehave
and looks exactly like broken hardware.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .protocol import variant_row

# Knob action slots, in order.
KNOB_ACTIONS = ("ccw", "press", "cw")

# Control ID base for knob N (0-based): keys use 1..N, knob actions start
# at 13 (0x0D) for the first knob: 0x0D ccw, 0x0E press, 0x0F cw.
KNOB_CTL_BASE = 0x0D


@dataclass
class Layout:
    name: str
    keys: int
    knobs: int = 1
    layers: int = 15
    actions: tuple = KNOB_ACTIONS
    _declared: bool = field(default=False, repr=False)

    # ------------------------------------------------------------- ids

    @property
    def key_ctls(self) -> list:
        """Control IDs for the keys: [1 .. keys]."""
        return list(range(1, self.keys + 1))

    @property
    def all_ctls(self) -> list:
        return self.key_ctls + self.knob_ctls()

    def knob_ctls(self) -> list:
        """Control IDs for all knob action slots, in slot order:
        knob k, action i -> base + 3*k + i."""
        return [KNOB_CTL_BASE + 3 * k + i
                for k in range(self.knobs)
                for i in range(len(self.actions))]

    def knob_ctl(self, knob: int, action: str) -> int:
        """Control ID for one knob action (knob 0-based)."""
        if action not in self.actions:
            raise ValueError(f"unknown knob action {action!r}")
        return KNOB_CTL_BASE + 3 * knob + self.actions.index(action)

    def control_name(self, ctl: int) -> str:
        """Human label for a control ID."""
        if ctl <= self.keys:
            return f"btn{ctl}"
        for k in range(self.knobs):
            for i, a in enumerate(self.actions):
                if ctl == KNOB_CTL_BASE + 3 * k + i:
                    suffix = "knob" if self.knobs == 1 else f"knob{k}"
                    return f"{suffix}-{a}" if a != "press" else f"{suffix} press"
        return f"ctl 0x{ctl:02X}"

    # ------------------------------------------------------------ variant

    def variant_bytes(self) -> bytes:
        return variant_row(self.keys, self.knobs)

    # ------------------------------------------------------------ presets

    @staticmethod
    def preset_names() -> list:
        return list(LAYOUT_PRESETS)

    @staticmethod
    def from_preset(name: str) -> Layout:
        if name not in LAYOUT_PRESETS:
            raise KeyError(f"unknown layout preset {name!r}")
        return LAYOUT_PRESETS[name]


LAYOUT_PRESETS = {
    "3 keys + 1 knob (MINI KeyBoard / 1189:8890)":
        Layout("3x1+knob", 3, 1),
    "3 keys":
        Layout("3x1", 3, 0),
    "6 keys + 1 knob":
        Layout("6x1+knob", 6, 1),
    "12 keys + 1 knob":
        Layout("12x1+knob", 12, 1),
    "3 keys + 2 knobs":
        Layout("3x2+knobs", 3, 2),
    "6 keys + 2 knobs":
        Layout("6x2+knobs", 6, 2),
}