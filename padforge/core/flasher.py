"""Flasher — orchestrate a profile onto the pad.

Single responsibility: turn a Profile into an ordered sequence of protocol
rows and push them through a UsbTransport, with per-step progress and the
opener-A / opener-B fallback. No UI knowledge, no keymap knowledge beyond
what the profile already carries.

Opener strategy (verified 2026-12 on a real 1189:8890):
1. ``03 a1 <layer>``  — sequence A (layer select).
2. on NAK/timeout -> ``03 fe <layer> 01 01`` — sequence B (k8890 start).
3. both NAK -> abort with the transport's diagnosis (usually a hub-path
   problem: direct root port or the MiniKeys bootloader escape hatch).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import protocol
from .layout import Layout
from .profile import Profile
from .transport import TransportError, TransportTimeout, UsbTransport

LED_MODES = {"off": 0, "reactive": 1, "cycle": 2}


@dataclass
class FlashStep:
    label: str
    row_hex: str
    ok: bool = False
    error: str = ""


@dataclass
class FlashResult:
    steps: list = field(default_factory=list)
    opener: str = ""
    ok: bool = False
    error: str = ""

    def log_lines(self) -> list:
        out = []
        for s in self.steps:
            mark = "OK " if s.ok else "ERR"
            out.append(f"[{mark}] {s.label:28s} {s.row_hex}"
                       + (f"  <- {s.error}" if s.error else ""))
        return out


class Flasher:
    def __init__(self, transport: UsbTransport, on_step=None):
        self.t = transport
        self.on_step = on_step or (lambda step: None)

    # ------------------------------------------------------------- flash

    def flash_profile(self, profile: Profile, layout: Layout
                      ) -> FlashResult:
        result = FlashResult()
        layer = profile.layer

        # --- opener (A, then B fallback)
        opener = None
        for name, row in (("A: a1 layer-select", protocol.opener_a1(layer)),
                          ("B: fe k8890 start", protocol.opener_fe(layer))):
            step = FlashStep(f"opener {name}", protocol.frame(row).hex(' '))
            try:
                self.t.write(row)
                step.ok = True
                opener = name
                result.opener = name
                break
            except (TransportTimeout, TransportError) as e:
                step.error = str(e)
            self._record(result, step)
        if opener is None:
            result.error = ("both openers NAK'd — device path problem "
                            "(try a direct root port; the hub cascade eats "
                            "interrupt-OUT)")
            return result

        # --- binding rows
        for ctl in sorted(profile.bindings):
            a = profile.bindings[ctl]
            label = layout.control_name(ctl)
            row = self._row_for(ctl, layer, a)
            if row is None:
                self._record(result, FlashStep(
                    f"{label} (unbound)", "—", ok=True))
                continue
            step = FlashStep(label, protocol.frame(row).hex(' '))
            try:
                self.t.write(row)
                step.ok = True
            except (TransportTimeout, TransportError) as e:
                step.error = str(e)
            self._record(result, step)

        # --- save
        step = FlashStep("save -> flash", protocol.frame(protocol.save_row()).hex(' '))
        try:
            self.t.write(protocol.save_row())
            step.ok = True
            result.ok = step.ok and all(s.ok for s in result.steps)
        except (TransportTimeout, TransportError) as e:
            step.error = str(e)
        self._record(result, step)
        return result

    def _row_for(self, ctl: int, layer: int, a):
        if a.type == "key":
            return protocol.key_row(ctl, layer, a.mod, a.code)
        if a.type == "media":
            return protocol.media_row(ctl, layer, a.usage)
        if a.type == "mouse":
            return protocol.mouse_row(ctl, layer, a.button, a.wheel,
                                      a.mouse_mod)
        if a.type == "macro":
            if not a.strokes:
                return None
            return protocol.macro_row(ctl, layer, a.strokes)
        return None    # type none

    def _record(self, result: FlashResult, step: FlashStep):
        result.steps.append(step)
        self.on_step(step)

    # --------------------------------------------------------------- led

    def flash_led(self, mode_name: str, dialect: str = "vmacropad"
                  ) -> FlashResult:
        """LED mode row. VMacropad framing ``03 b0 08 <mode>`` first;
        k8890 framing ``03 b0 18 <mode>`` as the alternate dialect."""
        if mode_name not in LED_MODES:
            raise ValueError(f"unknown led mode {mode_name!r}")
        mode = LED_MODES[mode_name]
        row = (protocol.led_row(mode) if dialect == "vmacropad"
               else protocol.led_row_k8890(mode))
        result = FlashResult(opener=f"led {dialect}")
        step = FlashStep(f"led {mode_name} ({dialect})",
                         protocol.frame(row).hex(' '))
        try:
            self.t.write(row)
            step.ok = True
            result.ok = True
        except (TransportTimeout, TransportError) as e:
            step.error = str(e)
        self._record(result, step)
        return result

    # ----------------------------------------------------------- variant

    def declare_variant(self, layout: Layout) -> FlashResult:
        """``03 fc fc <keys> <knobs>`` geometry declaration."""
        row = layout.variant_bytes()
        result = FlashResult(opener="variant")
        step = FlashStep(f"variant {layout.keys}k/{layout.knobs}x",
                         protocol.frame(row).hex(' '))
        try:
            self.t.write(row)
            step.ok = True
            result.ok = True
        except (TransportTimeout, TransportError) as e:
            step.error = str(e)
        self._record(result, step)
        return result