"""Profiles tab — save / load / delete named profiles + presets."""

from __future__ import annotations

import customtkinter as ctk

from ..core.profile import Profile
from .theme import C, font


class ProfilesTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        app.subscribe(self._on_state)

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ------------------------------------------------------ library
        lib = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        lib.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
        lib.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(lib, text="PROFILE LIBRARY", font=font(self, "h2"),
                     text_color=C.MUTED).grid(row=0, column=0, sticky="w",
                                              padx=14, pady=(10, 4))
        row = ctk.CTkFrame(lib, fg_color="transparent")
        row.grid(row=1, column=0, sticky="ew", padx=8, pady=4)
        row.grid_columnconfigure(0, weight=1)
        self.name_entry = ctk.CTkEntry(row, placeholder_text="profile name…",
                                       font=font(self, "mono"),
                                       fg_color=C.SURFACE2)
        self.name_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ctk.CTkButton(row, text="💾 Save", width=90, fg_color=C.ACCENT,
                      command=self._save).grid(row=0, column=1, padx=(0, 6))
        ctk.CTkButton(row, text="🗑 Delete", width=90, fg_color=C.SURFACE2,
                      command=self._delete).grid(row=0, column=2)
        self.list_frame = ctk.CTkScrollableFrame(lib, fg_color="transparent")
        self.list_frame.grid(row=2, column=0, sticky="nsew", padx=6, pady=4)

        # ------------------------------------------------------ presets
        pre = ctk.CTkFrame(self, fg_color=C.SURFACE, corner_radius=12)
        pre.grid(row=0, column=1, sticky="nsew", padx=(4, 8), pady=8)
        pre.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(pre, text="PRESETS", font=font(self, "h2"),
                     text_color=C.MUTED).grid(row=0, column=0, sticky="w",
                                              padx=14, pady=(10, 4))
        self.preset_frame = ctk.CTkScrollableFrame(pre, fg_color="transparent")
        self.preset_frame.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        ctk.CTkLabel(pre, text="presets load into the editor — save them "
                               "to the library to keep", font=font(self, "tiny"),
                     text_color=C.DIM).grid(row=2, column=0, sticky="w",
                                            padx=14, pady=(0, 8))

        self._render()

    # ------------------------------------------------------------ render

    def _render(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        names = self.app.store.list()
        if not names:
            ctk.CTkLabel(self.list_frame, text="— no saved profiles —",
                         font=font(self, "small"), text_color=C.DIM
                         ).pack(pady=8)
        for name in names:
            try:
                p = self.app.store.load(name)
                sub = p.summary()
                detail = (f"layer {sub['layer']} · {sub['bindings']} bindings"
                          + (f" · led {sub['led']}" if sub["led"] else ""))
            except Exception as e:
                detail = f"(unreadable: {e})"
            ctk.CTkButton(
                self.list_frame, anchor="w", height=52, fg_color=C.SURFACE2,
                hover_color=C.ACCENT_DARK, text_color=C.TEXT,
                font=font(self, "small"), text=f"{name}\n{detail}",
                command=lambda n=name: self._load(n)).pack(fill="x", padx=4,
                                                           pady=3)
        for w in self.preset_frame.winfo_children():
            w.destroy()
        presets = self.app.store.list_presets()
        if not presets:
            ctk.CTkLabel(self.preset_frame, text="— none —",
                         font=font(self, "small"), text_color=C.DIM
                         ).pack(pady=8)
        for name in presets:
            ctk.CTkButton(self.preset_frame, anchor="w", height=44,
                          fg_color=C.SURFACE2, hover_color="#3a2d5e",
                          text_color=C.TEXT, font=font(self, "small"),
                          text=f"⚡ {name}",
                          command=lambda n=name: self._load_preset(n)
                          ).pack(fill="x", padx=4, pady=3)

    # ------------------------------------------------------------- ops

    def _save(self):
        name = self.name_entry.get().strip() or self.app.profile.name
        self.app.profile.name = name
        path = self.app.store.save(self.app.profile)
        self.app.log(f"profile saved: {path}")
        self._render()

    def _load(self, name):
        self.app.set_profile(self.app.store.load(name))
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, name)
        self.app.log(f"profile loaded: {name}")

    def _load_preset(self, name):
        self.app.set_profile(self.app.store.load_preset(name))
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, name)
        self.app.log(f"preset loaded into editor: {name}")

    def _delete(self):
        name = self.name_entry.get().strip()
        if not name:
            return
        if self.app.store.delete(name):
            self.app.log(f"profile deleted: {name}")
        self._render()

    def _on_state(self, what):
        self._render()