"""Shared widgets: StatusCard, LogPane, PadVisual, AssignmentDialog.

Each widget owns one job and knows nothing about the tabs around it.
"""

from __future__ import annotations

import customtkinter as ctk

from .theme import C, TYPE_COLOR, font


# ---------------------------------------------------------------- cards

class StatusCard(ctk.CTkFrame):
    """Title + big value + optional detail, with an accent edge."""

    def __init__(self, master, title: str, value: str = "—",
                 detail: str = "", accent: str = C.ACCENT, **kw):
        super().__init__(master, fg_color=C.SURFACE, corner_radius=10, **kw)
        self.grid_columnconfigure(1, weight=1)
        self._edge = ctk.CTkFrame(self, width=4, corner_radius=2,
                                  fg_color=accent)
        self._edge.grid(row=0, column=0, rowspan=3, sticky="ns",
                        padx=(6, 0), pady=6)
        self._title = ctk.CTkLabel(self, text=title.upper(),
                                   font=font(master, "tiny"),
                                   text_color=C.MUTED, anchor="w")
        self._title.grid(row=0, column=1, sticky="ew", padx=10, pady=(8, 0))
        self._value = ctk.CTkLabel(self, text=value, font=font(master, "h1"),
                                   text_color=C.TEXT, anchor="w")
        self._value.grid(row=1, column=1, sticky="ew", padx=10)
        self._detail = ctk.CTkLabel(self, text=detail,
                                    font=font(master, "tiny"),
                                    text_color=C.DIM, anchor="w")
        self._detail.grid(row=2, column=1, sticky="ew", padx=10, pady=(0, 8))

    def set(self, value: str, detail: str | None = None,
            accent: str | None = None):
        self._value.configure(text=value)
        if detail is not None:
            self._detail.configure(text=detail)
        if accent is not None:
            self._edge.configure(fg_color=accent)


class LogPane(ctk.CTkFrame):
    """Scrolling monospace log with trim."""

    def __init__(self, master, height: int = 180, **kw):
        super().__init__(master, fg_color=C.SURFACE, corner_radius=10, **kw)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._box = ctk.CTkTextbox(self, height=height, wrap="word",
                                   fg_color=C.SURFACE, text_color=C.TEXT,
                                   font=font(master, "tiny"),
                                   corner_radius=8, activate_scrollbars=True)
        self._box.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self._lines = 0

    def log(self, msg: str):
        self._box.insert("end", msg + "\n")
        self._lines += 1
        if self._lines > 600:
            self._box.delete("1.0", "200.0")
            self._lines -= 200
        self._box.see("end")

    def clear(self):
        self._box.delete("1.0", "end")
        self._lines = 0


# ---------------------------------------------------------------- pad

class PadVisual(ctk.CTkFrame):
    """Interactive diagram of the pad: key buttons + knob action ring.

    Clicking a control calls ``on_pick(ctl)``. Bindings are rendered via
    ``describe(ctl) -> str`` so the pad doubles as a live binding map.
    """

    def __init__(self, master, layout, describe, on_pick, **kw):
        super().__init__(master, fg_color=C.SURFACE, corner_radius=12, **kw)
        self.layout = layout
        self.describe = describe
        self.on_pick = on_pick
        self._buttons: dict = {}
        self._knobs: dict = {}
        self._build()

    def _build(self):
        for w in self.winfo_children():
            w.destroy()
        self._buttons.clear()
        self._knobs.clear()
        L = self.layout
        keys = L.key_ctls
        n_cols = max(1, min(len(keys), 6))
        for idx, ctl in enumerate(keys):
            r, c = divmod(idx, n_cols)
            btn = ctk.CTkButton(
                self, text=self._label(ctl), height=64, corner_radius=10,
                fg_color=C.SURFACE2, hover_color=C.ACCENT_DARK,
                text_color=C.TEXT, font=font(self, "pad_key"),
                anchor="w", command=lambda c=ctl: self.on_pick(c))
            btn.grid(row=r, column=c, sticky="ew", padx=6, pady=6)
            self._buttons[ctl] = btn
        for k in range(L.knobs):
            row = ctk.CTkFrame(self, fg_color="transparent")
            row.grid(row=len(keys) // n_cols + 1 + k, column=0,
                     columnspan=n_cols, sticky="ew", padx=6, pady=4)
            cap = ctk.CTkLabel(row, text="KNOB" if L.knobs == 1
                               else f"KNOB {k}",
                               font=font(self, "pad_lbl"), text_color=C.KNOB)
            cap.grid(row=0, column=0, padx=(0, 10))
            for i, action in enumerate(L.actions):
                ctl = L.knob_ctl(k, action)
                btn = ctk.CTkButton(
                    row, text=self._label(ctl), height=48, corner_radius=24,
                    fg_color=C.SURFACE2, hover_color="#3a2d5e",
                    text_color=C.TEXT, font=font(self, "small"),
                    command=lambda c=ctl: self.on_pick(c))
                btn.grid(row=0, column=i + 1, padx=4, pady=4, sticky="ew")
                row.grid_columnconfigure(i + 1, weight=1)
                self._knobs[ctl] = btn
        for c in range(n_cols):
            self.grid_columnconfigure(c, weight=1)

    def _label(self, ctl: int) -> str:
        name = self.layout.control_name(ctl)
        desc = self.describe(ctl) or "—"
        return f"{name}\n{desc}"

    def set_layout(self, layout):
        self.layout = layout
        self._build()

    def refresh(self):
        for ctl, btn in self._buttons.items():
            btn.configure(text=self._label(ctl))
        for ctl, btn in self._knobs.items():
            btn.configure(text=self._label(ctl))


