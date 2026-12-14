"""Configure tab — the pad editor + flash engine.

Visual pad (PadVisual) with click-to-assign bindings, layout and layer
selectors, a live binding table, and the flash button that pushes the
current profile through the transport with per-step progress.
"""

from __future__ import annotations

import customtkinter as ctk

from ..core.flasher import Flasher
from ..core.layout import Layout
from ..core.profile import Assignment
from ..core.transport import UsbTransport
from .theme import C, TYPE_COLOR, font
from .widgets import AssignmentDialog, LogPane, PadVisual


class ConfigureTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        app.subscribe(self._on_state)

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ------------------------------------------------------ toolbar
        bar = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=10)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=8, pady=(8, 4))
        ctk.CTkLabel(bar, text="LAYOUT", font=font(self, "tiny"),
                     text_color=C.MUTED).grid(row=0, column=0, padx=(12, 6),
                                              pady=8)
        self.layout_var = ctk.StringVar(
            value="3 keys + 1 knob (MINI KeyBoard / 1189:8890)")
        self.layout_menu = ctk.CTkOptionMenu(
            bar, variable=self.layout_var, values=Layout.preset_names(),
            width=330, fg_color=C.SURFACE2, font=font(self, "small"),
            command=self._layout_changed)
        self.layout_menu.grid(row=0, column=1, padx=6, pady=8)
        ctk.CTkLabel(bar, text="LAYER", font=font(self, "tiny"),
                     text_color=C.MUTED).grid(row=0, column=2, padx=(18, 6))
        self.layer_var = ctk.IntVar(value=1)
        ctk.CTkOptionMenu(bar, variable=self.layer_var,
                          values=[str(i) for i in range(1, 16)], width=70,
                          fg_color=C.SURFACE2, font=font(self, "small"),
                          command=lambda _: self._layer_changed()).grid(
            row=0, column=3, padx=6, pady=8)
        self.profile_label = ctk.CTkLabel(bar, text="profile: —",
                                          font=font(self, "small"),
                                          text_color=C.ACCENT)
        self.profile_label.grid(row=0, column=4, padx=18, pady=8)

        # ---------------------------------------------------- pad side
        padcol = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        padcol.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=4)
        padcol.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(padcol, text="PAD — click a control to assign",
                     font=font(self, "h2"), text_color=C.MUTED).grid(
            row=0, column=0, sticky="w", padx=14, pady=(10, 4))
        self.pad = PadVisual(padcol, self.app.layout,
                             describe=self._describe, on_pick=self._pick)
        self.pad.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)

        # ------------------------------------------------- bindings side
        bcol = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        bcol.grid(row=1, column=1, sticky="nsew", padx=(4, 8), pady=4)
        bcol.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(bcol, text="BINDINGS", font=font(self, "h2"),
                     text_color=C.MUTED).grid(row=0, column=0, sticky="w",
                                              padx=14, pady=(10, 4))
        self.bind_frame = ctk.CTkScrollableFrame(bcol, fg_color="transparent")
        self.bind_frame.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)

        # ------------------------------------------------------- flash
        foot = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=10)
        foot.grid(row=2, column=0, columnspan=2, sticky="ew", padx=8,
                  pady=(4, 8))
        foot.grid_columnconfigure(1, weight=1)
        self.flash_btn = ctk.CTkButton(
            foot, text="⚡ FLASH TO PAD", height=44, fg_color=C.ACCENT,
            font=font(self, "h2"), command=self._flash)
        self.flash_btn.grid(row=0, column=0, padx=(10, 6), pady=8)
        self.flash_log = LogPane(foot, height=64)
        self.flash_log.grid(row=0, column=1, sticky="ew", padx=6, pady=8)
        ctk.CTkButton(foot, text="Variant decl.", width=100,
                      fg_color=C.SURFACE2, font=font(self, "tiny"),
                      command=self._declare_variant).grid(row=0, column=2,
                                                           padx=(0, 10))

        self._render_bindings()

    # ---------------------------------------------------------- describe

    def _describe(self, ctl: int) -> str:
        return self.app.profile.get(ctl).describe()

    # ----------------------------------------------------------- pick

    def _pick(self, ctl: int):
        name = self.app.layout.control_name(ctl)
        AssignmentDialog(self.winfo_toplevel(), ctl, name,
                         self.app.profile.get(ctl), self._assign_done)

    def _assign_done(self, ctl: int, assignment: Assignment):
        self.app.profile.set(ctl, assignment)
        self.app.profile.layer = self.layer_var.get()
        self._render_bindings()
        self.pad.refresh()
        self.app.notify("binding")

    # ---------------------------------------------------------- render

    def _render_bindings(self):
        for w in self.bind_frame.winfo_children():
            w.destroy()
        p = self.app.profile
        ctls = self.app.layout.all_ctls
        for ctl in ctls:
            a = p.get(ctl)
            row = ctk.CTkFrame(self.bind_frame, fg_color=C.SURFACE2,
                               corner_radius=8)
            row.pack(fill="x", padx=4, pady=2)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkFrame(row, width=4, corner_radius=2,
                         fg_color=TYPE_COLOR.get(a.type, C.DIM)
                         ).grid(row=0, column=0, rowspan=2, sticky="ns",
                                padx=(4, 0), pady=4)
            ctk.CTkLabel(row, text=self.app.layout.control_name(ctl),
                         font=font(self, "small"), text_color=C.TEXT,
                         anchor="w").grid(row=0, column=1, sticky="w",
                                          padx=8)
            ctk.CTkLabel(row, text=a.describe(), font=font(self, "tiny"),
                         text_color=C.MUTED, anchor="w").grid(
                row=1, column=1, sticky="w", padx=8, pady=(0, 4))
            ctk.CTkButton(row, text="✕", width=28, fg_color="transparent",
                          text_color=C.DIM, font=font(self, "tiny"),
                          command=lambda c=ctl: self._clear(c)
                          ).grid(row=0, column=2, rowspan=2, padx=4)
        self.profile_label.configure(text=f"profile: {p.name}")

    def _clear(self, ctl):
        self.app.profile.set(ctl, Assignment())
        self._render_bindings()
        self.pad.refresh()

    # ---------------------------------------------------------- changes

    def _layout_changed(self, name):
        self.app.set_layout(Layout.from_preset(name))
        self.pad.set_layout(self.app.layout)
        self._render_bindings()

    def _layer_changed(self):
        self.app.profile.layer = self.layer_var.get()

    def _on_state(self, what):
        if what in ("profile", "device", "layout"):
            self.layer_var.set(self.app.profile.layer)
            self.pad.refresh()
            self._render_bindings()
            self.profile_label.configure(
                text=f"profile: {self.app.profile.name}")

    # ----------------------------------------------------------- flash

    def _flash(self):
        dev = self.app.device
        if dev is None:
            self.app.log("flash: no device — scan first")
            return
        if not dev.write_access():
            self.flash_log.log(
                "⚠ device node not writable — run as root or install the "
                "udev rule (scripts/install_udev.sh). Attempting anyway…")
        self.app.profile.layer = self.layer_var.get()
        self.flash_btn.configure(state="disabled", text="FLASHING…")
        self.flash_log.log(f"flashing '{self.app.profile.name}' "
                           f"layer {self.app.profile.layer} "
                           f"({len(self.app.profile.bindings)} bindings)…")

        def work():
            try:
                t = UsbTransport(dev.vid, dev.pid, interface=1,
                                 timeout_ms=2000)
                self.app.transport = t
                model = t.connect()
                self.flash_log.log(f"connected: {model.label} "
                                   f"({model.path or 'path ?'})")
                fl = Flasher(t, on_step=lambda s: self.winfo_toplevel()
                             .after(0, lambda: self.flash_log.log(
                                 f"  {'OK' if s.ok else 'ERR'}  {s.label}: "
                                 f"{s.row_hex}" + (f"  <- {s.error}"
                                                   if s.error else ""))))
                result = fl.flash_profile(self.app.profile, self.app.layout)
                self.winfo_toplevel().after(0, lambda: self._flash_done(result))
            except Exception as e:
                err = e
                self.winfo_toplevel().after(0, lambda: self._flash_done(None, err))

        import threading
        threading.Thread(target=work, daemon=True).start()

    def _flash_done(self, result, error=None):
        self.flash_btn.configure(state="normal", text="⚡ FLASH TO PAD")
        if error is not None:
            self.flash_log.log(f"✗ flash failed: {error}")
            return
        for line in result.log_lines():
            self.flash_log.log(line)
        if result.ok:
            self.flash_log.log(f"✓ FLASH COMPLETE via opener "
                               f"{result.opener or '?'} — saved to pad flash")
            self.app.log("flash complete")
        else:
            self.flash_log.log("✗ flash had errors — see steps above "
                               "(opener NAK = hub path; try a direct port)")
            self.app.log("flash incomplete")

    def _declare_variant(self):
        dev = self.app.device
        if dev is None:
            return
        L = self.app.layout
        try:
            t = UsbTransport(dev.vid, dev.pid, interface=1)
            with t:
                Flasher(t, on_step=lambda s: self.app.log(
                    f"variant step: {s.label} {'OK' if s.ok else s.error}"
                )).declare_variant(L)
        except Exception as e:
            self.app.log(f"variant decl failed: {e}")