import random

from cosmic_invaders import settings as s
from cosmic_invaders.entities import Boss, Carrier, Enemy, Laser, Star
from cosmic_invaders.events import EventType
from cosmic_invaders.waves import build_waves
from cosmic_invaders.world import GameWorld, PlayerInput


def centered_laser(target, laser_img):
    x = target.x + (target.get_width() - laser_img.get_width()) / 2
    y = target.y + (target.get_height() - laser_img.get_height()) / 2
    return Laser(x, y, laser_img)


def centered_powerup(world, kind):
    powerup = world.spawn_powerup(0, 0, kind)
    img = world.assets.powerup_surface(kind)
    powerup.x = world.player.center[0] - img.get_width() / 2
    powerup.y = world.player.center[1] - img.get_height() / 2
    return powerup


def test_initial_wave_and_player_upgrades(world, assets):
    assert world.level == 1
    assert len(world.enemies) == len(build_waves(1)[0].spawns)
    assert world.score == 0
    assert world.stars_collected == 0
    assert not world.game_over
    upgraded = GameWorld(
        assets,
        level=2,
        upgrades={"hull": 1, "weapon": 1},
        rng=random.Random(0),
    )
    assert upgraded.level == 2
    assert upgraded.player.max_health > world.player.max_health
    assert upgraded.player.laser_damage > world.player.laser_damage


def test_destroying_enemy_scores_spawns_stars_and_explosion(world, assets):
    target = Enemy(200, 200, "scout", assets)
    bystander = Enemy(600, 200, "bomber", assets)
    world.enemies = [target, bystander]
    world.player.lasers = [centered_laser(target, assets.images["laser"])]
    world.update(0.0, PlayerInput())
    assert target not in world.enemies
    assert bystander in world.enemies
    assert world.score == s.ENEMY_SPECS["scout"].score
    assert len(world.explosions) == 1
    assert len(world.stars) == s.ENEMY_SPECS["scout"].star_drops
    assert world.stars[0].value == s.ENEMY_SPECS["scout"].star_value
    assert EventType.ENEMY_KILLED in {event.type for event in world.drain_events()}


def test_boss_requires_multiple_hits_and_drops_stars(world, assets):
    boss = Boss(100, 100, 1, assets)
    companion = Enemy(600, 200, "scout", assets)
    world.enemies = [boss, companion]
    world._wave_index = 1
    world.player.lasers = [centered_laser(boss, assets.images["laser"])]
    world.update(0.0, PlayerInput())
    assert boss.alive
    assert boss.health == boss.max_health - world.player.laser_damage
    boss.health = world.player.laser_damage
    world.player.lasers = [centered_laser(boss, assets.images["laser"])]
    world.update(0.0, PlayerInput())
    assert boss not in world.enemies
    assert world.score == s.BOSS_SCORE
    assert len(world.stars) == s.BOSS_STAR_DROPS
    assert EventType.BOSS_KILLED in {event.type for event in world.drain_events()}


def test_carrier_drop_powerup_and_stars(world, assets):
    carrier = Carrier(200, 200, assets)
    carrier.health = world.player.laser_damage
    world.enemies = [carrier, Enemy(600, 200, "scout", assets)]
    world.player.lasers = [centered_laser(carrier, assets.images["laser"])]
    world.update(0.0, PlayerInput())
    assert carrier not in world.enemies
    assert world.score == s.CARRIER_SCORE
    assert len(world.powerups) == 1
    assert len(world.stars) == s.CARRIER_STAR_DROPS
    assert EventType.CARRIER_KILLED in {event.type for event in world.drain_events()}


def test_wave_advances_after_delay(assets):
    world = GameWorld(assets, rng=random.Random(0))
    world.enemies = []
    for _ in range(20):
        world.update(0.05, PlayerInput())
        if world.enemies:
            break
    assert world.enemies
    assert world.level == 1
    assert len(world.enemies) == len(build_waves(1)[1].spawns)


