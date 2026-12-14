"""Test tab — live event monitor against the expected profile.

Start the verifier, press controls on the pad, and every HID event lands
in the stream next to what the current profile says *should* fire.
This is the verification loop: flash → press → watch.
"""

from __future__ import annotations

import time

import customtkinter as ctk

from .theme import C, font
from .widgets import LogPane


class TestTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        app.subscribe(self._on_state)
        app.on_event(self._on_event)
        self._pending: list = []

        self.grid_columnconfigure(0, weight=2)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ------------------------------------------------------ toolbar
        bar = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=10)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=8,
                 pady=(8, 4))
        self.status_lbl = ctk.CTkLabel(bar, text="monitor stopped",
                                       font=font(self, "small"),
                                       text_color=C.MUTED)
        self.status_lbl.grid(row=0, column=0, padx=12, pady=8)
        self.start_btn = ctk.CTkButton(bar, text="▶ Start monitor",
                                       width=140, fg_color=C.ACCENT,
                                       command=self._toggle)
        self.start_btn.grid(row=0, column=1, padx=6, pady=8)
        ctk.CTkButton(bar, text="Clear", width=80, fg_color=C.SURFACE2,
                      command=self._clear).grid(row=0, column=2, padx=6)
        self.count_lbl = ctk.CTkLabel(bar, text="0 events",
                                      font=font(self, "small"),
                                      text_color=C.DIM)
        self.count_lbl.grid(row=0, column=3, padx=12)

        # ------------------------------------------------------ stream
        stream = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        stream.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=4)
        stream.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(stream, text="LIVE EVENTS", font=font(self, "h2"),
                     text_color=C.MUTED).grid(row=0, column=0, sticky="w",
                                              padx=14, pady=(10, 4))
        self.events_box = ctk.CTkTextbox(stream, wrap="none",
                                         fg_color=C.SURFACE,
                                         text_color=C.TEXT,
                                         font=font(self, "tiny"))
        self.events_box.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)

        # ------------------------------------------------------ expected
        exp = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        exp.grid(row=1, column=1, sticky="nsew", padx=(4, 8), pady=4)
        exp.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(exp, text="EXPECTED (current profile)",
                     font=font(self, "h2"), text_color=C.MUTED).grid(
            row=0, column=0, sticky="w", padx=14, pady=(10, 4))
        self.exp_frame = ctk.CTkScrollableFrame(exp, fg_color="transparent")
        self.exp_frame.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        self.logpane = LogPane(exp, height=120)
        self.logpane.grid(row=2, column=0, sticky="ew", padx=6, pady=6)
        app.register_log(self.logpane)

        self._render_expected()

    # ------------------------------------------------------------- ops

    def _toggle(self):
        v = self.app.verifier
        if v is None:
            self.app.log("test: no device — scan first")
            return
        if v.running:
            v.stop()
            self.start_btn.configure(text="▶ Start monitor")
            self.status_lbl.configure(text="monitor stopped",
                                      text_color=C.MUTED)
        else:
            if not v.nodes:
                self.app.log("test: device has no event nodes "
                             "(check the pad is on this machine)")
                return
            v.start()
            self.start_btn.configure(text="■ Stop monitor")
            self.status_lbl.configure(
                text=f"monitoring {', '.join(v.nodes)}", text_color=C.OK)
            self.app.log("monitor started")

    def _clear(self):
        self.events_box.delete("1.0", "end")
        if self.app.verifier:
            self.app.verifier.clear()
        self.count_lbl.configure(text="0 events")

    # ----------------------------------------------------------- events

    def _on_event(self, rec):
        # worker thread -> UI thread
        self._pending.append(rec)
        try:
            self.events_box.after_idle(self._drain)
        except Exception:
            pass

    def _drain(self):
        batch, self._pending = self._pending, []
        for rec in batch:
            ts = time.strftime("%H:%M:%S", time.localtime(rec.wall))
            self.events_box.insert(
                "end", f"{ts}  {rec.source.split('/')[-1]:>8}  "
                       f"{rec.name:<16} {rec.kind:<8} "
                       f"(code {rec.code}, val {rec.value})\n")
        # trim
        try:
            text = self.events_box.get("1.0", "end")
            lines = text.splitlines()
            if len(lines) > 400:
                self.events_box.delete("1.0", f"{len(lines) - 400}.0")
        except Exception:
            pass
        self.events_box.see("end")
        n = len(self.app.verifier.events) if self.app.verifier else 0
        self.count_lbl.configure(text=f"{n} events")

    def _render_expected(self):
        for w in self.exp_frame.winfo_children():
            w.destroy()
        p = self.app.profile
        if not p.bindings:
            ctk.CTkLabel(self.exp_frame, text="— profile empty —",
                         font=font(self, "small"), text_color=C.DIM
                         ).pack(pady=8)
            return
        for ctl, a in sorted(p.bindings.items()):
            row = ctk.CTkFrame(self.exp_frame, fg_color=C.SURFACE2,
                               corner_radius=8)
            row.pack(fill="x", padx=4, pady=2)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text=self.app.layout.control_name(ctl),
                         font=font(self, "small"), text_color=C.TEXT,
                         anchor="w").grid(row=0, column=0, sticky="w",
                                          padx=8, pady=(4, 0))
            ctk.CTkLabel(row, text=a.describe(), font=font(self, "tiny"),
                         text_color=C.MUTED, anchor="w").grid(
                row=1, column=0, sticky="w", padx=8, pady=(0, 4))

    def _on_state(self, what):
        self._render_expected()