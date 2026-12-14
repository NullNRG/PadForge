"""Profile model + YAML store round-trips."""

from padforge.core.profile import Assignment, Profile, ProfileStore


def _sample() -> Profile:
    p = Profile(name="media default", layer=1, led="off")
    p.set(1, Assignment(type="media", usage=0x00CD))
    p.set(2, Assignment(type="media", usage=0x00B1))
    p.set(3, Assignment(type="key", mod=0x01, code=0x1D))
    p.set(13, Assignment(type="media", usage=0x00EA))
    p.set(14, Assignment(type="mouse", button=1, wheel=0))
    p.set(15, Assignment(type="macro", strokes=[(0, 0x04), (0, 0x28)]))
    return p


def test_assignment_roundtrip():
    p = _sample()
    q = Profile.from_yaml(p.to_yaml())
    assert q.name == p.name and q.layer == p.layer and q.led == p.led
    assert q.bindings.keys() == p.bindings.keys()
    for ctl in p.bindings:
        a, b = p.get(ctl), q.get(ctl)
        assert a.type == b.type
        if a.type == "media":
            assert a.usage == b.usage
        elif a.type == "key":
            assert (a.mod, a.code) == (b.mod, b.code)
        elif a.type == "mouse":
            assert a.button == b.button
        elif a.type == "macro":
            assert a.strokes == b.strokes


def test_describe():
    p = _sample()
    assert p.get(1).describe() == "media:playpause"
    assert p.get(3).describe() == "lctrl+z"
    assert p.get(14).describe() == "mouse:left"
    assert p.get(15).describe() == "macro:2 stroke(s)"
    assert p.get(99).describe() == "—"


def test_summary():
    s = _sample().summary()
    assert s["bindings"] == 6
    assert s["by_type"]["media"] == 3


def test_store(tmp_path):
    store = ProfileStore(tmp_path / "profiles")
    assert store.list() == []
    p = _sample()
    store.save(p)
    assert store.list() == ["media-default"]
    assert store.exists("media default")
    q = store.load("media default")
    assert q.get(1).usage == 0x00CD
    store.delete("media default")
    assert store.list() == []
    assert not store.delete("nope")


def test_presets(tmp_path):
    pre = tmp_path / "presets"
    pre.mkdir()
    (pre / "media_default.yaml").write_text(_sample().to_yaml())
    store = ProfileStore(tmp_path / "profiles", presets=pre)
    assert store.list_presets() == ["media_default"]
    p = store.load_preset("media_default")
    assert p.get(2).usage == 0x00B1