def test_boss_wave_spawns_after_final_wave_delay(assets):
    world = GameWorld(assets, rng=random.Random(0))
    world._wave_index = len(world._waves) - 1
    world.enemies = []
    for _ in range(20):
        world.update(0.05, PlayerInput())
        if world.enemies:
            break
    assert len(world.enemies) == 1
    assert isinstance(world.enemies[0], Boss)
    assert world.enemies[0].health == s.boss_health(1)
    assert EventType.BOSS_ENTER in {event.type for event in world.drain_events()}


def test_level_completes_and_collects_remaining_stars(world):
    world.enemies = []
    world._wave_index = len(world._waves)
    world.spawn_stars(400, 400, 1, 7)
    world.spawn_powerup(400, 400, "shield")
    for _ in range(40):
        world.update(0.05, PlayerInput())
        if world.level_complete:
            break
    assert world.level_complete
    assert world.stars_collected >= 7
    assert world.stars == []
    assert world.powerups == []
    assert EventType.LEVEL_COMPLETE in {event.type for event in world.drain_events()}


def test_enemy_offscreen_removes_it_without_penalty(world, assets):
    world.enemies = [Enemy(200, s.HEIGHT + 1, "scout", assets)]
    world.update(0.0, PlayerInput())
    assert world.enemies == []
    assert world.player.health == world.player.max_health
    assert not world.game_over


def test_bomb_clears_bullets_and_damages_enemies(world, assets):
    enemy = Enemy(200, 200, "scout", assets)
    bomber = Enemy(600, 200, "bomber", assets)
    enemy.lasers = [Laser(100, 100, assets.images["enemy_laser"], 0, 100)]
    world.enemies = [enemy, bomber]
    world.player.bombs = 2
    world.update(0.0, PlayerInput(bomb=True))
    assert world.player.bombs == 1
    assert all(not e.lasers for e in world.enemies)
    assert enemy not in world.enemies
    assert bomber not in world.enemies
    assert world.score == (
        s.ENEMY_SPECS["scout"].score + s.ENEMY_SPECS["bomber"].score
    )
    assert EventType.BOMB_USED in {event.type for event in world.drain_events()}


def test_bomb_without_stock_does_nothing(world):
    world.player.bombs = 0
    world.update(0.0, PlayerInput(bomb=True))
    assert world.player.bombs == 0
    assert EventType.BOMB_USED not in {event.type for event in world.drain_events()}


def test_auto_fire_without_shoot_input(world, assets):
    world.enemies = [Enemy(600, 200, "scout", assets)]
    world.update(0.01, PlayerInput())
    assert world.player.lasers
    assert EventType.PLAYER_SHOOT in {event.type for event in world.drain_events()}


def test_special_laser_pierces_aligned_enemies_and_has_cooldown(world, assets):
    player = world.player
    beam_center = player.center[0]
    first = Enemy(beam_center - 20, 200, "scout", assets)
    second = Enemy(beam_center - 20, 300, "scout", assets)
    outside = Enemy(beam_center + 220, 200, "scout", assets)
    world.enemies = [first, second, outside]
    world.update(0.1, PlayerInput(special=True))
    assert first not in world.enemies
    assert second not in world.enemies
    assert outside in world.enemies and outside.alive
    assert player.special_active_timer == s.SPECIAL_LASER_DURATION
    assert player.special_cooldown == s.SPECIAL_LASER_COOLDOWN
    assert not player.special_ready
    assert EventType.SPECIAL_LASER in {event.type for event in world.drain_events()}

    world.update(0.1, PlayerInput(special=True))
    assert player.special_cooldown < s.SPECIAL_LASER_COOLDOWN
    assert not player.special_ready
    player.special_active_timer = 0.0
    player.special_cooldown = 0.0
    world.update(0.1, PlayerInput(special=True))
    assert player.special_active_timer > 0


