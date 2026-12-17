import math

import pygame
import pytest

from cosmic_invaders import settings as s
from cosmic_invaders.entities import (
    Boss,
    Carrier,
    Enemy,
    Explosion,
    Laser,
    Player,
    Ship,
    Star,
    collide,
)


class Target:
    def __init__(self, x, y, surface):
        self.x = x
        self.y = y
        self.mask = pygame.mask.from_surface(surface)
        self.health = 100
        self.alive = True

    def take_damage(self, amount):
        self.health = max(0, self.health - amount)
        self.alive = self.health > 0
        return self.alive


def solid_surface(width=20, height=20):
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    surface.fill((255, 255, 255, 255))
    return surface


def centered_laser(target, laser_img):
    x = target.x + (target.get_width() - laser_img.get_width()) / 2
    y = target.y + (target.get_height() - laser_img.get_height()) / 2
    return Laser(x, y, laser_img)


def test_mask_collision_detects_overlap_and_gap():
    surface = solid_surface()
    a = Target(10, 10, surface)
    b = Target(20, 15, surface)
    c = Target(100, 100, surface)
    assert collide(a, b) is True
    assert collide(a, c) is False


def test_laser_velocity_and_offscreen_detection():
    laser = Laser(100, 100, solid_surface(4, 4), vx=20, vy=-100)
    laser.update(1.0)
    assert laser.x == pytest.approx(120)
    assert laser.y == pytest.approx(0)
    assert not laser.off_screen()
    laser.update(1.0)
    assert laser.off_screen()


def test_explosion_completes_based_on_time_not_draw_calls():
    explosion = Explosion(0, 0, solid_surface(), duration=1.0)
    explosion.update(0.6)
    assert not explosion.is_complete()
    explosion.update(0.5)
    assert explosion.is_complete()


def test_player_stats_scale_with_upgrades(assets):
    base = Player(100, 100, assets)
    upgraded = Player(
        100,
        100,
        assets,
        upgrades={"weapon": 2, "hull": 2, "shield": 1, "bombs": 1, "magnet": 2},
    )
    assert upgraded.max_health == base.max_health + 2 * s.PLAYER_HEALTH_PER_HULL_UPGRADE
    assert upgraded.health == upgraded.max_health
    assert upgraded.laser_damage > base.laser_damage
    assert upgraded.bombs == base.bombs + 1
    assert upgraded.shield_duration > base.shield_duration
    assert upgraded.magnet_radius > base.magnet_radius


@pytest.mark.parametrize(
    ("level", "expected_count"),
    [(1, 2), (2, 3), (3, 3), (4, 4), (5, 5)],
)
def test_weapon_patterns_spawn_expected_laser_count(assets, level, expected_count):
    player = Player(100, 100, assets)
    player.weapon_level = level
    assert player.shoot() is True
    assert len(player.lasers) == expected_count
    assert all(laser.vy < 0 for laser in player.lasers)


def test_spread_shots_angle_outward_and_weapon_caps(assets):
    player = Player(100, 100, assets)
    player.weapon_level = 3
    player.shoot()
    assert player.lasers[0].vx < 0
    assert player.lasers[-1].vx > 0
    player.lasers.clear()
    player.cooldown = 0
    for _ in range(10):
        player.apply_powerup("weapon")
    assert player.weapon_level == s.WEAPON_MAX_LEVEL


def test_player_shoot_respects_cooldown(assets):
    player = Player(100, 100, assets)
    assert player.shoot() is True
    assert player.shoot() is False
    player.update_cooldown(s.PLAYER_COOLDOWN)
    assert player.shoot() is True


def test_shield_blocks_damage_until_it_expires(assets):
    player = Player(100, 100, assets)
    player.apply_powerup("shield")
    assert player.shield_timer == player.shield_duration
    assert player.take_damage(50) is True
    assert player.health == player.max_health
    player.update_timers(player.shield_duration + 0.1)
    assert player.shield_timer == 0
    player.take_damage(50)
    assert player.health == player.max_health - 50


