from cosmic_invaders import settings as s
from cosmic_invaders.profile import Profile, buy_upgrade, can_buy_upgrade, default_upgrades
from cosmic_invaders.waves import build_waves


def test_wave_layout_ends_with_boss_and_has_carrier():
    waves = build_waves(1)
    assert len(waves) == s.waves_for_level(1) + 1
    assert waves[-1].is_boss
    assert [spawn.kind for spawn in waves[-1].spawns] == ["boss"]
    kinds = {spawn.kind for wave in waves[:-1] for spawn in wave.spawns}
    assert {"scout", "interceptor", "carrier", "bomber"} <= kinds
    assert sum(
        1 for wave in waves[:-1] for spawn in wave.spawns if spawn.kind == "carrier"
    ) == 1


def test_wave_count_scales_and_is_deterministic():
    level_1 = build_waves(1)
    level_5 = build_waves(5)
    assert len(level_5) == s.waves_for_level(5) + 1
    assert len(level_5) > len(level_1)
    assert build_waves(5) == level_5


def test_upgrade_cost_and_stats():
    assert s.upgrade_cost("weapon", 0) == s.UPGRADES["weapon"].base_cost
    assert s.upgrade_cost("weapon", 2) == s.UPGRADES["weapon"].base_cost * 3
    assert s.player_max_health({}) == s.PLAYER_HEALTH
    assert s.player_max_health({"hull": 2}) == s.PLAYER_HEALTH + 50
    assert s.player_laser_damage({}) == s.PLAYER_DAMAGE_BASE
    assert s.player_laser_damage({"weapon": 3}) > s.player_laser_damage({})
    assert s.player_shield_duration({"shield": 1}) > s.player_shield_duration({})
    assert s.player_starting_bombs({"bombs": 2}) == s.PLAYER_BOMBS_BASE + 2
    assert s.player_magnet_radius({"magnet": 1}) > s.player_magnet_radius({})


def test_enemy_and_boss_scaling():
    assert s.enemy_health(10, 1) == 10
    assert s.enemy_health(10, 5) > s.enemy_health(10, 1)
    assert s.enemy_speed_multiplier(1) == 1.0
    assert s.enemy_speed_multiplier(100) == s.ENEMY_MAX_SPEED_MULT
    assert s.enemy_fire_rate(0.25, 1) == 0.25
    assert s.enemy_fire_rate(0.25, 100) == 0.25 * s.ENEMY_MAX_FIRE_RATE_MULT
    assert s.boss_health(1) == s.BOSS_BASE_HEALTH
    assert s.boss_health(3) > s.boss_health(1)
    assert s.boss_speed(100) == s.BOSS_MAX_SPEED
    assert s.boss_shoot_cooldown(2) < s.boss_shoot_cooldown(1)
    assert s.boss_shoot_cooldown(100) == s.BOSS_MIN_SHOOT_COOLDOWN
    assert s.boss_bullet_speed(2) > s.boss_bullet_speed(1)
    assert s.boss_bullet_speed(100) == s.BOSS_MAX_BULLET_SPEED
    assert s.boss_skills(1) == ("fan", "aimed")
    assert "spiral" in s.boss_skills(2)
    assert "ring" in s.boss_skills(3)
    assert "crossfire" in s.boss_skills(4)
    assert "summon" in s.boss_skills(5)
    assert s.level_clear_bonus(1) == s.LEVEL_CLEAR_BONUS_BASE
    assert s.level_clear_bonus(2) > s.level_clear_bonus(1)


def test_profile_defaults_and_normalization():
    profile = Profile()
    assert profile.upgrades == default_upgrades()
    normalized = Profile(
        high_score=-10,
        stars=-5,
        highest_level=0,
        upgrades={"weapon": 99, "unknown": 4},
    )
    assert normalized.high_score == 0
    assert normalized.stars == 0
    assert normalized.highest_level == 1
    assert normalized.upgrades["weapon"] == s.UPGRADES["weapon"].max_level
    assert "unknown" not in normalized.upgrades


def test_buy_upgrade_spends_stars_and_respects_max_level():
    profile = Profile(stars=100)
    assert can_buy_upgrade(profile, "weapon")
    assert buy_upgrade(profile, "weapon")
    cost = s.upgrade_cost("weapon", 0)
    assert profile.upgrades["weapon"] == 1
    assert profile.stars == 100 - cost
    assert not buy_upgrade(profile, "unknown")

    rich = Profile(stars=100000)
    for _ in range(s.UPGRADES["magnet"].max_level):
        assert buy_upgrade(rich, "magnet")
    assert not buy_upgrade(rich, "magnet")
