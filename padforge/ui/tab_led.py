"""LED tab — mode rows + advanced variant declaration.

LED modes: off / reactive / cycle (WonKey vocabulary). Two wire dialects
are offered because the 8890 family has two documented framings:
VMacropad ``03 b0 08 <mode>`` (default) and k8890 ``03 b0 18 <mode>``.
"""

from __future__ import annotations

import customtkinter as ctk

from ..core.flasher import LED_MODES, Flasher
from ..core.transport import UsbTransport
from .theme import C, font
from .widgets import LogPane


class LedTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        app.subscribe(self._on_state)

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --------------------------------------------------------- led
        led = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        led.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
        ctk.CTkLabel(led, text="LED MODE", font=font(self, "h2"),
                     text_color=C.MUTED).pack(anchor="w", padx=14,
                                              pady=(12, 4))
        self.mode_var = ctk.StringVar(value="off")
        seg = ctk.CTkSegmentedButton(led, values=list(LED_MODES),
                                     variable=self.mode_var,
                                     selected_color=C.ACCENT_DARK,
                                     unselected_color=C.SURFACE2)
        seg.pack(fill="x", padx=14, pady=8)
        ctk.CTkLabel(led, text="dialect", font=font(self, "tiny"),
                     text_color=C.MUTED).pack(anchor="w", padx=14)
        self.dialect_var = ctk.StringVar(value="vmacropad")
        ctk.CTkOptionMenu(led, variable=self.dialect_var,
                          values=["vmacropad", "k8890"], width=160,
                          fg_color=C.SURFACE2, font=font(self, "small")
                          ).pack(anchor="w", padx=14, pady=(2, 8))
        ctk.CTkButton(led, text="💡 WRITE LED MODE", height=42,
                      fg_color=C.ACCENT, command=self._write_led
                      ).pack(fill="x", padx=14, pady=(4, 12))
        ctk.CTkLabel(led, text="note: mode indices follow WonKey "
                               "(off=0, reactive=1, cycle=2); the pad's "
                               "own LED reaction may differ — write and "
                               "watch.", font=font(self, "tiny"),
                     text_color=C.DIM, wraplength=380, justify="left"
                     ).pack(anchor="w", padx=14, pady=(0, 12))

        # ------------------------------------------------------ advanced
        adv = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        adv.grid(row=0, column=1, sticky="nsew", padx=(4, 8), pady=8)
        adv.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(adv, text="ADVANCED", font=font(self, "h2"),
                     text_color=C.MUTED).grid(row=0, column=0, sticky="w",
                                              padx=14, pady=(12, 4))
        self.adv_frame = ctk.CTkFrame(adv, fg_color="transparent")
        self.adv_frame.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        ctk.CTkButton(self.adv_frame, text="Declare variant geometry "
                      "(03 fc fc <keys> <knobs>)", fg_color=C.SURFACE2,
                      command=self._declare).pack(anchor="w", pady=4)
        ctk.CTkLabel(self.adv_frame, text="⚠ a wrong declaration makes keys "
                      "misbehave and looks exactly like broken hardware. "
                      "(3 keys, 1 knob) is the verified combo for this pad.",
                     font=font(self, "tiny"), text_color=C.WARN,
                     wraplength=380, justify="left").pack(anchor="w", pady=4)
        self.adv_frame.bind("<Configure>", lambda e: self._render_adv())

        self.logpane = LogPane(adv, height=160)
        self.logpane.grid(row=2, column=0, sticky="nsew", padx=8, pady=8)
        app.register_log(self.logpane)

    def _render_adv(self):
        L = self.app.layout
        for w in self.adv_frame.winfo_children():
            w.destroy()
        ctk.CTkButton(self.adv_frame,
                      text=f"Declare variant: {L.keys} keys, {L.knobs} knobs"
                      f"  ({L.variant_bytes()[3:].hex(' ')})",
                      fg_color=C.SURFACE2, command=self._declare
                      ).pack(anchor="w", pady=4)
        ctk.CTkLabel(self.adv_frame, text="⚠ wrong declaration = looks like "
                      "broken hardware. (3, 1) verified for this pad.",
                     font=font(self, "tiny"), text_color=C.WARN,
                     wraplength=380, justify="left").pack(anchor="w", pady=4)

    # -------------------------------------------------------------- ops

    def _write_led(self):
        dev = self.app.device
        if dev is None:
            self.app.log("led: no device")
            return
        mode = self.mode_var.get()
        dialect = self.dialect_var.get()

        def work():
            try:
                t = UsbTransport(dev.vid, dev.pid, interface=1)
                with t:
                    res = Flasher(t).flash_led(mode, dialect)
                self.app.log(f"led {mode} ({dialect}): "
                             + ("OK" if res.ok else res.steps[0].error))
            except Exception as e:
                self.app.log(f"led write failed: {e}")

        import threading
        threading.Thread(target=work, daemon=True).start()

    def _declare(self):
        dev = self.app.device
        if dev is None:
            return
        L = self.app.layout

        def work():
            try:
                t = UsbTransport(dev.vid, dev.pid, interface=1)
                with t:
                    Flasher(t).declare_variant(L)
                self.app.log(f"variant declared: {L.keys}k/{L.knobs}x")
            except Exception as e:
                self.app.log(f"variant decl failed: {e}")

        import threading
        threading.Thread(target=work, daemon=True).start()

    def _on_state(self, what):
        pass