def test_health_and_bomb_powerups(assets):
    player = Player(100, 100, assets)
    player.take_damage(player.max_health - 10)
    player.apply_powerup("health")
    assert player.health == min(player.max_health, 10 + s.POWERUP_HEAL_AMOUNT)
    start_bombs = player.bombs
    player.apply_powerup("bomb")
    assert player.bombs == min(s.PLAYER_BOMBS_MAX, start_bombs + 1)
    player.bombs = 1
    assert player.use_bomb() is True
    assert player.bombs == 0
    assert player.use_bomb() is False


def test_unknown_powerup_raises(assets):
    player = Player(100, 100, assets)
    with pytest.raises(ValueError):
        player.apply_powerup("unknown")


def test_single_laser_hits_at_most_one_enemy(assets):
    player = Player(100, 100, assets)
    enemies = [Enemy(100, 100, "scout", assets), Enemy(100, 100, "scout", assets)]
    player.lasers = [centered_laser(enemies[0], assets.images["laser"])]
    hits = player.update_lasers(0.0, enemies)
    assert hits == [enemies[0]]
    assert player.lasers == []


def test_two_lasers_hit_two_enemies_in_same_frame(assets):
    player = Player(100, 100, assets)
    enemies = [Enemy(100, 100, "scout", assets), Enemy(300, 100, "interceptor", assets)]
    player.lasers = [
        centered_laser(enemies[0], assets.images["laser"]),
        centered_laser(enemies[1], assets.images["laser"]),
    ]
    hits = player.update_lasers(0.0, enemies)
    assert {id(enemy) for enemy in hits} == {id(enemies[0]), id(enemies[1])}
    assert player.lasers == []


def test_enemy_specs_and_scaling(assets):
    scout = Enemy(100, 100, "scout", assets, level=1)
    assert scout.score_value == s.ENEMY_SPECS["scout"].score
    assert scout.star_drops == s.ENEMY_SPECS["scout"].star_drops
    stronger = Enemy(100, 100, "scout", assets, level=5)
    assert stronger.max_health > scout.max_health
    assert stronger.speed > scout.speed


def test_enemy_movement_and_shooting_patterns(assets):
    scout = Enemy(100, 100, "scout", assets)
    y_before = scout.y
    scout.update(0.5)
    assert scout.y > y_before
    assert scout.shoot(400, 600) is True
    assert len(scout.lasers) == 1
    assert scout.lasers[0].vx == pytest.approx(0)
    assert scout.lasers[0].vy > 0
    assert scout.shoot(400, 600) is False

    interceptor = Enemy(300, 100, "interceptor", assets)
    y_before_sine = interceptor.y
    interceptor.update(0.2)
    assert interceptor.y > y_before_sine
    assert interceptor.x != interceptor.base_x
    assert interceptor.shoot(400, 600) is True
    assert len(interceptor.lasers) == 1
    assert interceptor.lasers[0].vx > 0
    assert interceptor.lasers[0].vy > 0

    bomber = Enemy(300, 100, "bomber", assets)
    assert bomber.shoot(400, 600) is True
    assert len(bomber.lasers) == 3
    assert math.isclose(sum(laser.vx for laser in bomber.lasers), 0, abs_tol=1e-6)


def test_carrier_crosses_screen(assets):
    carrier = Carrier(-80, 150, assets)
    assert carrier.direction == 1
    carrier.update(1.0)
    assert carrier.x > -80
    assert not carrier.is_off_screen()
    carrier.x = s.WIDTH + 30
    assert carrier.is_off_screen()
    assert carrier.shoot(0, 0) is False


