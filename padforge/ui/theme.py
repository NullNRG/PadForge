"""Theme — dark palette and fonts for the whole app.

One source of truth for colours so tabs and widgets stay consistent.
"""

from __future__ import annotations


class C:
    # surfaces
    BG      = "#0d1017"   # window background
    SURFACE = "#151a23"   # cards / frames
    SURFACE2 = "#1b2130"  # raised elements, inputs
    BORDER  = "#262d3d"   # hairlines
    # text
    TEXT    = "#e6edf3"
    MUTED   = "#8b949e"
    DIM     = "#59636e"
    # accents
    ACCENT  = "#4f9cff"   # primary action
    ACCENT_DARK = "#1f4a82"
    OK      = "#3fb950"
    WARN    = "#d29922"
    ERR     = "#f85149"
    KNOB    = "#a371f7"   # knob family
    KEY     = "#4f9cff"   # key family
    MEDIA   = "#3fb950"   # media family
    MOUSE   = "#d29922"   # mouse family
    MACRO   = "#f778ba"   # macro family


FONTS = {
    "title":   ("JetBrains Mono", 22, "bold"),
    "h1":      ("JetBrains Mono", 16, "bold"),
    "h2":      ("JetBrains Mono", 13, "bold"),
    "body":    ("JetBrains Mono", 12),
    "small":   ("JetBrains Mono", 11),
    "tiny":    ("JetBrains Mono", 10),
    "mono":    ("JetBrains Mono", 12),
    "pad_key": ("JetBrains Mono", 14, "bold"),
    "pad_lbl": ("JetBrains Mono", 10),
}


def font(app, role: str):
    """Resolve a font tuple into a CTkFont (cached on the app)."""
    import customtkinter as ctk
    cache = getattr(app, "_pf_fonts", None)
    if cache is None:
        cache = {}
        app._pf_fonts = cache
    if role not in cache:
        family, size, *weight = FONTS[role]
        cache[role] = ctk.CTkFont(family=family, size=size,
                                  weight=weight[0] if weight else "normal")
    return cache[role]


TYPE_COLOR = {"key": C.KEY, "media": C.MEDIA, "mouse": C.MOUSE,
              "macro": C.MACRO, "none": C.DIM}