"""Application layer: window, state machine, rendering, hangar, and audio."""

from __future__ import annotations

import math
import random
from enum import Enum, auto
from pathlib import Path

import pygame

from . import settings as s
from .assets import Assets
from .entities import Boss
from .events import Event, EventType
from .profile import Profile, can_buy_upgrade
from .profile import buy_upgrade as purchase_upgrade
from .storage import load_profile, save_profile
from .world import GameWorld, PlayerInput


class AppState(Enum):
    MENU = auto()
    PLAYING = auto()
    PAUSED = auto()
    HANGAR = auto()
    GAME_OVER = auto()


SOUND_FOR_EVENT = {
    EventType.PLAYER_SHOOT: "player_shoot",
    EventType.ENEMY_SHOOT: "enemy_shoot",
    EventType.ENEMY_KILLED: "enemy_killed",
    EventType.CARRIER_ENTER: "mystery_enter",
    EventType.CARRIER_KILLED: "mystery_killed",
    EventType.BOSS_ENTER: "mystery_enter",
    EventType.BOSS_SUMMON: "mystery_enter",
    EventType.BOSS_KILLED: "enemy_killed",
    EventType.SHIP_EXPLOSION: "ship_explosion",
    EventType.SPECIAL_LASER: "player_shoot",
    EventType.POWERUP_COLLECTED: "player_shoot",
    EventType.BOMB_USED: "ship_explosion",
    EventType.GAME_OVER: "ship_explosion",
}

SHAKE_FOR_EVENT = {
    EventType.ENEMY_KILLED: (2.5, 0.10),
    EventType.CARRIER_KILLED: (6.0, 0.25),
    EventType.BOSS_KILLED: (12.0, 0.45),
    EventType.SHIP_EXPLOSION: (8.0, 0.25),
    EventType.PLAYER_HIT: (4.0, 0.12),
    EventType.SPECIAL_LASER: (5.0, 0.35),
    EventType.BOSS_SUMMON: (4.0, 0.15),
    EventType.BOMB_USED: (12.0, 0.40),
    EventType.GAME_OVER: (10.0, 0.40),
}

