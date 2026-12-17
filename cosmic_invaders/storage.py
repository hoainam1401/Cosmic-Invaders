"""Persistent profile storage (high score, stars, unlocked level, upgrades)."""

from __future__ import annotations

import json
from pathlib import Path

from .profile import Profile


def default_profile_path() -> Path:
    return Path.home() / ".cosmic_invaders" / "profile.json"


def load_profile(path: Path | None = None) -> Profile:
    """Return the stored profile, or a fresh one if missing/corrupt."""
    path = Path(path) if path is not None else default_profile_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Profile()
    if not isinstance(data, dict):
        return Profile()
    def _int(value, default: int) -> int:
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        return default

    upgrades = data.get("upgrades", {})
    if not isinstance(upgrades, dict):
        upgrades = {}
    clean_upgrades = {
        key: value
        for key, value in upgrades.items()
        if isinstance(value, int) and not isinstance(value, bool)
    }
    return Profile(
        high_score=_int(data.get("high_score", 0), 0),
        stars=_int(data.get("stars", 0), 0),
        highest_level=_int(data.get("highest_level", 1), 1),
        upgrades=clean_upgrades,
    )


def save_profile(profile: Profile, path: Path | None = None) -> bool:
    """Atomically persist the profile. Returns False on I/O failure."""
    path = Path(path) if path is not None else default_profile_path()
    data = {
        "high_score": int(profile.high_score),
        "stars": int(profile.stars),
        "highest_level": int(profile.highest_level),
        "upgrades": {key: int(value) for key, value in profile.upgrades.items()},
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        return False
    return True
