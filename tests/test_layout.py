"""Layout control-ID mapping (the 3x1+knob pad the app is built around)."""

from padforge.core.layout import Layout


def test_3x1_knob_ctls():
    L = Layout.from_preset("3 keys + 1 knob (MINI KeyBoard / 1189:8890)")
    assert L.key_ctls == [1, 2, 3]
    assert L.all_ctls == [1, 2, 3, 13, 14, 15]
    assert L.knob_ctl(0, "ccw") == 13
    assert L.knob_ctl(0, "press") == 14
    assert L.knob_ctl(0, "cw") == 15


def test_two_knobs():
    L = Layout.from_preset("3 keys + 2 knobs")
    assert L.all_ctls == [1, 2, 3, 13, 14, 15, 16, 17, 18]
    assert L.knob_ctl(1, "cw") == 18


def test_control_names():
    L = Layout.from_preset("3 keys + 1 knob (MINI KeyBoard / 1189:8890)")
    assert L.control_name(1) == "btn1"
    assert L.control_name(13) == "knob-ccw"
    assert L.control_name(14) == "knob press"
    assert L.control_name(15) == "knob-cw"


def test_variant_bytes():
    L = Layout.from_preset("3 keys + 1 knob (MINI KeyBoard / 1189:8890)")
    assert L.variant_bytes() == bytes([0x03, 0xFC, 0xFC, 0x03, 0x01])