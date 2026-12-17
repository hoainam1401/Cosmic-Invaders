"""Persistent player profile and hangar upgrade purchasing."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import settings as s


def default_upgrades() -> dict[str, int]:
    return {key: 0 for key in s.UPGRADE_ORDER}


@dataclass
class Profile:
    high_score: int = 0
    stars: int = 0
    highest_level: int = 1
    upgrades: dict[str, int] = field(default_factory=default_upgrades)

    def __post_init__(self) -> None:
        normalized = default_upgrades()
        for key, value in self.upgrades.items():
            if key in normalized and isinstance(value, int) and value > 0:
                normalized[key] = min(value, s.UPGRADES[key].max_level)
        self.upgrades = normalized
        self.high_score = max(0, self.high_score)
        self.stars = max(0, self.stars)
        self.highest_level = max(1, self.highest_level)


def can_buy_upgrade(profile: Profile, key: str) -> bool:
    if key not in s.UPGRADES:
        return False
    level = profile.upgrades.get(key, 0)
    if level >= s.UPGRADES[key].max_level:
        return False
    return profile.stars >= s.upgrade_cost(key, level)


def buy_upgrade(profile: Profile, key: str) -> bool:
    """Spend stars to buy one level of an upgrade; return True on success."""
    if not can_buy_upgrade(profile, key):
        return False
    level = profile.upgrades.get(key, 0)
    profile.stars -= s.upgrade_cost(key, level)
    profile.upgrades[key] = level + 1
    return True
