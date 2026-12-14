"""Detect tab — scan, describe, health-probe, and pick the device.

Autonomous: scans on mount, probes health, reports hub depth (the
cascade-eats-interrupt-OUT lesson) and write access, and offers the
udev/root remedy when the device node isn't writable.
"""

from __future__ import annotations

import customtkinter as ctk

from ..core.discovery import DeviceScanner
from .theme import C, font
from .widgets import LogPane, StatusCard


class DetectTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        app.subscribe(self._on_state)

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(1, weight=1)

        # ------------------------------------------------------- cards
        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=0, column=0, columnspan=2, sticky="ew",
                   padx=8, pady=(8, 4))
        for i in range(4):
            cards.grid_columnconfigure(i, weight=1)
        self.card_dev = StatusCard(cards, "Device", "none", "scan to detect")
        self.card_health = StatusCard(cards, "Health", "?", "GET_REPORT probe",
                                      accent=C.OK)
        self.card_path = StatusCard(cards, "Path", "?", "hub depth —",
                                    accent=C.KNOB)
        self.card_access = StatusCard(cards, "Access", "?", "write / read",
                                      accent=C.WARN)
        for i, card in enumerate((self.card_dev, self.card_health,
                                  self.card_path, self.card_access)):
            card.grid(row=0, column=i, sticky="ew", padx=4)

        # ------------------------------------------------------ list
        left = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=10)
        left.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=4)
        left.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(left, text="DETECTED DEVICES", font=font(self, "h2"),
                     text_color=C.MUTED).grid(row=0, column=0, sticky="w",
                                              padx=12, pady=(10, 4))
        self.list_frame = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.list_frame.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        self._device_btns: dict = {}
        ctk.CTkButton(left, text="⟳ Scan now", fg_color=C.ACCENT,
                      command=self._scan).grid(row=2, column=0, sticky="ew",
                                               padx=8, pady=8)

        # ------------------------------------------------------ detail
        right = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=10)
        right.grid(row=1, column=1, sticky="nsew", padx=(4, 8), pady=4)
        right.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(right, text="DEVICE DETAIL", font=font(self, "h2"),
                     text_color=C.MUTED).grid(row=0, column=0, sticky="w",
                                              padx=12, pady=(10, 4))
        self.detail = ctk.CTkTextbox(right, wrap="word", fg_color=C.SURFACE,
                                     text_color=C.TEXT, font=font(self, "tiny"))
        self.detail.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        self.detail.insert("1.0", "No device selected.")
        self.detail.configure(state="disabled")

        # --------------------------------------------------------- log
        self.logpane = LogPane(self, height=140)
        self.logpane.grid(row=2, column=0, columnspan=2, sticky="ew",
                          padx=8, pady=(4, 8))
        app.register_log(self.logpane)

        self._scan()

    # ----------------------------------------------------------- scan

    def _scan(self):
        found = self.app.scanner.scan()
        self._render_list(found)
        if found:
            self._select(found[0], found)

    def _render_list(self, found):
        for w in self._device_btns.values():
            w.destroy()
        self._device_btns.clear()
        if not found:
            ctk.CTkLabel(self.list_frame, text="— nothing found —",
                         font=font(self, "small"),
                         text_color=C.DIM).pack(pady=8)
            return
        for d in found:
            btn = ctk.CTkButton(
                self.list_frame, anchor="w", height=52,
                fg_color=C.SURFACE2, hover_color=C.ACCENT_DARK,
                text_color=C.TEXT, font=font(self, "small"),
                text=f"{d.key}\n{d.label}  ·  {d.health}",
                command=lambda dd=d: self._select(dd, found))
            btn.pack(fill="x", padx=4, pady=3)
            self._device_btns[f"{d.key}{d.address}"] = btn

    def _select(self, dev, found):
        self._render(dev)
        self.app.set_device(dev)

    def _render(self, dev):
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", dev.describe())
        self.detail.configure(state="disabled")
        self.card_dev.set(dev.key, f"bus {dev.bus:03d} addr {dev.address:03d}"
                           + (f" · {dev.product}" if dev.product else ""))
        health_accent = {"writeonly": C.OK, "report": C.OK,
                         "unprobed": C.WARN, "noperm": C.WARN,
                         "dead": C.ERR}.get(dev.health, C.WARN)
        self.card_health.set(dev.health, dev.health_detail, health_accent)
        self.card_path.set(dev.path or "?",
                           f"hub depth {dev.hub_depth}"
                           + (" — DIRECT root port" if dev.hub_depth == 0
                              else " — through hubs"))
        access = []
        access.append("write ✓" if dev.write_access() else "write ✗ (root/udev)")
        access.append("read ✓" if dev.read_access() else "read ✗")
        self.card_access.set(" / ".join(access),
                             ", ".join(dev.event_nodes) or "no event nodes",
                             C.OK if dev.write_access() else C.WARN)

    def _on_state(self, what):
        if what == "device" and self.app.device:
            self._render(self.app.device)