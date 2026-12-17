"""Game configuration and tunable constants."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = PACKAGE_DIR / "images"
SOUNDS_DIR = PACKAGE_DIR / "sounds"
FONTS_DIR = PACKAGE_DIR / "fonts"

WIDTH = 800
HEIGHT = 800
FPS = 60

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
TEXT_PINK = (243, 139, 168)
TEXT_LIGHT = (242, 205, 205)
TEXT_GREEN = (166, 227, 161)
TEXT_BLUE = (183, 189, 248)
TEXT_GOLD = (255, 214, 102)
HEALTH_BACK = (70, 40, 40)
HEALTH_FRONT = (120, 230, 140)
BOSS_HEALTH_FRONT = (240, 90, 110)
SHIELD_COLOR = (137, 220, 235)

# Player
PLAYER_START_Y = 660
PLAYER_HEALTH = 100
PLAYER_SPEED = 330.0
PLAYER_COOLDOWN = 0.20
PLAYER_LASER_SPEED = 620.0
PLAYER_BOTTOM_MARGIN = 20
WEAPON_MAX_LEVEL = 5
WEAPON_PATTERNS: dict[int, tuple[tuple[float, float], ...]] = {
    1: ((0.25, 0.0), (0.75, 0.0)),
    2: ((0.15, 0.0), (0.5, 0.0), (0.85, 0.0)),
    3: ((0.2, -8.0), (0.5, 0.0), (0.8, 8.0)),
    4: ((0.15, -14.0), (0.38, -4.5), (0.62, 4.5), (0.85, 14.0)),
    5: ((0.1, -22.0), (0.3, -11.0), (0.5, 0.0), (0.7, 11.0), (0.9, 22.0)),
}
PLAYER_BOMBS_BASE = 2
PLAYER_BOMBS_MAX = 5
PLAYER_SHIELD_DURATION_BASE = 5.0
PLAYER_SHIELD_DURATION_PER_LEVEL = 1.5
PLAYER_MAGNET_RADIUS_BASE = 70.0
PLAYER_MAGNET_RADIUS_PER_LEVEL = 35.0
PLAYER_DAMAGE_BASE = 10
PLAYER_DAMAGE_PER_WEAPON_UPGRADE = 3
PLAYER_HEALTH_PER_HULL_UPGRADE = 25

# Special laser (Space)
SPECIAL_LASER_DURATION = 1.8
SPECIAL_LASER_COOLDOWN = 9.0
SPECIAL_LASER_DPS = 140.0
SPECIAL_LASER_WIDTH = 36

# Damage
ENEMY_LASER_DAMAGE = 10
ENEMY_COLLISION_DAMAGE = 20
BOMB_DAMAGE = 120

# Enemies
ENEMY_SCALE = 0.3
EXPLOSION_SCALE = 0.5
ENEMY_BULLET_SPEED = 250.0
ENEMY_HEALTH_GROWTH = 0.15
ENEMY_SPEED_GROWTH = 0.06
ENEMY_MAX_SPEED_MULT = 1.8
ENEMY_FIRE_RATE_GROWTH = 0.07
ENEMY_MAX_FIRE_RATE_MULT = 2.0
ENEMY_SHOOT_COOLDOWN = 0.6
ENEMY_SCREEN_MARGIN = 60
OFF_SCREEN_MARGIN = 40
WAVE_DELAY = 0.7


@dataclass(frozen=True)
class EnemySpec:
    kind: str
    score: int
    health: int
    speed: float
    image_key: str
    explosion_key: str
    fire_rate: float
    movement: str
    star_drops: int
    star_value: int
    sine_amp: float = 0.0
    sine_freq: float = 0.0


ENEMY_SPECS: dict[str, EnemySpec] = {
    "scout": EnemySpec(
        "scout", 20, 10, 120.0, "enemy_blue", "explosion_blue", 0.25, "straight", 1, 5
    ),
    "interceptor": EnemySpec(
        "interceptor",
        40,
        15,
        140.0,
        "enemy_purple",
        "explosion_purple",
        0.30,
        "sine",
        2,
        5,
        sine_amp=70.0,
        sine_freq=2.2,
    ),
    "bomber": EnemySpec(
        "bomber", 80, 45, 80.0, "enemy_green", "explosion_green", 0.25, "straight", 3, 5
    ),
}

# Carrier (special power-up enemy)
CARRIER_SCORE = 60
CARRIER_HEALTH = 40
CARRIER_SPEED = 150.0
CARRIER_STAR_DROPS = 1
CARRIER_STAR_VALUE = 25

# Boss
BOSS_SCALE = ENEMY_SCALE * 2.5
BOSS_Y = 90
BOSS_ENTRY_SPEED = 120.0
BOSS_BASE_HEALTH = 360
BOSS_HEALTH_PER_LEVEL = 160
BOSS_SCORE = 500
BOSS_SPEED = 110.0
BOSS_SPEED_PER_LEVEL = 9.0
BOSS_MAX_SPEED = 260.0
BOSS_BASE_SHOOT_COOLDOWN = 0.95
BOSS_SHOOT_COOLDOWN_PER_LEVEL = 0.05
BOSS_MIN_SHOOT_COOLDOWN = 0.35
BOSS_BULLET_SPEED = 260.0
BOSS_BULLET_SPEED_GROWTH = 0.04
BOSS_MAX_BULLET_SPEED = 430.0
BOSS_ENRAGE_HEALTH_FRACTION = 0.5
BOSS_ENRAGE_COOLDOWN_MULT = 0.65
BOSS_ENRAGE_SPEED_MULT = 1.25
BOSS_ENRAGE_BULLET_SPEED_MULT = 1.15
BOSS_FAN_BASE_COUNT = 5
BOSS_SPIRAL_BASE_ARMS = 3
BOSS_RING_BASE_COUNT = 12
BOSS_CROSSFIRE_LEVEL = 4
BOSS_SUMMON_LEVEL = 5
BOSS_STAR_DROPS = 15
BOSS_STAR_VALUE = 10

# Power-ups
POWERUP_TYPES = ("weapon", "shield", "bomb", "health")
POWERUP_SIZE = 34
POWERUP_DROP_CHANCE = 0.05
POWERUP_FALL_SPEED = 130.0
POWERUP_HEAL_AMOUNT = 30
POWERUP_COLORS = {
    "weapon": (255, 165, 0),
    "shield": (110, 200, 255),
    "bomb": (255, 90, 90),
    "health": (110, 220, 120),
}
POWERUP_LABELS = {
    "weapon": "W",
    "shield": "S",
    "bomb": "B",
    "health": "+",
}

# Stars (soft currency) and background
STAR_SIZE = 14
STAR_FALL_SPEED = 80.0
STAR_MAGNET_SPEED = 520.0
STAR_COLLECT_RADIUS = 18.0
STAR_LAYER_SPEEDS = (25.0, 60.0, 115.0)

# Effects / flow
EXPLOSION_DURATION = 0.33
LEVEL_CLEAR_BONUS_BASE = 50
LEVEL_CLEAR_BONUS_PER_LEVEL = 25
LEVEL_COMPLETE_DELAY = 1.2
FLASH_DURATION = 0.15


@dataclass(frozen=True)
class UpgradeSpec:
    key: str
    label: str
    max_level: int
    base_cost: int


UPGRADE_ORDER = ("weapon", "hull", "shield", "bombs", "magnet")
UPGRADES: dict[str, UpgradeSpec] = {
    "weapon": UpgradeSpec("weapon", "Weapon Damage", 5, 40),
    "hull": UpgradeSpec("hull", "Hull", 5, 35),
    "shield": UpgradeSpec("shield", "Shield", 3, 35),
    "bombs": UpgradeSpec("bombs", "Bomb Stock", 3, 30),
    "magnet": UpgradeSpec("magnet", "Star Magnet", 3, 25),
}


def upgrade_cost(key: str, current_level: int) -> int:
    return UPGRADES[key].base_cost * (current_level + 1)


def player_max_health(upgrades: dict[str, int]) -> int:
    return PLAYER_HEALTH + PLAYER_HEALTH_PER_HULL_UPGRADE * upgrades.get("hull", 0)


def player_laser_damage(upgrades: dict[str, int]) -> int:
    return PLAYER_DAMAGE_BASE + PLAYER_DAMAGE_PER_WEAPON_UPGRADE * upgrades.get("weapon", 0)


def player_shield_duration(upgrades: dict[str, int]) -> float:
    return PLAYER_SHIELD_DURATION_BASE + PLAYER_SHIELD_DURATION_PER_LEVEL * upgrades.get(
        "shield", 0
    )


def player_starting_bombs(upgrades: dict[str, int]) -> int:
    return PLAYER_BOMBS_BASE + upgrades.get("bombs", 0)


def player_magnet_radius(upgrades: dict[str, int]) -> float:
    return PLAYER_MAGNET_RADIUS_BASE + PLAYER_MAGNET_RADIUS_PER_LEVEL * upgrades.get(
        "magnet", 0
    )


def enemy_health(base_health: int, level: int) -> int:
    return max(1, round(base_health * (1 + ENEMY_HEALTH_GROWTH * max(0, level - 1))))


def enemy_speed_multiplier(level: int) -> float:
    return min(1 + ENEMY_SPEED_GROWTH * max(0, level - 1), ENEMY_MAX_SPEED_MULT)


def enemy_fire_rate(base_rate: float, level: int) -> float:
    return min(
        base_rate * (1 + ENEMY_FIRE_RATE_GROWTH * max(0, level - 1)),
        base_rate * ENEMY_MAX_FIRE_RATE_MULT,
    )


def boss_health(level: int) -> int:
    return BOSS_BASE_HEALTH + BOSS_HEALTH_PER_LEVEL * max(0, level - 1)


def boss_speed(level: int) -> float:
    return min(
        BOSS_SPEED + BOSS_SPEED_PER_LEVEL * max(0, level - 1),
        BOSS_MAX_SPEED,
    )


def boss_shoot_cooldown(level: int) -> float:
    return max(
        BOSS_MIN_SHOOT_COOLDOWN,
        BOSS_BASE_SHOOT_COOLDOWN - BOSS_SHOOT_COOLDOWN_PER_LEVEL * max(0, level - 1),
    )


def boss_bullet_speed(level: int) -> float:
    return min(
        BOSS_BULLET_SPEED * (1 + BOSS_BULLET_SPEED_GROWTH * max(0, level - 1)),
        BOSS_MAX_BULLET_SPEED,
    )


def boss_skills(level: int) -> tuple[str, ...]:
    """Attack skills available to a boss at a given level."""
    skills = ["fan", "aimed"]
    if level >= 2:
        skills.append("spiral")
    if level >= 3:
        skills.append("ring")
    if level >= BOSS_CROSSFIRE_LEVEL:
        skills.append("crossfire")
    if level >= BOSS_SUMMON_LEVEL:
        skills.append("summon")
    return tuple(skills)


def level_clear_bonus(level: int) -> int:
    return LEVEL_CLEAR_BONUS_BASE + LEVEL_CLEAR_BONUS_PER_LEVEL * max(0, level - 1)


def waves_for_level(level: int) -> int:
    """Regular waves before the boss wave."""
    return min(4 + max(0, level - 1) // 2, 6)
