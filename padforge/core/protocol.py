"""Wire protocol for the CH57x/CH55x macropad family (1189:8890 + siblings).

Pure message builders — no I/O. Every row is 64 bytes: report ID ``0x03``
as byte 0, zero-padded (see :func:`frame`).

Verified against a real 1189:8890 3-key + 1-knob pad (2026-12): sequence A
opener + media rows + save, all eight writes ACK'd on a direct root port.

Dialect notes
-------------
- ch57x-2 (1189:8890): config channel is interface 1, OUT-only EP 0x02.
  Opener A ``03 a1 <layer>`` (layer select; vendor-capture verified via
  nonatofabio/macrokey-driver). Opener B ``03 fe <layer> 01 01`` (k8890
  start; kriomant/soyunomas-macroknob dialect) is the fallback.
- ch57x-1 (884x/885x): config on interface 0 hidraw with a 64-byte zero
  init convention (those units ACK every OUT with a 1-byte ``00``).
- The zero init is NOT required (and NAKs) on OUT-only ch57x-2 units.

Byte layout of a binding row::

    [03] [ctl] [kind-byte] [sub] [set] [mod] [code] ...
     |     |       |         |     |      |     |
     |     |       |         |     |      |     +- HID usage / media low byte
     |     |       |         |     |      +- modifier mask
     |     |       |         |     +------- 0x01 = set (0x00 = query)
     |     |       |         +------------- key/mouse specific
     |     |       +----------------------- ((layer) << 4) | kind   (layer 1-based)
     |     +------------------------------ control id (1..12 keys, 13.. knob actions)
     +------------------------------------- report ID 0x03
"""

REPORT_ID = 0x03
ROW_LEN = 64

# Binding kinds (low nibble of the kind byte).
KIND_KEY = 0x01
KIND_MEDIA = 0x02
KIND_MOUSE = 0x03

# Well-known command bytes.
OPENER_A1 = 0xA1  # layer select — ch57x-2 opener A (verified)
OPENER_FE = 0xFE  # k8890 start — opener B (fallback)
SAVE = 0xAA       # save bindings to flash: 03 aa aa
LED = 0xB0        # LED mode row
IDENTIFY = 0xFB   # identify: 03 fb fb fb (no readback on OUT-only units)
VARIANT = 0xFC    # variant declaration: 03 fc fc <keys> <knobs>


def layer_kind(layer: int, kind: int) -> int:
    """Kind byte for a 1-based layer: ``(layer << 4) | kind``.

    Layer 1, key binding -> 0x11; layer 1, media binding -> 0x12 (matches
    the hardware-verified rows).
    """
    if not 1 <= layer <= 0x0F:
        raise ValueError(f"layer out of range 1..15: {layer}")
    return (layer << 4) | (kind & 0x0F)


def frame(row) -> bytes:
    """Pad a message row to the 64-byte wire size."""
    out = bytes(bytearray(row))[:ROW_LEN]
    return out.ljust(ROW_LEN, b"\x00")


# ---------------------------------------------------------------- openers

def opener_a1(layer: int = 1) -> bytes:
    """Sequence A opener: layer select ``03 a1 <layer>`` (verified)."""
    return bytes([REPORT_ID, OPENER_A1, layer])


def opener_fe(layer: int = 1) -> bytes:
    """Sequence B opener: k8890 start ``03 fe <layer> 01 01`` (fallback)."""
    return bytes([REPORT_ID, OPENER_FE, layer, 0x01, 0x01])


# ---------------------------------------------------------------- bindings

def key_row(ctl: int, layer: int = 1, mod: int = 0, code: int = 0) -> bytes:
    """Keyboard binding: ``03 <ctl> <kind> 01 01 <mod> <code>``."""
    return bytes([REPORT_ID, ctl, layer_kind(layer, KIND_KEY),
                  0x01, 0x01, mod & 0xFF, code & 0xFF])


def media_row(ctl: int, layer: int = 1, usage: int = 0) -> bytes:
    """Consumer-media binding, low byte first: ``03 <ctl> <kind> <lo> <hi>``."""
    return bytes([REPORT_ID, ctl, layer_kind(layer, KIND_MEDIA),
                  usage & 0xFF, (usage >> 8) & 0xFF])


def mouse_row(ctl: int, layer: int = 1, button: int = 0,
              wheel: int = 0, mod: int = 0) -> bytes:
    """Mouse binding (VMacropad framing adapted to the layer/kind byte).

    NOT hardware-verified on 8890 — mark results accordingly.
    """
    return bytes([REPORT_ID, ctl, layer_kind(layer, KIND_MOUSE),
                  button & 0xFF, 0x00, 0x00, wheel & 0xFF, mod & 0xFF])


def macro_row(ctl: int, layer: int = 1, strokes=()) -> bytes:
    """Macro binding (k8890 MACROPLAY style): header + per-stroke
    ``[index, mod, code]`` triples.

    NOT hardware-verified on 8890 — mark results accordingly.
    """
    strokes = list(strokes)
    if not 1 <= len(strokes) <= 16:
        raise ValueError(f"macro needs 1..16 strokes, got {len(strokes)}")
    body = bytearray([REPORT_ID, ctl, layer_kind(layer, KIND_KEY) | 0x01,
                      len(strokes)])
    # kind byte carries MACROPLAY in the type nibble; sub byte = length.
    body[2] = ((layer << 4) | 0x02)
    for i, (mod, code) in enumerate(strokes):
        body += bytes([i, mod & 0xFF, code & 0xFF])
    return bytes(body)


# ---------------------------------------------------------------- commands

def save_row() -> bytes:
    """Commit bindings to flash: ``03 aa aa`` (verified)."""
    return bytes([REPORT_ID, SAVE, SAVE])


def led_row(mode: int) -> bytes:
    """LED mode row: ``03 b0 08 <mode>`` (VMacropad framing; k8890 uses
    ``03 b0 18 <mode>`` — try VMacropad first on 8890)."""
    return bytes([REPORT_ID, LED, 0x08, mode & 0xFF])


def led_row_k8890(mode: int) -> bytes:
    """k8890-dialect LED row: ``03 b0 18 <mode>``."""
    return bytes([REPORT_ID, LED, 0x18, mode & 0xFF])


def identify_row() -> bytes:
    """Identify probe: ``03 fb fb fb`` (readback only on IN-capable units)."""
    return bytes([REPORT_ID, IDENTIFY, IDENTIFY, IDENTIFY])


def variant_row(keys: int, knobs: int) -> bytes:
    """Variant declaration: ``03 fc fc <keys> <knobs>``.

    A wrong declaration makes keys/knobs misbehave and looks exactly like
    broken hardware. (3, 1) is a valid combo (3 keys + 1 knob).
    """
    return bytes([REPORT_ID, VARIANT, VARIANT, keys & 0xFF, knobs & 0xFF])


def zero_init() -> bytes:
    """64-byte zero init (ch57x-1 convention; NAKs on OUT-only ch57x-2)."""
    return bytes(ROW_LEN)