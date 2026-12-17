import random

import pygame

from cosmic_invaders import settings as s
from cosmic_invaders.entities import Boss, Enemy
from cosmic_invaders.game import AppState, Game, fit_rect, hangar_layout
from cosmic_invaders.profile import Profile
from cosmic_invaders.storage import load_profile, save_profile


def make_game(assets, tmp_path, profile=None):
    path = tmp_path / "profile.json"
    if profile is not None:
        save_profile(profile, path)
    return Game(
        screen=pygame.display.get_surface(),
        assets=assets,
        profile_path=path,
        rng=random.Random(1),
    )


def test_fit_rect_letterboxes_without_distortion():
    rect = fit_rect((800, 800), (1600, 900))
    assert rect == pygame.Rect(350, 0, 900, 900)
    assert fit_rect((800, 800), (800, 800)) == pygame.Rect(0, 0, 800, 800)


def test_hangar_layout_has_all_upgrades_and_launch_button():
    rows, launch_rect = hangar_layout()
    assert [key for key, _ in rows] == list(s.UPGRADE_ORDER)
    assert launch_rect.width > 0 and launch_rect.height > 0


def test_game_state_machine_pause_and_mute(assets, tmp_path):
    game = make_game(assets, tmp_path)
    assert game.state == AppState.MENU
    game.render()
    game.start_level(1)
    assert game.state == AppState.PLAYING
    assert game.world is not None
    game.render()
    game._handle_key(pygame.K_ESCAPE)
    assert game.state == AppState.PAUSED
    game.render()
    game._handle_key(pygame.K_p)
    assert game.state == AppState.PLAYING

    initial_mute = game.assets.muted
    game._handle_key(pygame.K_m)
    assert game.assets.muted is not initial_mute
    game._handle_key(pygame.K_m)
    assert game.assets.muted is initial_mute


def test_level_complete_awards_stars_opens_hangar_and_saves(assets, tmp_path):
    game = make_game(assets, tmp_path)
    game.start_level(1)
    world = game.world
    assert world is not None
    world.enemies = []
    world._wave_index = len(world._waves)
    world.stars_collected = 25
    for _ in range(60):
        game.update(0.05)
        if game.state == AppState.HANGAR:
            break
    assert game.state == AppState.HANGAR
    expected_bonus = s.level_clear_bonus(1)
    assert game.last_score == 0
    assert game.last_stars == 25
    assert game.last_bonus == expected_bonus
    assert game.profile.stars == 25 + expected_bonus
    assert game.profile.highest_level == 2
    saved = load_profile(tmp_path / "profile.json")
    assert saved.stars == game.profile.stars
    assert saved.highest_level == 2
    game.render()


def test_hangar_purchase_and_launch_next_mission(assets, tmp_path):
    profile = Profile(stars=500, highest_level=2)
    game = make_game(assets, tmp_path, profile=profile)
    game.start_level(1)
    world = game.world
    assert world is not None
    world.enemies = []
    world._wave_index = len(world._waves)
    world.stars_collected = 0
    for _ in range(60):
        game.update(0.05)
        if game.state == AppState.HANGAR:
            break
    assert game.state == AppState.HANGAR
    stars_before = game.profile.stars
    weapon_cost = s.upgrade_cost("weapon", 0)
    game._handle_key(pygame.K_1)
    assert game.profile.upgrades["weapon"] == 1
    assert game.profile.stars == stars_before - weapon_cost
    saved = load_profile(tmp_path / "profile.json")
    assert saved.upgrades["weapon"] == 1
    assert saved.stars == game.profile.stars
    game.render()

    game._handle_key(pygame.K_RETURN)
    assert game.state == AppState.PLAYING
    assert game.current_level == 2
    assert game.world is not None
    assert game.world.level == 2
    assert game.world.player.laser_damage > s.PLAYER_DAMAGE_BASE


def test_game_over_saves_profile_and_retry_restarts_level(assets, tmp_path):
    game = make_game(assets, tmp_path)
    game.start_level(1)
    world = game.world
    assert world is not None
    world.score = 330
    world.stars_collected = 40
    world.player.health = 0
    game.update(0.0)
    assert game.state == AppState.GAME_OVER
    assert game.profile.high_score == 330
    assert game.profile.stars == 40
    saved = load_profile(tmp_path / "profile.json")
    assert saved.high_score == 330
    assert saved.stars == 40
    game.render()
    game._handle_key(pygame.K_r)
    assert game.state == AppState.PLAYING
    assert game.current_level == 1
    assert game.world is not None
    assert game.world.player.health == game.world.player.max_health
    game.world.player.health = 0
    game.update(0.0)
    assert game.state == AppState.GAME_OVER
    game._handle_key(pygame.K_ESCAPE)
    assert game.state == AppState.MENU


def test_menu_level_selection_and_launch(assets, tmp_path):
    profile = Profile(highest_level=3, stars=10)
    game = make_game(assets, tmp_path, profile=profile)
    assert game.menu_level == 3
    game._handle_key(pygame.K_LEFT)
    assert game.menu_level == 2
    game._handle_key(pygame.K_RIGHT)
    assert game.menu_level == 3
    game._handle_key(pygame.K_RETURN)
    assert game.state == AppState.PLAYING
    assert game.current_level == 3
    assert game.world is not None
    assert game.world.level == 3


