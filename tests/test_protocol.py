"""Protocol builders — pinned against the hardware-verified 1189:8890
flash (2026-12): every row below was ACK'd by a real pad."""

from padforge.core import protocol as P


def test_openers():
    assert P.opener_a1(1) == bytes([0x03, 0xA1, 0x01])
    assert P.opener_fe(1) == bytes([0x03, 0xFE, 0x01, 0x01, 0x01])


def test_layer_kind():
    assert P.layer_kind(1, P.KIND_KEY) == 0x11
    assert P.layer_kind(1, P.KIND_MEDIA) == 0x12
    assert P.layer_kind(2, P.KIND_MOUSE) == 0x23
    try:
        P.layer_kind(0, 1)
        assert False, "layer 0 should raise"
    except ValueError:
        pass
    try:
        P.layer_kind(16, 1)
        assert False, "layer 16 should raise"
    except ValueError:
        pass


def test_verified_flash_rows():
    """The exact rows from the successful 2026-12 flash."""
    assert P.media_row(1, 1, 0x00CD) == bytes([0x03, 0x01, 0x12, 0xCD, 0x00])
    assert P.media_row(2, 1, 0x00B1) == bytes([0x03, 0x02, 0x12, 0xB1, 0x00])
    assert P.media_row(3, 1, 0x00B0) == bytes([0x03, 0x03, 0x12, 0xB0, 0x00])
    assert P.media_row(13, 1, 0x00EA) == bytes([0x03, 0x0D, 0x12, 0xEA, 0x00])
    assert P.media_row(14, 1, 0x00E2) == bytes([0x03, 0x0E, 0x12, 0xE2, 0x00])
    assert P.media_row(15, 1, 0x00E9) == bytes([0x03, 0x0F, 0x12, 0xE9, 0x00])


def test_key_row():
    row = P.key_row(1, 1, 0x03, 0x68)   # ctrl+shift+f13 on btn1
    assert row == bytes([0x03, 0x01, 0x11, 0x01, 0x01, 0x03, 0x68])


def test_mouse_row():
    row = P.mouse_row(1, 1, button=1, wheel=0, mod=0)
    assert row == bytes([0x03, 0x01, 0x13, 0x01, 0x00, 0x00, 0x00, 0x00])


def test_macro_row():
    row = P.macro_row(1, 1, [(0, 0x04), (0, 0x28)])
    assert row[0] == 0x03 and row[1] == 0x01
    assert row[2] == 0x12          # layer 1, macroplay nibble
    assert row[3] == 0x02          # two strokes
    assert row[4:] == bytes([0, 0, 4, 1, 0, 0x28])
    try:
        P.macro_row(1, 1, [])
        assert False
    except ValueError:
        pass


def test_save_led_identify_variant():
    assert P.save_row() == bytes([0x03, 0xAA, 0xAA])
    assert P.led_row(0) == bytes([0x03, 0xB0, 0x08, 0x00])
    assert P.led_row_k8890(2) == bytes([0x03, 0xB0, 0x18, 0x02])
    assert P.identify_row() == bytes([0x03, 0xFB, 0xFB, 0xFB])
    assert P.variant_row(3, 1) == bytes([0x03, 0xFC, 0xFC, 0x03, 0x01])


def test_frame():
    f = P.frame(P.save_row())
    assert len(f) == 64
    assert f[:3] == bytes([0x03, 0xAA, 0xAA])
    assert f[3:] == bytes(61)


def test_media_usage_high_byte():
    """0x00CD splits low-first: CD 00, never 00 CD."""
    row = P.media_row(5, 3, 0x00CD)
    assert row[3] == 0xCD and row[4] == 0x00
    assert row[2] == (3 << 4) | 0x02