def test_special_laser_damages_boss(world, assets):
    boss = Boss(world.player.center[0] - 60, 200, 1, assets)
    boss.entering = False
    world.enemies = [boss]
    health_before = boss.health
    world.update(0.1, PlayerInput(special=True))
    assert boss.health < health_before


def test_boss_summon_skill_spawns_minions(world, assets):
    boss = Boss(300, s.BOSS_Y, 5, assets)
    boss.entering = False
    boss.skill_index = boss.skills.index("summon")
    world.enemies = [boss]
    world.update(0.01, PlayerInput())
    assert len(world.enemies) == 3
    assert sum(isinstance(enemy, Enemy) for enemy in world.enemies) == 2
    assert EventType.BOSS_SUMMON in {event.type for event in world.drain_events()}


def test_powerup_pickup_applies_effect_and_removes_item(world):
    world.enemies = [Enemy(600, 200, "scout", world.assets)]
    powerup = centered_powerup(world, "shield")
    world.update(0.0, PlayerInput())
    assert world.player.shield_timer == world.player.shield_duration
    assert powerup not in world.powerups
    events = world.drain_events()
    assert any(
        event.type == EventType.POWERUP_COLLECTED and event.payload == "shield"
        for event in events
    )


def test_weapon_powerup_raises_weapon_level(world):
    world.enemies = [Enemy(600, 200, "scout", world.assets)]
    centered_powerup(world, "weapon")
    world.update(0.0, PlayerInput())
    assert world.player.weapon_level == 2


def test_star_pickup_and_magnet(world):
    img = world.assets.star_surface()
    star = Star(world.player.center[0] - 7, world.player.center[1] - 7, 15, img)
    world.stars = [star]
    world.enemies = [Enemy(600, 200, "scout", world.assets)]
    world.update(0.0, PlayerInput())
    assert world.stars_collected == 15
    assert world.stars == []

    half = img.get_width() / 2
    far_star = Star(
        world.player.center[0] + world.player.magnet_radius - 5 - half,
        world.player.center[1] - half,
        5,
        img,
    )
    world.stars = [far_star]
    before = far_star.distance_to(world.player)
    world.update(0.05, PlayerInput())
    assert far_star.distance_to(world.player) < before


def test_player_collision_damages_and_can_be_shielded(world, assets):
    world.player.apply_powerup("shield")
    enemy = Enemy(world.player.x, world.player.y, "scout", assets)
    world.enemies = [enemy, Enemy(600, 200, "bomber", assets)]
    world.update(0.0, PlayerInput())
    assert world.player.health == world.player.max_health
    assert enemy not in world.enemies

    world.player.shield_timer = 0.0
    enemy2 = Enemy(world.player.x, world.player.y, "scout", assets)
    world.enemies = [enemy2, Enemy(600, 200, "bomber", assets)]
    health_before = world.player.health
    world.update(0.0, PlayerInput())
    assert world.player.health == health_before - s.ENEMY_COLLISION_DAMAGE


def test_enemy_laser_hits_player_and_emits_event(world, assets):
    from cosmic_invaders.entities import collide

    enemy = Enemy(200, 200, "scout", assets)
    world.enemies = [enemy]
    laser = Laser(0, 0, assets.images["enemy_laser"])
    laser.x = world.player.center[0] - laser.img.get_width() / 2
    laser.y = world.player.center[1] - laser.img.get_height() / 2
    enemy.lasers = [laser]
    world.update(0.0, PlayerInput())
    assert collide(laser, world.player) or laser not in enemy.lasers
    assert world.player.health < world.player.max_health
    assert EventType.PLAYER_HIT in {event.type for event in world.drain_events()}


def test_game_over_when_health_reaches_zero(world):
    world.player.health = 0
    world.update(0.0, PlayerInput())
    assert world.game_over
    assert EventType.GAME_OVER in {event.type for event in world.drain_events()}
    elapsed = world.elapsed
    world.update(1.0, PlayerInput())
    assert world.elapsed == elapsed