def test_boss_entry_volleys_and_health(assets):
    boss = Boss(100, -150, 3, assets)
    assert boss.health == s.boss_health(3)
    assert boss.shoot(400, 600) is False
    boss.update(10.0)
    assert not boss.entering
    assert boss.y == pytest.approx(s.BOSS_Y)
    assert boss.shoot(400, 600) is True
    assert len(boss.lasers) == 6
    assert all(laser.vy > 0 for laser in boss.lasers)
    boss.lasers.clear()
    boss.update_cooldown(10.0)
    assert boss.shoot(400, 600) is True
    assert len(boss.lasers) == 5


def test_boss_skills_unlock_by_level(assets):
    level_1 = Boss(100, 100, 1, assets)
    assert level_1.skills == ("fan", "aimed")
    level_1.entering = False
    assert level_1.shoot(400, 600) is True
    assert len(level_1.lasers) == s.BOSS_FAN_BASE_COUNT
    level_1.lasers.clear()
    level_1.update_cooldown(10.0)
    assert level_1.shoot(400, 600) is True
    assert len(level_1.lasers) == 3

    level_2 = Boss(100, 100, 2, assets)
    assert "spiral" in level_2.skills
    level_2.entering = False
    level_2.skill_index = level_2.skills.index("spiral")
    assert level_2.shoot(400, 600) is True
    assert len(level_2.lasers) == s.BOSS_SPIRAL_BASE_ARMS

    level_3 = Boss(100, 100, 3, assets)
    assert "ring" in level_3.skills
    level_3.entering = False
    level_3.skill_index = level_3.skills.index("ring")
    assert level_3.shoot(400, 600) is True
    expected_ring = s.BOSS_RING_BASE_COUNT + (3 - 1) // 2
    assert len(level_3.lasers) == expected_ring

    level_4 = Boss(100, 100, 4, assets)
    assert "crossfire" in level_4.skills
    level_4.entering = False
    level_4.skill_index = level_4.skills.index("crossfire")
    assert level_4.shoot(400, 600) is True
    assert len(level_4.lasers) == 6

    level_5 = Boss(100, 100, 5, assets)
    assert "summon" in level_5.skills
    level_5.entering = False
    level_5.skill_index = level_5.skills.index("summon")
    assert level_5.shoot(400, 600) is True
    assert level_5.lasers == []
    assert len(level_5.pending_summons) == 2
    assert level_5.last_skill == "summon"


def test_boss_enrages_at_half_health(assets):
    boss = Boss(100, 100, 1, assets)
    boss.entering = False
    original_cooldown = boss.cooldown_duration
    original_speed = boss.speed
    original_bullet_speed = boss.bullet_speed
    boss.take_damage(boss.max_health // 2)
    assert boss.alive
    assert boss.enraged
    assert boss.cooldown_duration == pytest.approx(
        original_cooldown * s.BOSS_ENRAGE_COOLDOWN_MULT
    )
    assert boss.speed == pytest.approx(original_speed * s.BOSS_ENRAGE_SPEED_MULT)
    assert boss.bullet_speed > original_bullet_speed
    assert boss.shoot(400, 600) is True
    assert len(boss.lasers) == s.BOSS_FAN_BASE_COUNT + 2


def test_star_moves_with_magnet_and_falls_otherwise(assets):
    player = Player(300, 600, assets)
    img = assets.star_surface()
    star = Star(player.center[0] - 10, player.center[1] - 100, 5, img)
    start_distance = star.distance_to(player)
    assert start_distance > s.STAR_COLLECT_RADIUS
    assert start_distance < player.magnet_radius + 150
    star.update(0.05, player, player.magnet_radius)
    assert star.y > player.center[1] - 100

    player.magnet_radius = 500
    before = star.distance_to(player)
    star.update(0.05, player, player.magnet_radius)
    assert star.distance_to(player) < before


def test_ship_take_damage_marks_dead():
    ship = Ship(0, 0, 10, solid_surface())
    assert ship.take_damage(5) is True
    assert ship.health == 5
    assert ship.take_damage(5) is False
    assert not ship.alive