def test_bomb_key_requests_one_bomb_per_press(assets, tmp_path):
    game = make_game(assets, tmp_path)
    game.start_level(1)
    assert game.world is not None
    bombs_before = game.world.player.bombs
    game._handle_key(pygame.K_x)
    game.update(0.0)
    assert game.world.player.bombs == bombs_before - 1
    game.update(0.0)
    assert game.world.player.bombs == bombs_before - 1


def test_reset_progress_requires_confirmation_and_clears_profile(assets, tmp_path):
    profile = Profile(
        high_score=900,
        stars=350,
        highest_level=4,
        upgrades={"weapon": 2, "hull": 1, "shield": 1, "bombs": 1, "magnet": 1},
    )
    game = make_game(assets, tmp_path, profile=profile)
    game._handle_key(pygame.K_r)
    assert game._reset_confirm_pending
    assert game.profile.stars == 350
    game.render()
    game._handle_key(pygame.K_r)
    assert not game._reset_confirm_pending
    assert game.profile.high_score == 0
    assert game.profile.stars == 0
    assert game.profile.highest_level == 1
    assert all(level == 0 for level in game.profile.upgrades.values())
    assert game.menu_level == 1
    saved = load_profile(tmp_path / "profile.json")
    assert saved.high_score == 0
    assert saved.stars == 0
    assert saved.highest_level == 1
    assert all(level == 0 for level in saved.upgrades.values())


def test_reset_progress_can_be_cancelled_with_escape(assets, tmp_path):
    profile = Profile(stars=120, highest_level=2)
    game = make_game(assets, tmp_path, profile=profile)
    game._handle_key(pygame.K_r)
    assert game._reset_confirm_pending
    game._handle_key(pygame.K_ESCAPE)
    assert not game._reset_confirm_pending
    assert game.running
    assert game.profile.stars == 120
    assert game.profile.highest_level == 2


def test_pause_restart_mission_resets_run_but_keeps_profile(assets, tmp_path):
    profile = Profile(stars=50, upgrades={"weapon": 1})
    game = make_game(assets, tmp_path, profile=profile)
    game.start_level(2)
    assert game.world is not None
    old_world = game.world
    old_world.score = 250
    old_world.player.health = 10
    old_world.player.weapon_level = 4
    game._handle_key(pygame.K_ESCAPE)
    assert game.state == AppState.PAUSED
    game._handle_key(pygame.K_r)
    assert game.state == AppState.PLAYING
    assert game.current_level == 2
    assert game.world is not None
    assert game.world is not old_world
    assert game.world.score == 0
    assert game.world.player.health == game.world.player.max_health
    assert game.world.player.weapon_level == 1
    assert game.world.player.laser_damage > s.PLAYER_DAMAGE_BASE
    assert game.profile.stars == 50


def test_q_quits_from_any_state(assets, tmp_path):
    game = make_game(assets, tmp_path)
    assert game.running
    game._handle_key(pygame.K_q)
    assert not game.running

    game2 = make_game(assets, tmp_path)
    game2.start_level(1)
    game2._handle_key(pygame.K_q)
    assert not game2.running

    game3 = make_game(assets, tmp_path)
    game3.start_level(1)
    game3._handle_key(pygame.K_ESCAPE)
    assert game3.state == AppState.PAUSED
    game3._handle_key(pygame.K_q)
    assert not game3.running


def test_space_triggers_special_laser_once_per_press(assets, tmp_path):
    game = make_game(assets, tmp_path)
    game.start_level(1)
    assert game.world is not None
    assert game.world.player.special_ready
    game._handle_key(pygame.K_SPACE)
    game.update(0.0)
    assert game.world.player.special_active_timer == s.SPECIAL_LASER_DURATION
    assert not game.world.player.special_ready
    game.render()
    game.update(0.1)
    game.world.player.special_active_timer = 0.0
    game.world.player.special_cooldown = 0.0
    game._handle_key(pygame.K_SPACE)
    game.update(0.0)
    assert game.world.player.special_active_timer == s.SPECIAL_LASER_DURATION


def test_render_all_states_with_boss_and_powerups(assets, tmp_path):
    game = make_game(assets, tmp_path)
    game.render()
    game.start_level(1)
    world = game.world
    assert world is not None
    world.enemies = [Boss(100, 70, 2, assets), Enemy(400, 100, "scout", assets)]
    world.player.apply_powerup("shield")
    world.player.activate_special()
    world.enemies[0].enraged = True
    world.spawn_powerup(300, 300, "weapon")
    world.spawn_stars(300, 300, 2, 5)
    game.trigger_shake(5.0, 0.2)
    game.update(0.01)
    game.render()
    game._handle_key(pygame.K_ESCAPE)
    game.render()
    game._handle_key(pygame.K_ESCAPE)
    game._handle_key(pygame.K_x)
    game.update(0.01)
    game.render()
    world.player.health = 0
    game.update(0.0)
    game.render()
    game.screen = pygame.display.set_mode((640, 480), pygame.RESIZABLE)
    game.render()
