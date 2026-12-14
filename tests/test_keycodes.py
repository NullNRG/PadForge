"""Keycode tables and resolution."""

from padforge.core import keycodes as K


def test_resolve_key_plain():
    assert K.resolve_key("f13") == (0, 0x68)
    assert K.resolve_key("a") == (0, 0x04)
    assert K.resolve_key("escape") == (0, 0x29)      # alias
    assert K.resolve_key("enter") == (0, 0x28)


def test_resolve_key_mods():
    assert K.resolve_key("ctrl+shift+f13") == (0x03, 0x68)
    assert K.resolve_key("ctrl+alt+delete") == (0x05, 0x4C)
    assert K.resolve_key("ctrl+z") == (0x01, 0x1D)
    assert K.resolve_key("super+d") == (0x08, 0x07)


def test_modifier_mask_roundtrip():
    mask = K.modifier_mask(["ctrl", "shift"])
    assert mask == 0x03
    assert K.modifier_names(mask) == ["lctrl", "lshift"]
    assert K.modifier_names(0xFF) == sorted(K.MODIFIER_BY_BIT.values(),
                                            key=lambda n: K.MODIFIERS[n])


def test_keyboard_table_sane():
    assert K.KEYBOARD_USAGES["a"] == 0x04
    assert K.KEYBOARD_USAGES["z"] == 0x1D
    assert K.KEYBOARD_USAGES["f1"] == 0x3A
    assert K.KEYBOARD_USAGES["f12"] == 0x45
    assert K.KEYBOARD_USAGES["f13"] == 0x68
    assert K.KEYBOARD_USAGES["f24"] == 0x73
    assert K.KEYBOARD_USAGES["enter"] == 0x28
    assert K.KEYBOARD_USAGES["esc"] == 0x29
    # no duplicate usages
    assert len(set(K.KEYBOARD_USAGES.values())) == len(K.KEYBOARD_USAGES)


def test_media():
    assert K.media_usage("playpause") == 0x00CD
    assert K.media_usage("previous") == 0x00B1
    assert K.media_usage("0x00E9") == 0x00E9
    assert K.CONSUMER_MEDIA["volumeup"] == 0x00E9
    assert K.CONSUMER_MEDIA["volumedown"] == 0x00EA
    assert K.CONSUMER_MEDIA["mute"] == 0x00E2
    assert K.CONSUMER_MEDIA["next"] == 0x00B0


def test_key_name():
    assert K.key_name(0x04) == "a"
    assert K.key_name(0x68) == "f13"
    assert K.key_name(0x00CD) == "playpause"
    assert K.key_name(0xFF) == "0xFF"


def test_mouse_name():
    assert K.mouse_name(1) == "left"
    assert K.mouse_name(2) == "right"
    assert K.mouse_name(4) == "middle"