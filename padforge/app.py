"""PadForgeApp — the shell: window, header, tab host, shared state.

State bus for the tabs: scanner, profile store, current device, current
profile, layout, verifier, and a log broadcast. Tabs subscribe to state
changes; the app knows nothing about their internals.
"""

from __future__ import annotations

import time
from pathlib import Path

import customtkinter as ctk

from . import __version__
from .core.discovery import DeviceScanner
from .core.layout import Layout
from .core.profile import Profile, ProfileStore
from .core.verifier import EventVerifier
from .ui.theme import C, font
from .ui.tab_detect import DetectTab
from .ui.tab_configure import ConfigureTab
from .ui.tab_profiles import ProfilesTab
from .ui.tab_led import LedTab
from .ui.tab_test import TestTab

DATA = Path(__file__).parent / "data"


class PadForgeApp:
    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.win = ctk.CTk()
        self.win.title(f"PadForge {__version__} — CH57x/CH55x Macropad Suite")
        self.win.geometry("1180x780")
        self.win.configure(fg_color=C.BG)

        # ------------------------------------------------------- state
        self.scanner = DeviceScanner(on_log=self.log)
        self.store = ProfileStore(DATA / "profiles", presets=DATA / "presets")
        self.device = None
        self.transport = None
        self.layout = Layout.from_preset(
            "3 keys + 1 knob (MINI KeyBoard / 1189:8890)")
        self.profile = self._seed_profile()
        self.verifier = None
        self._log_panes: list = []
        self._subscribers: list = []
        self._event_subs: list = []

        # ------------------------------------------------------- header
        hdr = ctk.CTkFrame(self.win, fg_color=C.SURFACE, corner_radius=0)
        hdr.pack(fill="x", side="top")
        hdr.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(hdr, text="⌨ PadForge", font=font(self.win, "h1"),
                     text_color=C.TEXT).grid(row=0, column=0, sticky="w",
                                             padx=16, pady=10)
        self.dev_label = ctk.CTkLabel(
            hdr, text="no device", font=font(self.win, "small"),
            text_color=C.MUTED)
        self.dev_label.grid(row=0, column=1, sticky="w", padx=12)
        ctk.CTkButton(hdr, text="⟳ Scan", width=90, fg_color=C.ACCENT,
                      command=self.rescan).grid(row=0, column=2,
                                                padx=(0, 6))
        ctk.CTkButton(hdr, text="⚡ Rescan deep", width=120,
                      fg_color=C.SURFACE2,
                      command=self.rescan).grid(row=0, column=3,
                                                padx=(0, 12))

        # --------------------------------------------------------- tabs
        self.tabview = ctk.CTkTabview(self.win, fg_color=C.BG,
                                      segmented_button_fg_color=C.SURFACE,
                                      segmented_button_selected_color=
                                      C.ACCENT_DARK,
                                      segmented_button_unselected_color=
                                      C.SURFACE2,
                                      text_color=C.TEXT)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=10)
        for name in ("Detect", "Configure", "Profiles", "LED", "Test"):
            self.tabview.add(name)

        self.tabs = {
            "detect": DetectTab(self.tabview.tab("Detect"), self),
            "configure": ConfigureTab(self.tabview.tab("Configure"), self),
            "profiles": ProfilesTab(self.tabview.tab("Profiles"), self),
            "led": LedTab(self.tabview.tab("LED"), self),
            "test": TestTab(self.tabview.tab("Test"), self),
        }

        self.log(f"PadForge {__version__} ready — scanning…")
        self.win.after(400, self.rescan)

    # ------------------------------------------------------------ seeds

    def _seed_profile(self) -> Profile:
        """Start from the bundled media_default preset if present."""
        try:
            if self.store.list_presets():
                return self.store.load_preset(self.store.list_presets()[0])
        except Exception:
            pass
        from .core.profile import Assignment
        p = Profile(name="media default", layer=1, led="off")
        for ctl, usage in ((1, 0x00CD), (2, 0x00B1), (3, 0x00B0),
                           (13, 0x00EA), (14, 0x00E2), (15, 0x00E9)):
            p.set(ctl, Assignment(type="media", usage=usage))
        return p

    # ------------------------------------------------------------ state

    def subscribe(self, fn):
        self._subscribers.append(fn)

    def notify(self, what: str = "state"):
        for fn in self._subscribers:
            fn(what)

    def on_event(self, fn):
        self._event_subs.append(fn)

    def set_device(self, model):
        if model is self.device:
            return
        self.device = model
        if self.verifier:
            self.verifier.stop()
        self.verifier = EventVerifier(
            model.event_nodes if model else [],
            on_event=self._dispatch_event, on_log=self.log)
        self.dev_label.configure(
            text=(f"{model.label}  ·  path {model.path or '?'}  ·  "
                  f"health {model.health}") if model else "no device")
        self.notify("device")

    def set_profile(self, profile: Profile):
        self.profile = profile
        self.notify("profile")

    def set_layout(self, layout: Layout):
        self.layout = layout
        self.notify("layout")

    def _dispatch_event(self, rec):
        for fn in self._event_subs:
            fn(rec)

    # ------------------------------------------------------------- scan

    def rescan(self):
        self.log("scanning for macropads…")
        found = self.scanner.scan()
        if found:
            self.set_device(found[0])
            self.log(f"{len(found)} device(s): "
                     + ", ".join(d.label for d in found))
        else:
            self.set_device(None)
            self.log("no family devices found")

    # -------------------------------------------------------------- log

    def register_log(self, pane):
        self._log_panes.append(pane)

    def log(self, msg: str):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        for pane in self._log_panes:
            try:
                pane.log(line)
            except Exception:
                pass

    # -------------------------------------------------------------- run

    def run(self):
        self.win.mainloop()