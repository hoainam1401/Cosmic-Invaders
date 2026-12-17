"""Game entities: ships, projectiles, enemies, boss, pickups, stars, explosions."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from . import settings as s

if TYPE_CHECKING:
    from .assets import Assets


def collide(obj1, obj2) -> bool:
    """Pixel-perfect mask collision between two positioned entities."""
    offset_x = round(obj2.x - obj1.x)
    offset_y = round(obj2.y - obj1.y)
    return obj1.mask.overlap(obj2.mask, (offset_x, offset_y)) is not None


class Laser:
    def __init__(
        self,
        x: float,
        y: float,
        img: pygame.Surface,
        vx: float = 0.0,
        vy: float = 0.0,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.img = img
        self.mask = pygame.mask.from_surface(img)

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, window: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        window.blit(self.img, (round(self.x) + offset[0], round(self.y) + offset[1]))

    def off_screen(self) -> bool:
        margin = s.OFF_SCREEN_MARGIN
        return (
            self.y < -margin
            or self.y > s.HEIGHT + margin
            or self.x < -margin
            or self.x > s.WIDTH + margin
        )

    def collision(self, obj) -> bool:
        return collide(self, obj)


class Explosion:
    def __init__(
        self,
        x: float,
        y: float,
        img: pygame.Surface,
        duration: float = s.EXPLOSION_DURATION,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.img = img
        self.duration = duration
        self.elapsed = 0.0

    def update(self, dt: float) -> None:
        self.elapsed += dt

    def draw(self, window: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        window.blit(self.img, (round(self.x) + offset[0], round(self.y) + offset[1]))

    def is_complete(self) -> bool:
        return self.elapsed >= self.duration


class Ship:
    def __init__(
        self,
        x: float,
        y: float,
        health: int,
        ship_img: pygame.Surface,
        laser_img: pygame.Surface | None = None,
        cooldown_duration: float = 0.0,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.health = health
        self.max_health = health
        self.alive = health > 0
        self.ship_img = ship_img
        self.laser_img = laser_img
        self.mask = pygame.mask.from_surface(ship_img)
        self.lasers: list[Laser] = []
        self.cooldown = 0.0
        self.cooldown_duration = cooldown_duration

    def get_width(self) -> int:
        return self.ship_img.get_width()

    def get_height(self) -> int:
        return self.ship_img.get_height()

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.get_width() / 2, self.y + self.get_height() / 2

    def draw(self, window: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        window.blit(self.ship_img, (round(self.x) + offset[0], round(self.y) + offset[1]))
        for laser in self.lasers:
            laser.draw(window, offset)

    def update_cooldown(self, dt: float) -> None:
        if self.cooldown > 0:
            self.cooldown = max(0.0, self.cooldown - dt)

    def start_cooldown(self) -> None:
        self.cooldown = self.cooldown_duration

    def take_damage(self, amount: int) -> bool:
        """Apply damage and return whether the ship is still alive."""
        self.health = max(0, self.health - amount)
        if self.health <= 0:
            self.alive = False
        return self.alive

    def advance_lasers(self, dt: float, target=None, damage: int = 0) -> int:
        """Advance this ship's lasers against one target; return number of hits."""
        self.update_cooldown(dt)
        hits = 0
        remaining: list[Laser] = []
        for laser in self.lasers:
            laser.update(dt)
            if laser.off_screen():
                continue
            if target is not None and target.alive and laser.collision(target):
                target.take_damage(damage)
                hits += 1
                continue
            remaining.append(laser)
        self.lasers = remaining
        return hits


