"""Profiles — named binding sets with YAML persistence.

A Profile is the whole configuration for one flash: layer number, per-
control assignments (key / media / mouse / macro), optional LED mode.
ProfileStore handles save/load/list/delete against a profiles directory,
plus the bundled preset library.

YAML shape::

    name: media default
    layer: 1
    led: off                # optional: off | reactive | cycle
    bindings:
      "1":  {type: media, usage: 0x00CD}     # btn1 play/pause
      "13": {type: media, usage: 0x00EA}     # knob ccw volume down
      "3":  {type: key, expr: ctrl+shift+f13}
      "2":  {type: mouse, button: 1, wheel: 0}
      "4":  {type: macro, strokes: [[0, 4], [0, 40]]}   # mod, code
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

TYPES = ("none", "key", "media", "mouse", "macro")


@dataclass
class Assignment:
    """One control's binding."""
    type: str = "none"              # none|key|media|mouse|macro
    mod: int = 0                    # keyboard modifier mask
    code: int = 0                   # keyboard usage
    usage: int = 0                  # consumer usage (media)
    button: int = 0                 # mouse button mask (1 left, 2 right, 4 mid)
    wheel: int = 0                  # mouse wheel delta
    mouse_mod: int = 0              # modifier held during mouse action
    strokes: list = field(default_factory=list)   # macro [(mod, code), ...]

    # ------------------------------------------------------------- io

    def to_dict(self) -> dict:
        d = {"type": self.type}
        if self.type == "key":
            d["mod"] = self.mod
            d["code"] = self.code
        elif self.type == "media":
            d["usage"] = f"0x{self.usage:04X}"
        elif self.type == "mouse":
            d["button"] = self.button
            d["wheel"] = self.wheel
            d["mouse_mod"] = self.mouse_mod
        elif self.type == "macro":
            d["strokes"] = [[m, c] for m, c in self.strokes]
        return d

    @staticmethod
    def from_dict(d: dict) -> Assignment:
        t = d.get("type", "none")
        if t not in TYPES:
            raise ValueError(f"unknown assignment type {t!r}")
        a = Assignment(type=t)
        if t == "key":
            a.mod = int(d.get("mod", 0))
            a.code = int(d.get("code", 0))
        elif t == "media":
            u = d.get("usage", 0)
            a.usage = int(u, 16) if isinstance(u, str) else int(u)
        elif t == "mouse":
            a.button = int(d.get("button", 0))
            a.wheel = int(d.get("wheel", 0))
            a.mouse_mod = int(d.get("mouse_mod", 0))
        elif t == "macro":
            a.strokes = [(int(m), int(c)) for m, c in d.get("strokes", [])]
        return a

    # ---------------------------------------------------------- describe

    def describe(self) -> str:
        from .keycodes import (KEYBOARD_BY_USAGE, CONSUMER_BY_USAGE,
                               modifier_names, mouse_name)
        if self.type == "none":
            return "—"
        if self.type == "key":
            mods = "+".join(modifier_names(self.mod)) or ""
            base = KEYBOARD_BY_USAGE.get(self.code, f"0x{self.code:02X}")
            return f"{mods}+{base}" if mods else base
        if self.type == "media":
            name = CONSUMER_BY_USAGE.get(self.usage, f"0x{self.usage:04X}")
            return f"media:{name}"
        if self.type == "mouse":
            mods = "+".join(modifier_names(self.mouse_mod)) or ""
            return (f"mouse:{mouse_name(self.button)}"
                    + (f" wheel{self.mouse_mod:+d}" if self.wheel else "")
                    + (f" {mods}" if mods else ""))
        if self.type == "macro":
            return f"macro:{len(self.strokes)} stroke(s)"
        return "?"


@dataclass
class Profile:
    name: str
    layer: int = 1
    led: str | None = None          # off|reactive|cycle (optional)
    bindings: dict = field(default_factory=dict)   # ctl:int -> Assignment

    def get(self, ctl: int) -> Assignment:
        return self.bindings.get(ctl, Assignment())

    def set(self, ctl: int, assignment: Assignment):
        self.bindings[ctl] = assignment

    def clear(self):
        self.bindings.clear()

    def summary(self) -> dict:
        counts = {}
        for a in self.bindings.values():
            counts[a.type] = counts.get(a.type, 0) + 1
        return {"bindings": len(self.bindings), "by_type": counts,
                "layer": self.layer, "led": self.led}

    # ------------------------------------------------------------- io

    def to_dict(self) -> dict:
        d = {"name": self.name, "layer": self.layer}
        if self.led:
            d["led"] = self.led
        d["bindings"] = {str(c): a.to_dict()
                         for c, a in sorted(self.bindings.items())}
        return d

    @staticmethod
    def from_dict(d: dict) -> Profile:
        p = Profile(name=d.get("name", "untitled"),
                    layer=int(d.get("layer", 1)),
                    led=d.get("led"))
        for ctl_s, a_d in (d.get("bindings") or {}).items():
            p.bindings[int(ctl_s)] = Assignment.from_dict(a_d)
        return p

    def to_yaml(self) -> str:
        return yaml.safe_dump(self.to_dict(), sort_keys=False,
                              allow_unicode=True)

    @staticmethod
    def from_yaml(text: str) -> Profile:
        return Profile.from_dict(yaml.safe_load(text) or {})


class ProfileStore:
    """Filesystem-backed profile library."""

    def __init__(self, directory: str | Path,
                 presets: str | Path | None = None):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.presets_dir = Path(presets) if presets else None

    def _path(self, name: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "untitled"
        return self.dir / f"{safe}.yaml"

    # ------------------------------------------------------------- crud

    def save(self, profile: Profile):
        self._path(profile.name).write_text(profile.to_yaml())
        return self._path(profile.name)

    def load(self, name: str) -> Profile:
        return Profile.from_yaml(self._path(name).read_text())

    def delete(self, name: str) -> bool:
        p = self._path(name)
        if p.exists():
            p.unlink()
            return True
        return False

    def exists(self, name: str) -> bool:
        return self._path(name).exists()

    def list(self) -> list:
        return sorted(p.stem for p in self.dir.glob("*.yaml"))

    def list_presets(self) -> list:
        if not self.presets_dir or not self.presets_dir.exists():
            return []
        return sorted(p.stem for p in self.presets_dir.glob("*.yaml"))

    def load_preset(self, name: str) -> Profile:
        return Profile.from_yaml(
            (self.presets_dir / f"{name}.yaml").read_text())