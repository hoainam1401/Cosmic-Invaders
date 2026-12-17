from cosmic_invaders.profile import Profile
from cosmic_invaders.storage import load_profile, save_profile


def test_missing_file_returns_default_profile(tmp_path):
    profile = load_profile(tmp_path / "missing.json")
    assert profile.high_score == 0
    assert profile.stars == 0
    assert profile.highest_level == 1
    assert all(value == 0 for value in profile.upgrades.values())


def test_save_and_load_roundtrip_creates_parent_dirs(tmp_path):
    path = tmp_path / "nested" / "profile.json"
    original = Profile(
        high_score=1234,
        stars=456,
        highest_level=7,
        upgrades={"weapon": 2, "hull": 1, "shield": 0, "bombs": 3, "magnet": 1},
    )
    assert save_profile(original, path) is True
    loaded = load_profile(path)
    assert loaded.high_score == 1234
    assert loaded.stars == 456
    assert loaded.highest_level == 7
    assert loaded.upgrades == original.upgrades


def test_corrupt_file_returns_default_profile(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text("not json", encoding="utf-8")
    assert load_profile(path).high_score == 0


def test_invalid_payload_fields_fall_back_safely(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text(
        '{"high_score": "10", "stars": true, "highest_level": null, '
        '"upgrades": {"weapon": "3", "hull": 2, "shield": 99}}',
        encoding="utf-8",
    )
    profile = load_profile(path)
    assert profile.high_score == 0
    assert profile.stars == 0
    assert profile.highest_level == 1
    assert profile.upgrades["hull"] == 2
    assert profile.upgrades["shield"] == 3
    assert profile.upgrades["weapon"] == 0