HANGAR_ROW_TOP = 230
HANGAR_ROW_HEIGHT = 58
HANGAR_ROW_SPACING = 70
HANGAR_LAUNCH_RECT = pygame.Rect(s.WIDTH // 2 - 170, 650, 340, 56)
MENU_RESET_RECT = pygame.Rect(s.WIDTH // 2 - 160, 574, 320, 42)


def fit_rect(content_size: tuple[int, int], window_size: tuple[int, int]) -> pygame.Rect:
    """Return the letterboxed destination rect for a fixed-aspect canvas."""
    content_w, content_h = content_size
    window_w, window_h = window_size
    scale = min(window_w / content_w, window_h / content_h)
    width = max(1, round(content_w * scale))
    height = max(1, round(content_h * scale))
    x = (window_w - width) // 2
    y = (window_h - height) // 2
    return pygame.Rect(x, y, width, height)


def hangar_layout() -> tuple[list[tuple[str, pygame.Rect]], pygame.Rect]:
    rows = []
    for i, key in enumerate(s.UPGRADE_ORDER):
        rect = pygame.Rect(
            120,
            HANGAR_ROW_TOP + i * HANGAR_ROW_SPACING,
            s.WIDTH - 240,
            HANGAR_ROW_HEIGHT,
        )
        rows.append((key, rect))
    return rows, HANGAR_LAUNCH_RECT


class Game:
    def __init__(
        self,
        *,
        screen: pygame.Surface | None = None,
        clock: pygame.time.Clock | None = None,
        assets: Assets | None = None,
        profile_path: Path | None = None,
        rng: random.Random | None = None,
    ) -> None:
        pygame.init()
        pygame.font.init()
        if not pygame.mixer.get_init():
            try:
                pygame.mixer.init()
            except pygame.error:
                pass
        self.canvas = pygame.Surface((s.WIDTH, s.HEIGHT))
        if screen is None:
            self.screen = pygame.display.set_mode((s.WIDTH, s.HEIGHT), pygame.RESIZABLE)
        else:
            self.screen = screen
        pygame.display.set_caption("Cosmic Invaders")
        self.assets = assets or Assets()
        self.clock = clock or pygame.time.Clock()
        self.profile_path = Path(profile_path) if profile_path else None
        self.profile = load_profile(self.profile_path)
        self.rng = rng or random.Random()
        self.state = AppState.MENU
        self.world: GameWorld | None = None
        self.running = True
        self.current_level = 1
        self.menu_level = self.profile.highest_level
        self.next_level = 1
        self.last_level = 0
        self.last_score = 0
        self.last_stars = 0
        self.last_bonus = 0
        self.scroll_time = 0.0
        self.shake_strength = 0.0
        self.shake_timer = 0.0
        self.flash_timer = 0.0
        self._bomb_requested = False
        self._special_requested = False
        self._reset_confirm_pending = False

    def run(self) -> None:
        try:
            while self.running:
                dt = self.clock.tick(s.FPS) / 1000.0
                self.handle_events()
                self.update(min(dt, 0.1))
                self.render()
        finally:
            pygame.quit()

    def start_level(self, level: int) -> None:
        level = max(1, level)
        self.current_level = level
        self.world = GameWorld(
            self.assets,
            level=level,
            upgrades=self.profile.upgrades,
            rng=self.rng,
        )
        self.state = AppState.PLAYING
        self.shake_strength = 0.0
        self.shake_timer = 0.0
        self.flash_timer = 0.0
        self._bomb_requested = False
        self._special_requested = False
        self._reset_confirm_pending = False

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE:
                self.screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
            elif event.type == pygame.KEYDOWN:
                self._handle_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self._handle_click()

    def _handle_key(self, key: int) -> None:
        if key == pygame.K_q:
            self.running = False
            return
        if key == pygame.K_m:
            self.assets.toggle_mute()
            return
        if self.state == AppState.MENU:
            if self._reset_confirm_pending:
                if key == pygame.K_r:
                    self._reset_profile()
                elif key == pygame.K_ESCAPE:
                    self._reset_confirm_pending = False
                return
            if key in (pygame.K_LEFT, pygame.K_a):
                self.menu_level = max(1, self.menu_level - 1)
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.menu_level = min(self.profile.highest_level, self.menu_level + 1)
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self.start_level(self.menu_level)
            elif key == pygame.K_r:
                self._reset_confirm_pending = True
            elif key == pygame.K_ESCAPE:
                self.running = False
        elif self.state == AppState.PLAYING:
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.state = AppState.PAUSED
            elif key == pygame.K_SPACE:
                self._special_requested = True
            elif key in (pygame.K_x, pygame.K_b):
                self._bomb_requested = True
        elif self.state == AppState.PAUSED:
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.state = AppState.PLAYING
            elif key == pygame.K_r:
                self.start_level(self.current_level)
        elif self.state == AppState.HANGAR:
            if pygame.K_1 <= key <= pygame.K_5:
                key_name = s.UPGRADE_ORDER[key - pygame.K_1]
                self._buy_upgrade(key_name)
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self.start_level(self.next_level)
            elif key == pygame.K_ESCAPE:
                self.state = AppState.MENU
        elif self.state == AppState.GAME_OVER:
            if key in (pygame.K_r, pygame.K_RETURN, pygame.K_SPACE):
                self.start_level(self.current_level)
            elif key == pygame.K_ESCAPE:
                self.state = AppState.MENU

    def _handle_click(self) -> None:
        if self.state == AppState.MENU:
            pos = pygame.mouse.get_pos()
            if self._reset_confirm_pending:
                if MENU_RESET_RECT.collidepoint(pos):
                    self._reset_profile()
                else:
                    self._reset_confirm_pending = False
                return
            if MENU_RESET_RECT.collidepoint(pos):
                self._reset_confirm_pending = True
                return
            self.start_level(self.menu_level)
        elif self.state == AppState.HANGAR:
            pos = pygame.mouse.get_pos()
            rows, launch_rect = hangar_layout()
            for key, rect in rows:
                if rect.collidepoint(pos):
                    self._buy_upgrade(key)
                    return
            if launch_rect.collidepoint(pos):
                self.start_level(self.next_level)
        elif self.state == AppState.GAME_OVER:
            self.start_level(self.current_level)

    def _buy_upgrade(self, key: str) -> bool:
        if not purchase_upgrade(self.profile, key):
            return False
        save_profile(self.profile, self.profile_path)
        return True

    def _reset_profile(self) -> None:
        self.profile = Profile()
        save_profile(self.profile, self.profile_path)
        self.menu_level = 1
        self.next_level = 1
        self.current_level = 1
        self.last_level = 0
        self.last_score = 0
        self.last_stars = 0
        self.last_bonus = 0
        self._reset_confirm_pending = False

    def update(self, dt: float) -> None:
        if self.state != AppState.PAUSED:
            self.scroll_time += dt
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0:
                self.shake_strength = 0.0
        if self.flash_timer > 0:
            self.flash_timer = max(0.0, self.flash_timer - dt)
        if self.state == AppState.PLAYING and self.world is not None:
            player_input = self._read_input()
            player_input.special = self._special_requested
            player_input.bomb = self._bomb_requested
            self._special_requested = False
            self._bomb_requested = False
            self.world.update(dt, player_input)
            self._process_events(self.world.drain_events())
            if self.world.level_complete:
                self._finish_level()
            elif self.world.game_over:
                self._finish_game()

    def _read_input(self) -> PlayerInput:
        keys = pygame.key.get_pressed()
        return PlayerInput(
            left=keys[pygame.K_LEFT] or keys[pygame.K_a],
            right=keys[pygame.K_RIGHT] or keys[pygame.K_d],
            up=keys[pygame.K_UP] or keys[pygame.K_w],
            down=keys[pygame.K_DOWN] or keys[pygame.K_s],
        )

    def _process_events(self, events: list[Event]) -> None:
        for event in events:
            sound = SOUND_FOR_EVENT.get(event.type)
            if sound:
                self.assets.play(sound)
            shake = SHAKE_FOR_EVENT.get(event.type)
            if shake:
                self.trigger_shake(*shake)
            if event.type == EventType.BOMB_USED:
                self.flash_timer = s.FLASH_DURATION

    def trigger_shake(self, strength: float, duration: float) -> None:
        self.shake_strength = max(self.shake_strength, strength)
        self.shake_timer = max(self.shake_timer, duration)

    def _finish_level(self) -> None:
        world = self.world
        if world is None:
            return
        bonus = s.level_clear_bonus(world.level)
        self.profile.stars += world.stars_collected + bonus
        self.profile.highest_level = max(self.profile.highest_level, world.level + 1)
        self.profile.high_score = max(self.profile.high_score, world.score)
        save_profile(self.profile, self.profile_path)
        self.last_level = world.level
        self.last_score = world.score
        self.last_stars = world.stars_collected
        self.last_bonus = bonus
        self.next_level = world.level + 1
        self.state = AppState.HANGAR

    def _finish_game(self) -> None:
        world = self.world
        if world is None:
            return
        self.profile.stars += world.stars_collected
        self.profile.high_score = max(self.profile.high_score, world.score)
        save_profile(self.profile, self.profile_path)
        self.last_level = world.level
        self.last_score = world.score
        self.last_stars = world.stars_collected
        self.last_bonus = 0
        self.state = AppState.GAME_OVER

    def render(self) -> None:
        self.canvas.fill(s.BLACK)
        offset = (0, 0)
        if (
            self.state in (AppState.PLAYING, AppState.PAUSED, AppState.GAME_OVER)
            and self.shake_timer > 0
            and self.shake_strength > 0
        ):
            offset = (
                round(self.rng.uniform(-self.shake_strength, self.shake_strength)),
                round(self.rng.uniform(-self.shake_strength, self.shake_strength)),
            )
        self._draw_background(offset)
        if self.state == AppState.MENU:
            self._render_menu()
        elif self.state == AppState.HANGAR:
            self._render_hangar()
        else:
            self._render_world(offset)
            if self.state == AppState.PAUSED:
                self._render_pause_overlay()
            elif self.state == AppState.GAME_OVER:
                self._render_game_over_overlay()
        if self.flash_timer > 0 and self.state == AppState.PLAYING:
            alpha = int(180 * self.flash_timer / s.FLASH_DURATION)
            flash = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
            flash.fill((255, 255, 255, alpha))
            self.canvas.blit(flash, (0, 0))
        self._present()

    def _draw_background(self, offset: tuple[int, int] = (0, 0)) -> None:
        self.canvas.blit(self.assets.images["background"], offset)
        for layer, speed in zip(self.assets.star_layers, s.STAR_LAYER_SPEEDS, strict=True):
            y_offset = int((self.scroll_time * speed) % s.HEIGHT) + offset[1]
            self.canvas.blit(layer, (offset[0], y_offset))
            self.canvas.blit(layer, (offset[0], y_offset - s.HEIGHT))

    def _render_world(self, offset: tuple[int, int] = (0, 0)) -> None:
        world = self.world
        if world is None:
            return
        for enemy in world.enemies:
            enemy.draw(self.canvas, offset)
        for powerup in world.powerups:
            powerup.draw(self.canvas, offset)
        for star in world.stars:
            star.draw(self.canvas, offset)
        for explosion in world.explosions:
            explosion.draw(self.canvas, offset)
        if world.player.special_active_timer > 0:
            self._render_special_laser(world, offset)
        world.player.draw(self.canvas, offset)
        self._render_hud(world)

    def _render_special_laser(
        self, world: GameWorld, offset: tuple[int, int] = (0, 0)
    ) -> None:
        player = world.player
        height = max(1, round(player.y))
        width = s.SPECIAL_LASER_WIDTH
        pulse = 0.85 + 0.15 * abs(math.sin(self.scroll_time * 30.0))
        outer_w = max(2, round(width * pulse))
        beam = pygame.Surface((outer_w, height), pygame.SRCALPHA)
        beam.fill((120, 230, 255, 150))
        core_w = max(2, outer_w // 3)
        core = pygame.Surface((core_w, height), pygame.SRCALPHA)
        core.fill((255, 255, 255, 235))
        left = round(player.center[0] - outer_w / 2) + offset[0]
        top = offset[1]
        self.canvas.blit(beam, (left, top))
        self.canvas.blit(core, (left + (outer_w - core_w) // 2, top))

    def _render_hud(self, world: GameWorld) -> None:
        score_font = self.assets.font(24)
        small_font = self.assets.font(18)
        tiny_font = self.assets.font(14)
        self.canvas.blit(
            score_font.render(f"Score: {world.score}", True, s.TEXT_LIGHT), (12, 8)
        )
        bar_rect = pygame.Rect(12, 42, 230, 16)
        pygame.draw.rect(self.canvas, s.HEALTH_BACK, bar_rect)
        ratio = world.player.health / world.player.max_health if world.player.max_health else 0
        pygame.draw.rect(
            self.canvas,
            s.HEALTH_FRONT,
            pygame.Rect(bar_rect.x, bar_rect.y, round(bar_rect.width * ratio), bar_rect.height),
        )
        self.canvas.blit(
            small_font.render(
                f"HP {world.player.health}/{world.player.max_health}", True, s.TEXT_LIGHT
            ),
            (252, 40),
        )
        self.canvas.blit(
            small_font.render(f"Stars: {world.stars_collected}", True, s.TEXT_GOLD),
            (12, 68),
        )
        if world.player.special_active_timer > 0:
            laser_text = "Laser ACTIVE"
            laser_color = s.WHITE
        elif world.player.special_ready:
            laser_text = "Laser READY [Space]"
            laser_color = s.TEXT_GREEN
        else:
            laser_text = f"Laser: {world.player.special_cooldown:.1f}s"
            laser_color = s.SHIELD_COLOR
        self.canvas.blit(
            small_font.render(laser_text, True, laser_color),
            (12, 96),
        )
        level_text = small_font.render(f"Level {world.level}", True, s.TEXT_LIGHT)
        self.canvas.blit(level_text, (s.WIDTH - level_text.get_width() - 12, 8))
        weapon_text = small_font.render(
            f"Weapon Lv {world.player.weapon_level}", True, s.TEXT_LIGHT
        )
        self.canvas.blit(weapon_text, (s.WIDTH - weapon_text.get_width() - 12, 36))
        bomb_text = small_font.render(f"Bombs x{world.player.bombs}", True, s.TEXT_LIGHT)
        self.canvas.blit(bomb_text, (s.WIDTH - bomb_text.get_width() - 12, 64))
        if world.player.shield_timer > 0:
            shield_text = small_font.render(
                f"Shield {world.player.shield_timer:.1f}s", True, s.SHIELD_COLOR
            )
            self.canvas.blit(
                shield_text, (s.WIDTH - shield_text.get_width() - 12, 92)
            )
        boss = next((enemy for enemy in world.enemies if isinstance(enemy, Boss)), None)
        if boss is not None:
            boss_bar = pygame.Rect(s.WIDTH // 2 - 190, 108, 380, 16)
            pygame.draw.rect(self.canvas, s.HEALTH_BACK, boss_bar)
            boss_ratio = boss.health / boss.max_health if boss.max_health else 0
            pygame.draw.rect(
                self.canvas,
                s.BOSS_HEALTH_FRONT,
                pygame.Rect(
                    boss_bar.x, boss_bar.y, round(boss_bar.width * boss_ratio), boss_bar.height
                ),
            )
            label_text = "BOSS - ENRAGED" if boss.enraged else "BOSS"
            label_color = s.TEXT_PINK if boss.enraged else s.WHITE
            label = tiny_font.render(label_text, True, label_color)
            self.canvas.blit(
                label, label.get_rect(center=(s.WIDTH // 2, boss_bar.y - 10))
            )
        if self.assets.muted:
            self.canvas.blit(
                tiny_font.render("Muted (M)", True, s.TEXT_LIGHT),
                (12, s.HEIGHT - 24),
            )

    def _render_menu(self) -> None:
        player_ship = self.assets.images["player_ship"]
        self.canvas.blit(
            player_ship,
            (
                s.WIDTH // 2 - player_ship.get_width() // 2,
                70,
            ),
        )
        title = self.assets.font(52).render("COSMIC INVADERS", True, s.WHITE)
        self.canvas.blit(title, title.get_rect(center=(s.WIDTH // 2, 165)))
        subtitle = self.assets.font(22).render("SKY ASSAULT", True, s.TEXT_GREEN)
        self.canvas.blit(subtitle, subtitle.get_rect(center=(s.WIDTH // 2, 208)))
        high = self.assets.font(24).render(
            f"High Score: {self.profile.high_score}", True, s.TEXT_LIGHT
        )
        self.canvas.blit(high, high.get_rect(center=(s.WIDTH // 2, 255)))
        stars = self.assets.font(22).render(
            f"Stars: {self.profile.stars}", True, s.TEXT_GOLD
        )
        self.canvas.blit(stars, stars.get_rect(center=(s.WIDTH // 2, 292)))
        best = self.assets.font(18).render(
            f"Best Mission: {self.profile.highest_level}", True, s.TEXT_LIGHT
        )
        self.canvas.blit(best, best.get_rect(center=(s.WIDTH // 2, 326)))
        mission = self.assets.font(34).render(
            f"Mission {self.menu_level}", True, s.WHITE
        )
        self.canvas.blit(mission, mission.get_rect(center=(s.WIDTH // 2, 390)))
        selector = self.assets.font(16).render(
            "Left / Right: select mission", True, s.TEXT_LIGHT
        )
        self.canvas.blit(selector, selector.get_rect(center=(s.WIDTH // 2, 430)))
        prompt = self.assets.font(22).render(
            "Click or press Enter to launch", True, s.WHITE
        )
        self.canvas.blit(prompt, prompt.get_rect(center=(s.WIDTH // 2, 478)))
        upgrades = self.profile.upgrades
        summary = (
            f"Upgrades  WPN {upgrades.get('weapon', 0)}  "
            f"HULL {upgrades.get('hull', 0)}  "
            f"SHIELD {upgrades.get('shield', 0)}  "
            f"BOMBS {upgrades.get('bombs', 0)}  "
            f"MAGNET {upgrades.get('magnet', 0)}"
        )
        summary_label = self.assets.font(16).render(summary, True, s.TEXT_GREEN)
        self.canvas.blit(summary_label, summary_label.get_rect(center=(s.WIDTH // 2, 536)))
        reset_panel = pygame.Surface(
            (MENU_RESET_RECT.width, MENU_RESET_RECT.height), pygame.SRCALPHA
        )
        reset_panel.fill((80, 35, 45, 230) if self._reset_confirm_pending else (40, 45, 55, 220))
        self.canvas.blit(reset_panel, MENU_RESET_RECT.topleft)
        reset_border = s.TEXT_PINK if self._reset_confirm_pending else (100, 110, 120)
        pygame.draw.rect(self.canvas, reset_border, MENU_RESET_RECT, 2)
        reset_text = (
            "CONFIRM RESET? Press R / click"
            if self._reset_confirm_pending
            else "RESET PROGRESS (R)"
        )
        reset_label = self.assets.font(16).render(
            reset_text, True, s.WHITE if self._reset_confirm_pending else s.TEXT_LIGHT
        )
        self.canvas.blit(reset_label, reset_label.get_rect(center=MENU_RESET_RECT.center))
        reset_caption = self.assets.font(12).render(
            "Clears high score, stars and upgrades", True, s.TEXT_LIGHT
        )
        self.canvas.blit(
            reset_caption, reset_caption.get_rect(center=(s.WIDTH // 2, 634))
        )
        controls_1 = self.assets.font(16).render(
            "Move: Arrows/WASD   Auto-fire ON", True, s.TEXT_LIGHT
        )
        self.canvas.blit(controls_1, controls_1.get_rect(center=(s.WIDTH // 2, 662)))
        controls_2 = self.assets.font(16).render(
            "Space: Special Laser   Bomb: X/B", True, s.TEXT_LIGHT
        )
        self.canvas.blit(controls_2, controls_2.get_rect(center=(s.WIDTH // 2, 692)))
        controls_3 = self.assets.font(16).render(
            "Pause: Esc/P   Mute: M   Quit: Q / Esc", True, s.TEXT_LIGHT
        )
        self.canvas.blit(controls_3, controls_3.get_rect(center=(s.WIDTH // 2, 722)))

    def _render_hangar(self) -> None:
        title = self.assets.font(44).render("HANGAR", True, s.WHITE)
        self.canvas.blit(title, title.get_rect(center=(s.WIDTH // 2, 48)))
        complete = self.assets.font(26).render(
            f"Mission {self.last_level} Complete!", True, s.TEXT_GREEN
        )
        self.canvas.blit(complete, complete.get_rect(center=(s.WIDTH // 2, 98)))
        score = self.assets.font(20).render(
            f"Score: {self.last_score}", True, s.TEXT_LIGHT
        )
        self.canvas.blit(score, score.get_rect(center=(s.WIDTH // 2, 132)))
        earned = self.assets.font(18).render(
            f"Stars earned: {self.last_stars} + bonus {self.last_bonus}", True, s.TEXT_GOLD
        )
        self.canvas.blit(earned, earned.get_rect(center=(s.WIDTH // 2, 162)))
        total = self.assets.font(20).render(
            f"Total Stars: {self.profile.stars}", True, s.TEXT_GOLD
        )
        self.canvas.blit(total, total.get_rect(center=(s.WIDTH // 2, 196)))
        rows, launch_rect = hangar_layout()
        font = self.assets.font(20)
        small = self.assets.font(16)
        for index, (key, rect) in enumerate(rows, start=1):
            spec = s.UPGRADES[key]
            level = self.profile.upgrades.get(key, 0)
            affordable = can_buy_upgrade(self.profile, key)
            panel_color = (30, 45, 60) if not affordable else (35, 70, 55)
            panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
            panel.fill((*panel_color, 220))
            self.canvas.blit(panel, rect.topleft)
            border = s.TEXT_GREEN if affordable else (80, 90, 100)
            pygame.draw.rect(self.canvas, border, rect, 2)
            self.canvas.blit(font.render(f"[{index}]", True, s.WHITE), (rect.x + 16, rect.y + 16))
            self.canvas.blit(
                font.render(spec.label, True, s.TEXT_LIGHT), (rect.x + 80, rect.y + 16)
            )
            pips = f"Lv {level}/{spec.max_level}"
            self.canvas.blit(
                small.render(pips, True, s.TEXT_LIGHT), (rect.x + 300, rect.y + 19)
            )
            if level >= spec.max_level:
                cost_text = "MAX"
                cost_color = s.TEXT_GREEN
            else:
                cost_text = f"Cost: {s.upgrade_cost(key, level)}"
                cost_color = s.TEXT_GOLD if affordable else (170, 150, 120)
            cost_label = small.render(cost_text, True, cost_color)
            self.canvas.blit(
                cost_label,
                (rect.right - cost_label.get_width() - 18, rect.y + 19),
            )
        hint = small.render(
            "Press 1-5 or click a row to upgrade", True, s.TEXT_LIGHT
        )
        self.canvas.blit(hint, hint.get_rect(center=(s.WIDTH // 2, 610)))
        button = pygame.Surface((launch_rect.width, launch_rect.height), pygame.SRCALPHA)
        button.fill((45, 80, 60, 230))
        self.canvas.blit(button, launch_rect.topleft)
        pygame.draw.rect(self.canvas, s.TEXT_GREEN, launch_rect, 2)
        launch_text = self.assets.font(24).render(
            f"LAUNCH MISSION {self.next_level}", True, s.WHITE
        )
        self.canvas.blit(
            launch_text,
            launch_text.get_rect(center=(launch_rect.centerx, launch_rect.centery - 10)),
        )
        launch_hint = self.assets.font(14).render("Enter / click", True, s.TEXT_LIGHT)
        self.canvas.blit(
            launch_hint,
            launch_hint.get_rect(center=(launch_rect.centerx, launch_rect.centery + 16)),
        )
        footer = small.render(
            "Esc: menu   M: mute   Q: quit", True, s.TEXT_LIGHT
        )
        self.canvas.blit(footer, footer.get_rect(center=(s.WIDTH // 2, 740)))

    def _render_pause_overlay(self) -> None:
        overlay = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.canvas.blit(overlay, (0, 0))
        label = self.assets.font(48).render("Paused", True, s.WHITE)
        self.canvas.blit(label, label.get_rect(center=(s.WIDTH // 2, 340)))
        hint = self.assets.font(20).render(
            "Esc/P: resume   R: restart mission   Q: quit", True, s.TEXT_LIGHT
        )
        self.canvas.blit(hint, hint.get_rect(center=(s.WIDTH // 2, 410)))

    def _render_game_over_overlay(self) -> None:
        if self.world is None:
            return
        overlay = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.canvas.blit(overlay, (0, 0))
        label = self.assets.font(56).render("MISSION FAILED", True, s.TEXT_PINK)
        self.canvas.blit(label, label.get_rect(center=(s.WIDTH // 2, 290)))
        score = self.assets.font(26).render(
            f"Score: {self.world.score}", True, s.WHITE
        )
        self.canvas.blit(score, score.get_rect(center=(s.WIDTH // 2, 360)))
        stars = self.assets.font(22).render(
            f"Stars collected: {self.world.stars_collected}", True, s.TEXT_GOLD
        )
        self.canvas.blit(stars, stars.get_rect(center=(s.WIDTH // 2, 402)))
        high = self.assets.font(22).render(
            f"High Score: {self.profile.high_score}", True, s.TEXT_GREEN
        )
        self.canvas.blit(high, high.get_rect(center=(s.WIDTH // 2, 442)))
        hint = self.assets.font(20).render(
            f"R / click: retry mission {self.current_level}   Esc: menu",
            True,
            s.TEXT_LIGHT,
        )
        self.canvas.blit(hint, hint.get_rect(center=(s.WIDTH // 2, 500)))

    def _present(self) -> None:
        window_size = self.screen.get_size()
        dest = fit_rect((s.WIDTH, s.HEIGHT), window_size)
        if dest.size == (s.WIDTH, s.HEIGHT) and dest.topleft == (0, 0):
            scaled = self.canvas
        else:
            scaled = pygame.transform.smoothscale(self.canvas, dest.size)
        self.screen.fill(s.BLACK)
        self.screen.blit(scaled, dest.topleft)
        pygame.display.flip()