# ------------------------------------------------------------ dialog

class AssignmentDialog(ctk.CTkToplevel):
    """Modal editor for one control's binding.

    Types: none / key (mods + code) / media (consumer usage) /
    mouse (button + wheel + mods) / macro (stroke list).
    """

    def __init__(self, master, ctl: int, ctl_name: str, current,
                 on_done):
        super().__init__(master)
        self.title(f"Assign — {ctl_name}")
        self.geometry("460x560")
        self.configure(fg_color=C.BG)
        self.on_done = on_done
        self.ctl = ctl
        self.result = None

        hdr = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=10)
        hdr.pack(fill="x", padx=14, pady=(14, 8))
        ctk.CTkLabel(hdr, text=f"CONTROL {ctl_name}  (id {ctl}, 0x{ctl:02X})",
                     font=font(self, "h2"), text_color=C.TEXT
                     ).pack(anchor="w", padx=12, pady=8)

        self.type_var = ctk.StringVar(value=current.type)
        seg = ctk.SegmentedButton(self, values=["none", "key", "media",
                                                "mouse", "macro"],
                                  variable=self.type_var,
                                  command=self._switch)
        seg.pack(fill="x", padx=14, pady=(0, 8))

        self.body = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=10)
        self.body.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        # --- key pane
        self.key_pane = ctk.CTkFrame(self.body, fg_color="transparent")
        self.mod_vars = {}
        for i, m in enumerate(["ctrl", "shift", "alt", "super"]):
            var = ctk.BooleanVar(value=bool(current.mod) and
                                {"ctrl": 1, "shift": 2, "alt": 4,
                                 "super": 8}[m] & current.mod)
            cb = ctk.CTkCheckBox(self.key_pane, text=m, variable=var,
                                 font=font(self, "small"))
            cb.grid(row=0, column=i, padx=8, pady=8)
            self.mod_vars[m] = var
        ctk.CTkLabel(self.key_pane, text="key (name or 0xNN, last part)",
                     font=font(self, "small"), text_color=C.MUTED
                     ).grid(row=1, column=0, columnspan=2, sticky="w",
                            padx=8)
        self.key_entry = ctk.CTkEntry(self.key_pane, width=200,
                                      font=font(self, "mono"),
                                      fg_color=C.SURFACE2)
        self.key_entry.grid(row=2, column=0, columnspan=2, sticky="w",
                            padx=8, pady=(0, 8))
        if current.code:
            self.key_entry.insert(0, current.describe().split("+")[-1])

        # --- media pane
        self.media_pane = ctk.CTkFrame(self.body, fg_color="transparent")
        from ..core.keycodes import CONSUMER_MEDIA
        names = sorted(set(CONSUMER_MEDIA) - {"play"}) or list(CONSUMER_MEDIA)
        self.media_var = ctk.StringVar(value="playpause")
        ctk.CTkLabel(self.media_pane, text="media action",
                     font=font(self, "small"), text_color=C.MUTED
                     ).grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        om = ctk.CTkOptionMenu(self.media_pane, values=names,
                               variable=self.media_var, width=180,
                               fg_color=C.SURFACE2, font=font(self, "small"))
        om.grid(row=1, column=0, sticky="w", padx=8, pady=4)
        ctk.CTkLabel(self.media_pane, text="or raw usage 0xHHHH",
                     font=font(self, "small"), text_color=C.MUTED
                     ).grid(row=2, column=0, sticky="w", padx=8)
        self.media_raw = ctk.CTkEntry(self.media_pane, width=120,
                                      font=font(self, "mono"),
                                      fg_color=C.SURFACE2)
        self.media_raw.grid(row=3, column=0, sticky="w", padx=8, pady=(0, 8))
        if current.usage:
            self.media_raw.insert(0, f"0x{current.usage:04X}")

        # --- mouse pane
        self.mouse_pane = ctk.CTkFrame(self.body, fg_color="transparent")
        self.mouse_btn_var = ctk.StringVar(value="left")
        ctk.CTkLabel(self.mouse_pane, text="button",
                     font=font(self, "small"), text_color=C.MUTED
                     ).grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        ctk.CTkOptionMenu(self.mouse_pane,
                          values=["left", "right", "middle", "back",
                                  "forward"],
                          variable=self.mouse_btn_var, width=140,
                          fg_color=C.SURFACE2, font=font(self, "small")
                          ).grid(row=1, column=0, sticky="w", padx=8, pady=4)
        ctk.CTkLabel(self.mouse_pane, text="wheel delta",
                     font=font(self, "small"), text_color=C.MUTED
                     ).grid(row=2, column=0, sticky="w", padx=8)
        self.wheel_entry = ctk.CTkEntry(self.mouse_pane, width=80,
                                        font=font(self, "mono"),
                                        fg_color=C.SURFACE2)
        self.wheel_entry.grid(row=3, column=0, sticky="w", padx=8,
                              pady=(0, 8))
        if current.wheel:
            self.wheel_entry.insert(0, str(current.wheel))

        # --- macro pane
        self.macro_pane = ctk.CTkFrame(self.body, fg_color="transparent")
        self.strokes = list(current.strokes) or []
        self.stroke_list = ctk.CTkTextbox(self.macro_pane, height=140,
                                          font=font(self, "mono"),
                                          fg_color=C.SURFACE2)
        self.stroke_list.grid(row=0, column=0, columnspan=3, sticky="ew",
                              padx=8, pady=8)
        ctk.CTkLabel(self.macro_pane,
                     text="add stroke: mod+code (e.g. ctrl+alt+del or 0+4)",
                     font=font(self, "tiny"), text_color=C.MUTED
                     ).grid(row=1, column=0, columnspan=3, sticky="w", padx=8)
        self.stroke_entry = ctk.CTkEntry(self.macro_pane, width=220,
                                         font=font(self, "mono"),
                                         fg_color=C.SURFACE2)
        self.stroke_entry.grid(row=2, column=0, columnspan=2, sticky="w",
                               padx=8, pady=(0, 8))
        ctk.CTkButton(self.macro_pane, text="add", width=60,
                      command=self._add_stroke).grid(row=2, column=2,
                                                      padx=(0, 8))
        ctk.CTkButton(self.macro_pane, text="remove last", width=100,
                      fg_color=C.SURFACE2,
                      command=self._del_stroke).grid(row=3, column=0,
                                                      columnspan=2,
                                                      sticky="w", padx=8,
                                                      pady=(0, 8))
        self._render_strokes()

        self._panes = {"none": None, "key": self.key_pane,
                       "media": self.media_pane, "mouse": self.mouse_pane,
                       "macro": self.macro_pane}
        self._switch()

        # --- footer
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=14, pady=(0, 14))
        ctk.CTkButton(foot, text="CANCEL", width=110, fg_color=C.SURFACE2,
                      command=self.destroy).pack(side="left")
        ctk.CTkButton(foot, text="APPLY", width=110, fg_color=C.ACCENT,
                      command=self._apply).pack(side="right")

        self.transient(master)
        self.after(120, self._center)
        self.focus_set()

    # ------------------------------------------------------------ helpers

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = self.master.winfo_rootx() + (self.master.winfo_width() - w) // 2
        y = self.master.winfo_rooty() + (self.master.winfo_height() - h) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _switch(self):
        pane = self._panes.get(self.type_var.get())
        for p in self._panes.values():
            if p is not None:
                p.pack_forget()
        if pane is not None:
            pane.pack(fill="both", expand=True, padx=8, pady=8)

    def _render_strokes(self):
        self.stroke_list.delete("1.0", "end")
        from ..core.keycodes import KEYBOARD_BY_USAGE
        for i, (m, c) in enumerate(self.strokes):
            name = KEYBOARD_BY_USAGE.get(c, f"0x{c:02X}")
            self.stroke_list.insert("end", f"  {i}: mod=0x{m:02X} {name}\n")

    def _add_stroke(self):
        from ..core.keycodes import resolve_key
        text = self.stroke_entry.get().strip()
        if not text:
            return
        try:
            if "+" in text:
                mod, code = resolve_key(text)
            else:
                mod, code = 0, int(text, 0)
        except ValueError:
            return
        self.strokes.append((mod, code))
        self._render_strokes()

    def _del_stroke(self):
        if self.strokes:
            self.strokes.pop()
            self._render_strokes()

    def _apply(self):
        from ..core.profile import Assignment
        from ..core.keycodes import (CONSUMER_MEDIA, modifier_mask,
                                     resolve_key)
        t = self.type_var.get()
        a = Assignment(type=t)
        if t == "key":
            mask = modifier_mask([m for m, v in self.mod_vars.items()
                                  if v.get()])
            try:
                mask, code = resolve_key(
                    "+".join([m for m, v in self.mod_vars.items()
                              if v.get()] + [self.key_entry.get().strip()]))
            except ValueError:
                pass
            a.mod, a.code = mask, code
        elif t == "media":
            raw = self.media_raw.get().strip()
            a.usage = (int(raw, 16) if raw.startswith("0x")
                       else CONSUMER_MEDIA.get(self.media_var.get(), 0x00CD))
        elif t == "mouse":
            a.button = {"left": 1, "right": 2, "middle": 4,
                        "back": 8, "forward": 16}[self.mouse_btn_var.get()]
            try:
                a.wheel = int(self.wheel_entry.get() or 0)
            except ValueError:
                a.wheel = 0
        elif t == "macro":
            a.strokes = list(self.strokes)
        self.result = a
        self.on_done(self.ctl, a)
        self.destroy()