class Player(Ship):
    def __init__(
        self,
        x: float,
        y: float,
        assets: Assets,
        upgrades: dict[str, int] | None = None,
    ) -> None:
        upgraded = upgrades or {}
        super().__init__(
            x,
            y,
            s.player_max_health(upgraded),
            assets.images["player_ship"],
            assets.images["laser"],
        )
        self.weapon_level = 1
        self.shield_timer = 0.0
        self.shield_duration = s.player_shield_duration(upgraded)
        self.bombs = s.player_starting_bombs(upgraded)
        self.magnet_radius = s.player_magnet_radius(upgraded)
        self.laser_damage = s.player_laser_damage(upgraded)
        self.special_active_timer = 0.0
        self.special_cooldown = 0.0

    def move(self, dx: float, dy: float) -> None:
        max_x = s.WIDTH - self.get_width()
        max_y = s.HEIGHT - self.get_height() - s.PLAYER_BOTTOM_MARGIN
        self.x = min(max(0.0, self.x + dx), float(max_x))
        self.y = min(max(0.0, self.y + dy), float(max_y))

    def update_timers(self, dt: float) -> None:
        self.shield_timer = max(0.0, self.shield_timer - dt)
        self.special_active_timer = max(0.0, self.special_active_timer - dt)
        self.special_cooldown = max(0.0, self.special_cooldown - dt)

    @property
    def special_ready(self) -> bool:
        return self.special_cooldown <= 0.0

    def activate_special(self) -> bool:
        if not self.special_ready:
            return False
        self.special_active_timer = s.SPECIAL_LASER_DURATION
        self.special_cooldown = s.SPECIAL_LASER_COOLDOWN
        return True

    def beam_x_range(self) -> tuple[float, float]:
        center_x = self.center[0]
        half_width = s.SPECIAL_LASER_WIDTH / 2
        return center_x - half_width, center_x + half_width

    def apply_powerup(self, kind: str) -> None:
        if kind == "weapon":
            self.weapon_level = min(s.WEAPON_MAX_LEVEL, self.weapon_level + 1)
        elif kind == "shield":
            self.shield_timer = self.shield_duration
        elif kind == "bomb":
            self.bombs = min(s.PLAYER_BOMBS_MAX, self.bombs + 1)
        elif kind == "health":
            self.health = min(self.max_health, self.health + s.POWERUP_HEAL_AMOUNT)
        else:
            raise ValueError(f"Unknown power-up: {kind}")

    def take_damage(self, amount: int) -> bool:
        if self.shield_timer > 0:
            return True
        return super().take_damage(amount)

    def use_bomb(self) -> bool:
        if self.bombs <= 0:
            return False
        self.bombs -= 1
        return True

    def shoot(self) -> bool:
        if self.cooldown > 0:
            return False
        pattern = s.WEAPON_PATTERNS[self.weapon_level]
        speed = s.PLAYER_LASER_SPEED
        half_laser_w = self.laser_img.get_width() / 2
        half_laser_h = self.laser_img.get_height() / 2
        for offset_fraction, angle_deg in pattern:
            x = self.x + self.get_width() * offset_fraction - half_laser_w
            y = self.y - half_laser_h
            angle = math.radians(angle_deg)
            vx = math.sin(angle) * speed
            vy = -math.cos(angle) * speed
            self.lasers.append(Laser(x, y, self.laser_img, vx, vy))
        self.cooldown = s.PLAYER_COOLDOWN
        return True

    def update_lasers(self, dt: float, enemies: list[Ship]) -> list[Ship]:
        """Move player lasers and return enemies hit (one per consumed laser)."""
        self.update_cooldown(dt)
        hit_enemies: list[Ship] = []
        remaining: list[Laser] = []
        for laser in self.lasers:
            laser.update(dt)
            if laser.off_screen():
                continue
            target = next(
                (enemy for enemy in enemies if enemy.alive and laser.collision(enemy)),
                None,
            )
            if target is not None:
                hit_enemies.append(target)
                continue
            remaining.append(laser)
        self.lasers = remaining
        return hit_enemies

    def draw(self, window: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        if self.shield_timer > 0:
            cx = round(self.x + self.get_width() / 2) + offset[0]
            cy = round(self.y + self.get_height() / 2) + offset[1]
            radius = max(self.get_width(), self.get_height()) // 2 + 10
            pygame.draw.circle(window, s.SHIELD_COLOR, (cx, cy), radius, 3)
        super().draw(window, offset)


class Enemy(Ship):
    def __init__(
        self,
        x: float,
        y: float,
        kind: str,
        assets: Assets,
        level: int = 1,
        phase: float = 0.0,
    ) -> None:
        spec = s.ENEMY_SPECS[kind]
        super().__init__(
            x,
            y,
            s.enemy_health(spec.health, level),
            assets.images[spec.image_key],
            assets.images["enemy_laser"],
            cooldown_duration=s.ENEMY_SHOOT_COOLDOWN,
        )
        self.kind = kind
        self.spec = spec
        self.level = level
        self.score_value = spec.score
        self.explosion_img = assets.images[spec.explosion_key]
        self.star_drops = spec.star_drops
        self.star_value = spec.star_value
        self.speed = spec.speed * s.enemy_speed_multiplier(level)
        self.fire_rate = s.enemy_fire_rate(spec.fire_rate, level)
        self.base_x = float(x)
        self.phase = phase
        self.age = 0.0
        self.movement = spec.movement

    def update(self, dt: float, level: int | None = None) -> None:
        self.age += dt
        self.y += self.speed * dt
        if self.movement == "sine":
            amplitude = self.spec.sine_amp
            self.x = self.base_x + math.sin(
                self.age * self.spec.sine_freq + self.phase
            ) * amplitude
            self.x = min(max(0.0, self.x), float(s.WIDTH - self.get_width()))

    def is_off_screen(self) -> bool:
        return self.y > s.HEIGHT

    def _spawn_laser(self, x: float, y: float, vx: float, vy: float) -> None:
        self.lasers.append(Laser(x, y, self.laser_img, vx, vy))

    def shoot(self, target_x: float, target_y: float) -> bool:
        if self.laser_img is None or self.cooldown > 0:
            return False
        bw = self.laser_img.get_width()
        cx = self.x + self.get_width() / 2 - bw / 2
        cy = self.y + self.get_height() * 0.6
        if self.kind == "scout":
            self._spawn_laser(cx, cy, 0.0, s.ENEMY_BULLET_SPEED)
        elif self.kind == "interceptor":
            source_x = self.x + self.get_width() / 2
            source_y = self.y + self.get_height() / 2
            dx = target_x - source_x
            dy = target_y - source_y
            distance = math.hypot(dx, dy)
            if distance > 1e-6:
                vx = dx / distance * s.ENEMY_BULLET_SPEED
                vy = dy / distance * s.ENEMY_BULLET_SPEED
            else:
                vx = 0.0
                vy = s.ENEMY_BULLET_SPEED
            self._spawn_laser(cx, cy, vx, vy)
        elif self.kind == "bomber":
            for angle_deg in (-18.0, 0.0, 18.0):
                angle = math.radians(angle_deg)
                vx = math.sin(angle) * s.ENEMY_BULLET_SPEED
                vy = math.cos(angle) * s.ENEMY_BULLET_SPEED
                self._spawn_laser(cx, cy, vx, vy)
        else:
            return False
        self.start_cooldown()
        return True


class Carrier(Ship):
    def __init__(self, x: float, y: float, assets: Assets) -> None:
        super().__init__(x, y, s.CARRIER_HEALTH, assets.images["mystery_ship"])
        self.score_value = s.CARRIER_SCORE
        self.explosion_img = assets.images["explosion_purple"]
        self.star_drops = s.CARRIER_STAR_DROPS
        self.star_value = s.CARRIER_STAR_VALUE
        self.direction = 1 if x < s.WIDTH / 2 else -1
        self.speed = s.CARRIER_SPEED
        self.fire_rate = 0.0

    def update(self, dt: float, level: int | None = None) -> None:
        self.x += self.direction * self.speed * dt

    def is_off_screen(self) -> bool:
        if self.direction > 0:
            return self.x > s.WIDTH + 20
        return self.x + self.get_width() < -20

    def shoot(self, target_x: float, target_y: float) -> bool:
        return False


class Boss(Ship):
    def __init__(self, x: float, y: float, level: int, assets: Assets) -> None:
        super().__init__(
            x,
            y,
            s.boss_health(level),
            assets.images["boss_ship"],
            assets.images["enemy_laser"],
            cooldown_duration=s.boss_shoot_cooldown(level),
        )
        self.level = level
        self.score_value = s.BOSS_SCORE
        self.explosion_img = assets.images["explosion_blue"]
        self.star_drops = s.BOSS_STAR_DROPS
        self.star_value = s.BOSS_STAR_VALUE
        self.speed = s.boss_speed(level)
        self.bullet_speed = s.boss_bullet_speed(level)
        self.skills = s.boss_skills(level)
        self.skill_index = 0
        self.last_skill = ""
        self.spiral_angle = 0.0
        self.bob_time = 0.0
        self.direction = 1
        self.entering = True
        self.target_y = s.BOSS_Y
        self.enraged = False
        self.pending_summons: list[tuple[str, float, float]] = []
        self.fire_rate = 0.0

    def update(self, dt: float, level: int | None = None) -> None:
        if self.entering:
            self.y += s.BOSS_ENTRY_SPEED * dt
            if self.y >= self.target_y:
                self.y = float(self.target_y)
                self.entering = False
            return
        self.bob_time += dt
        self.x += self.direction * self.speed * dt
        if self.x <= 0:
            self.x = 0.0
            self.direction = 1
        elif self.x + self.get_width() >= s.WIDTH:
            self.x = float(s.WIDTH - self.get_width())
            self.direction = -1
        self.y = self.target_y + math.sin(self.bob_time * 1.6) * 18.0

    def is_off_screen(self) -> bool:
        return False

    def take_damage(self, amount: float) -> bool:
        still_alive = super().take_damage(amount)
        if (
            still_alive
            and not self.enraged
            and self.health <= self.max_health * s.BOSS_ENRAGE_HEALTH_FRACTION
        ):
            self.enraged = True
            self.cooldown_duration *= s.BOSS_ENRAGE_COOLDOWN_MULT
            self.speed *= s.BOSS_ENRAGE_SPEED_MULT
            self.bullet_speed = min(
                self.bullet_speed * s.BOSS_ENRAGE_BULLET_SPEED_MULT,
                s.BOSS_MAX_BULLET_SPEED * 1.2,
            )
        return still_alive

    def _spawn_bullet(self, x: float, y: float, angle: float, speed_scale: float = 1.0) -> None:
        speed = self.bullet_speed * speed_scale
        self.lasers.append(
            Laser(x, y, self.laser_img, math.cos(angle) * speed, math.sin(angle) * speed)
        )

    def shoot(self, target_x: float, target_y: float) -> bool:
        if self.laser_img is None or self.cooldown > 0 or self.entering:
            return False
        skill = self.skills[self.skill_index % len(self.skills)]
        self.skill_index += 1
        self.last_skill = skill
        cx = self.x + self.get_width() / 2 - self.laser_img.get_width() / 2
        cy = self.y + self.get_height() * 0.75
        if skill == "fan":
            count = min(s.BOSS_FAN_BASE_COUNT + (self.level - 1) // 2, 9)
            if self.enraged:
                count = min(count + 2, 11)
            spread = math.radians(38.0)
            for i in range(count):
                factor = 0.0 if count == 1 else (i / (count - 1)) * 2 - 1
                angle = math.pi / 2 + factor * spread
                self._spawn_bullet(cx, cy, angle)
        elif skill == "aimed":
            dx = target_x - cx
            dy = target_y - cy
            base_angle = math.atan2(dy, dx) if (dx or dy) else math.pi / 2
            count = 5 if self.level >= 3 else 3
            if self.enraged:
                count += 2
            spread = 0.32 if count >= 5 else 0.18
            for i in range(count):
                offset = 0.0 if count == 1 else (i / (count - 1) * 2 - 1) * spread
                self._spawn_bullet(cx, cy, base_angle + offset)
        elif skill == "spiral":
            arms = s.BOSS_SPIRAL_BASE_ARMS + (self.level - 1) // 3
            if self.enraged:
                arms += 1
            self.spiral_angle += 0.42
            for i in range(arms):
                angle = self.spiral_angle + i * (2 * math.pi / arms)
                self._spawn_bullet(cx, cy, angle, speed_scale=0.9)
        elif skill == "ring":
            count = s.BOSS_RING_BASE_COUNT + (self.level - 1) // 2
            if self.enraged:
                count += 4
            offset = self.skill_index * 0.17
            for i in range(count):
                angle = offset + i * (2 * math.pi / count)
                self._spawn_bullet(cx, cy, angle, speed_scale=0.85)
        elif skill == "crossfire":
            for wing_x in (self.x + 12, self.x + self.get_width() - 12):
                source_y = self.y + self.get_height() * 0.6
                dx = target_x - wing_x
                dy = target_y - source_y
                base_angle = math.atan2(dy, dx) if (dx or dy) else math.pi / 2
                for delta in (-0.22, 0.0, 0.22):
                    self._spawn_bullet(
                        wing_x - self.laser_img.get_width() / 2,
                        source_y,
                        base_angle + delta,
                    )
        elif skill == "summon":
            count = min(2 + max(0, self.level - s.BOSS_SUMMON_LEVEL) // 3, 5)
            for i in range(count):
                kind = "interceptor" if i % 2 else "scout"
                offset = (i - (count - 1) / 2) * 90
                spawn_x = min(max(40.0, self.x + self.get_width() / 2 + offset), s.WIDTH - 100.0)
                self.pending_summons.append(
                    (kind, spawn_x, self.y + self.get_height() + 10)
                )
        else:
            return False
        self.start_cooldown()
        return True


class PowerUp:
    def __init__(self, x: float, y: float, kind: str, img: pygame.Surface) -> None:
        self.x = float(x)
        self.y = float(y)
        self.kind = kind
        self.img = img
        self.mask = pygame.mask.from_surface(img)

    def update(self, dt: float) -> None:
        self.y += s.POWERUP_FALL_SPEED * dt

    def off_screen(self) -> bool:
        return self.y > s.HEIGHT

    def draw(self, window: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        window.blit(self.img, (round(self.x) + offset[0], round(self.y) + offset[1]))


class Star:
    def __init__(
        self,
        x: float,
        y: float,
        value: int,
        img: pygame.Surface,
        vy: float = s.STAR_FALL_SPEED,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.value = value
        self.img = img
        self.vy = float(vy)
        self.mask = pygame.mask.from_surface(img)

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.img.get_width() / 2, self.y + self.img.get_height() / 2

    def update(self, dt: float, player: Player, magnet_radius: float) -> None:
        sx, sy = self.center
        px, py = player.center
        dx = px - sx
        dy = py - sy
        distance = math.hypot(dx, dy)
        if 0 < distance <= magnet_radius:
            self.x += dx / distance * s.STAR_MAGNET_SPEED * dt
            self.y += dy / distance * s.STAR_MAGNET_SPEED * dt
        else:
            self.y += self.vy * dt

    def distance_to(self, player: Player) -> float:
        sx, sy = self.center
        px, py = player.center
        return math.hypot(px - sx, py - sy)

    def off_screen(self) -> bool:
        return self.y > s.HEIGHT + 20

    def draw(self, window: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        window.blit(self.img, (round(self.x) + offset[0], round(self.y) + offset[1]))
