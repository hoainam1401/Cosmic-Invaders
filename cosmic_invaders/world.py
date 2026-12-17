"""Simulation layer: owns game state and advances it without rendering."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

from . import settings as s
from .entities import (
    Boss,
    Carrier,
    Enemy,
    Explosion,
    Player,
    PowerUp,
    Ship,
    Star,
    collide,
)
from .events import Event, EventType
from .waves import Wave, build_waves

if TYPE_CHECKING:
    from .assets import Assets


@dataclass
class PlayerInput:
    left: bool = False
    right: bool = False
    up: bool = False
    down: bool = False
    special: bool = False
    bomb: bool = False


class GameWorld:
    """All mutable gameplay state for a single mission, independent of rendering."""

    def __init__(
        self,
        assets: Assets,
        level: int = 1,
        upgrades: dict[str, int] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.assets = assets
        self.rng = rng or random.Random()
        self.level = max(1, level)
        self.upgrades = dict(upgrades) if upgrades else {}
        player_width = assets.images["player_ship"].get_width()
        self.player = Player(
            (s.WIDTH - player_width) / 2,
            s.PLAYER_START_Y,
            assets,
            self.upgrades,
        )
        self.enemies: list[Ship] = []
        self.powerups: list[PowerUp] = []
        self.stars: list[Star] = []
        self.explosions: list[Explosion] = []
        self.events: list[Event] = []
        self.score = 0
        self.stars_collected = 0
        self.elapsed = 0.0
        self.game_over = False
        self.level_complete = False
        self._waves: list[Wave] = build_waves(self.level)
        self._wave_index = 0
        self._wave_delay: float | None = None
        self._level_clear_timer: float | None = None
        self._spawn_wave(0)
        self._wave_index = 1

    def drain_events(self) -> list[Event]:
        events, self.events = self.events, []
        return events

    def _emit(self, event_type: EventType, payload: object = None) -> None:
        self.events.append(Event(event_type, payload))

    def _spawn_wave(self, index: int) -> None:
        wave = self._waves[index]
        for spawn in wave.spawns:
            if spawn.kind == "boss":
                boss_width = self.assets.images["boss_ship"].get_width()
                self.enemies.append(
                    Boss((s.WIDTH - boss_width) / 2, spawn.y, self.level, self.assets)
                )
                self._emit(EventType.BOSS_ENTER)
            elif spawn.kind == "carrier":
                self.enemies.append(Carrier(spawn.x, spawn.y, self.assets))
                self._emit(EventType.CARRIER_ENTER)
            else:
                phase = self.rng.uniform(0.0, 6.28318)
                self.enemies.append(
                    Enemy(spawn.x, spawn.y, spawn.kind, self.assets, self.level, phase)
                )

    def spawn_powerup(self, x: float, y: float, kind: str | None = None) -> PowerUp:
        kind = kind or self.rng.choice(s.POWERUP_TYPES)
        img = self.assets.powerup_surface(kind)
        powerup = PowerUp(x - img.get_width() / 2, y, kind, img)
        self.powerups.append(powerup)
        return powerup

    def spawn_stars(self, x: float, y: float, count: int, value: int) -> list[Star]:
        img = self.assets.star_surface()
        spawned: list[Star] = []
        for _ in range(count):
            ox = self.rng.uniform(-22.0, 22.0)
            oy = self.rng.uniform(-12.0, 12.0)
            star = Star(
                x - img.get_width() / 2 + ox,
                y - img.get_height() / 2 + oy,
                value,
                img,
            )
            self.stars.append(star)
            spawned.append(star)
        return spawned

    def update(self, dt: float, player_input: PlayerInput | None = None) -> None:
        if self.game_over or self.level_complete:
            return
        dt = min(max(dt, 0.0), 0.1)
        player_input = player_input or PlayerInput()
        self.elapsed += dt
        self._update_player(dt, player_input)
        self._update_bomb(player_input)
        self._update_enemies(dt)
        if self.player.health > 0:
            self._update_special_laser(dt)
            self._update_player_lasers(dt)
            self._update_pickups(dt)
        self._update_explosions(dt)
        self._check_end_conditions(dt)

    def _update_player(self, dt: float, player_input: PlayerInput) -> None:
        self.player.update_timers(dt)
        dx = (int(player_input.right) - int(player_input.left)) * s.PLAYER_SPEED * dt
        dy = (int(player_input.down) - int(player_input.up)) * s.PLAYER_SPEED * dt
        if dx and dy:
            dx *= 0.70710678
            dy *= 0.70710678
        self.player.move(dx, dy)
        if self.player.shoot():
            self._emit(EventType.PLAYER_SHOOT)
        if player_input.special and self.player.activate_special():
            self._emit(EventType.SPECIAL_LASER)

    def _update_special_laser(self, dt: float) -> None:
        if self.player.special_active_timer <= 0 or dt <= 0:
            return
        left, right = self.player.beam_x_range()
        for enemy in list(self.enemies):
            if not enemy.alive:
                continue
            if (
                enemy.x < right
                and enemy.x + enemy.get_width() > left
                and enemy.y < self.player.y
            ):
                self._damage_enemy(enemy, s.SPECIAL_LASER_DPS * dt)
        self._remove_dead_enemies()

    def _update_bomb(self, player_input: PlayerInput) -> None:
        if not player_input.bomb or not self.player.use_bomb():
            return
        self._emit(EventType.BOMB_USED)
        for enemy in self.enemies:
            enemy.lasers = []
        for enemy in list(self.enemies):
            if enemy.alive:
                self._damage_enemy(enemy, s.BOMB_DAMAGE)
        self._remove_dead_enemies()

    def _update_enemies(self, dt: float) -> None:
        target_x, target_y = self.player.center
        survivors: list[Ship] = []
        summoned: list[tuple[str, float, float]] = []
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            enemy.update(dt, self.level)
            hits = enemy.advance_lasers(dt, self.player, s.ENEMY_LASER_DAMAGE)
            if hits:
                self._emit(EventType.PLAYER_HIT)
            if isinstance(enemy, Boss):
                if enemy.shoot(target_x, target_y):
                    if enemy.last_skill == "summon":
                        self._emit(EventType.BOSS_SUMMON)
                    else:
                        self._emit(EventType.ENEMY_SHOOT)
                if enemy.pending_summons:
                    summoned.extend(enemy.pending_summons)
                    enemy.pending_summons.clear()
            elif isinstance(enemy, Enemy) and enemy.cooldown <= 0:
                if self.rng.random() < enemy.fire_rate * dt and enemy.shoot(
                    target_x, target_y
                ):
                    self._emit(EventType.ENEMY_SHOOT)
            if self.player.alive and collide(enemy, self.player):
                damage = s.ENEMY_COLLISION_DAMAGE
                if isinstance(enemy, Boss):
                    damage = round(damage * 1.5)
                self.player.take_damage(damage)
                self._emit(EventType.SHIP_EXPLOSION)
                if not isinstance(enemy, Boss):
                    enemy.alive = False
                    self.explosions.append(Explosion(enemy.x, enemy.y, enemy.explosion_img))
                    continue
            if enemy.is_off_screen():
                continue
            survivors.append(enemy)
        self.enemies = survivors
        for kind, spawn_x, spawn_y in summoned:
            phase = self.rng.uniform(0.0, 6.28318)
            self.enemies.append(
                Enemy(spawn_x, spawn_y, kind, self.assets, self.level, phase)
            )

    def _update_player_lasers(self, dt: float) -> None:
        hit_enemies = self.player.update_lasers(dt, self.enemies)
        for enemy in hit_enemies:
            if enemy.alive:
                self._damage_enemy(enemy, self.player.laser_damage)
        self._remove_dead_enemies()

    def _damage_enemy(self, enemy: Ship, amount: int) -> None:
        if not enemy.alive:
            return
        enemy.take_damage(amount)
        if not enemy.alive:
            self._on_enemy_killed(enemy)

    def _on_enemy_killed(self, enemy: Ship) -> None:
        self.score += enemy.score_value
        center_x, center_y = enemy.center
        self.explosions.append(Explosion(enemy.x, enemy.y, enemy.explosion_img))
        if isinstance(enemy, Boss):
            self._emit(EventType.BOSS_KILLED)
        elif isinstance(enemy, Carrier):
            self._emit(EventType.CARRIER_KILLED)
            self.spawn_powerup(center_x, center_y, self.rng.choice(s.POWERUP_TYPES))
        else:
            self._emit(EventType.ENEMY_KILLED)
            if self.rng.random() < s.POWERUP_DROP_CHANCE:
                self.spawn_powerup(center_x, center_y, self.rng.choice(s.POWERUP_TYPES))
        self.spawn_stars(center_x, center_y, enemy.star_drops, enemy.star_value)

    def _remove_dead_enemies(self) -> None:
        self.enemies = [enemy for enemy in self.enemies if enemy.alive]

    def _update_pickups(self, dt: float) -> None:
        remaining_powerups: list[PowerUp] = []
        for powerup in self.powerups:
            powerup.update(dt)
            if self.player.alive and collide(powerup, self.player):
                self.player.apply_powerup(powerup.kind)
                self._emit(EventType.POWERUP_COLLECTED, powerup.kind)
                continue
            if not powerup.off_screen():
                remaining_powerups.append(powerup)
        self.powerups = remaining_powerups

        remaining_stars: list[Star] = []
        for star in self.stars:
            star.update(dt, self.player, self.player.magnet_radius)
            if self.player.alive and (
                star.distance_to(self.player) <= s.STAR_COLLECT_RADIUS
                or collide(star, self.player)
            ):
                self.stars_collected += star.value
                continue
            if not star.off_screen():
                remaining_stars.append(star)
        self.stars = remaining_stars

    def _update_explosions(self, dt: float) -> None:
        for explosion in self.explosions:
            explosion.update(dt)
        self.explosions = [e for e in self.explosions if not e.is_complete()]

    def _check_end_conditions(self, dt: float) -> None:
        if self.player.health <= 0:
            self.player.alive = False
            self.game_over = True
            self._emit(EventType.GAME_OVER)
            return
        if self.enemies:
            return
        if self._wave_index < len(self._waves):
            if self._wave_delay is None:
                self._wave_delay = s.WAVE_DELAY
            self._wave_delay -= dt
            if self._wave_delay <= 0:
                self._spawn_wave(self._wave_index)
                self._wave_index += 1
                self._wave_delay = None
            return
        if self._level_clear_timer is None:
            self._level_clear_timer = s.LEVEL_COMPLETE_DELAY
        self._level_clear_timer -= dt
        if self._level_clear_timer <= 0:
            self._collect_remaining_stars()
            self.powerups = []
            self.level_complete = True
            self._emit(EventType.LEVEL_COMPLETE)

    def _collect_remaining_stars(self) -> None:
        for star in self.stars:
            self.stars_collected += star.value
        self.stars = []
