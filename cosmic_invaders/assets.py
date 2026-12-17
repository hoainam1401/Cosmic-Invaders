"""Cached loading of images, sounds, fonts, and generated icons/star layers."""

from __future__ import annotations

import random

import pygame

from . import settings as s

SOUND_FILES = {
    "enemy_killed": "invaderkilled.wav",
    "mystery_enter": "mysteryentered.wav",
    "mystery_killed": "mysterykilled.wav",
    "ship_explosion": "shipexplosion.wav",
    "enemy_shoot": "shoot.wav",
    "player_shoot": "shoot2.wav",
}

SOUND_VOLUMES = {
    "enemy_killed": 0.65,
    "mystery_enter": 0.6,
    "mystery_killed": 0.65,
    "ship_explosion": 0.7,
    "enemy_shoot": 0.28,
    "player_shoot": 0.35,
}

SOUND_MIN_INTERVAL_MS = {
    "player_shoot": 90,
    "enemy_shoot": 75,
    "enemy_killed": 35,
    "ship_explosion": 60,
    "mystery_killed": 60,
    "mystery_enter": 120,
}

IMAGE_FILES = {
    "player_ship": "ship.png",
    "laser": "laser.png",
    "enemy_laser": "enemylaser.png",
    "mystery_ship": "mystery.png",
    "enemy_purple": "enemy1_1.png",
    "enemy_blue": "enemy2_1.png",
    "enemy_green": "enemy3_1.png",
    "explosion_purple": "explosionpurple.png",
    "explosion_blue": "explosionblue.png",
    "explosion_green": "explosiongreen.png",
}


class Assets:
    """Load each asset once. Requires an initialized display for convert_alpha()."""

    def __init__(self) -> None:
        self.images: dict[str, pygame.Surface] = {}
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.muted = False
        self._fonts: dict[int, pygame.font.Font] = {}
        self._powerup_surfaces: dict[str, pygame.Surface] = {}
        self._last_played_ms: dict[str, int] = {}
        self.star_layers: list[pygame.Surface] = []
        self._star_surface: pygame.Surface | None = None
        self._load_images()
        self._load_sounds()
        self._build_star_layers()

    def _load_scaled(self, filename: str, scale: float) -> pygame.Surface:
        image = pygame.image.load(str(s.IMAGES_DIR / filename)).convert_alpha()
        width = max(1, int(image.get_width() * scale))
        height = max(1, int(image.get_height() * scale))
        return pygame.transform.scale(image, (width, height))

    def _load_images(self) -> None:
        self.images["background"] = pygame.transform.scale(
            pygame.image.load(str(s.IMAGES_DIR / "background.jpg")).convert(),
            (s.WIDTH, s.HEIGHT),
        )
        for key, filename in IMAGE_FILES.items():
            if key.startswith("explosion_"):
                scale = s.EXPLOSION_SCALE
            elif key in ("player_ship", "laser", "enemy_laser"):
                scale = 1.0
            else:
                scale = s.ENEMY_SCALE
            self.images[key] = self._load_scaled(filename, scale)
        self.images["boss_ship"] = self._load_scaled("enemy2_1.png", s.BOSS_SCALE)

    def _load_sounds(self) -> None:
        if not pygame.mixer.get_init():
            return
        for key, filename in SOUND_FILES.items():
            try:
                self.sounds[key] = pygame.mixer.Sound(str(s.SOUNDS_DIR / filename))
            except pygame.error:
                pass

    def _build_star_layers(self) -> None:
        rng = random.Random(2024)
        layer_specs = (
            (55, (1, 2), (90, 160)),
            (32, (2, 3), (150, 210)),
            (16, (3, 4), (200, 255)),
        )
        for count, size_range, alpha_range in layer_specs:
            surface = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
            for _ in range(count):
                x = rng.randrange(s.WIDTH)
                y = rng.randrange(s.HEIGHT)
                radius = rng.randint(*size_range)
                alpha = rng.randint(*alpha_range)
                pygame.draw.circle(surface, (230, 240, 255, alpha), (x, y), radius)
            self.star_layers.append(surface)

    def font(self, size: int) -> pygame.font.Font:
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(
                str(s.FONTS_DIR / "space_invaders.ttf"), size
            )
        return self._fonts[size]

    def powerup_surface(self, kind: str) -> pygame.Surface:
        if kind not in self._powerup_surfaces:
            size = s.POWERUP_SIZE
            surface = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(
                surface, s.POWERUP_COLORS[kind], (size // 2, size // 2), size // 2 - 2
            )
            pygame.draw.circle(
                surface, s.WHITE, (size // 2, size // 2), size // 2 - 2, 2
            )
            letter = self.font(18).render(s.POWERUP_LABELS[kind], True, s.BLACK)
            surface.blit(letter, letter.get_rect(center=(size // 2, size // 2)))
            self._powerup_surfaces[kind] = surface
        return self._powerup_surfaces[kind]

    def star_surface(self) -> pygame.Surface:
        if self._star_surface is None:
            size = s.STAR_SIZE
            surface = pygame.Surface((size, size), pygame.SRCALPHA)
            center = (size // 2, size // 2)
            pygame.draw.circle(surface, (255, 214, 102, 255), center, size // 2 - 1)
            pygame.draw.circle(surface, (255, 255, 230, 255), center, max(1, size // 5))
            self._star_surface = surface
        return self._star_surface

    def play(self, name: str) -> None:
        if self.muted:
            return
        sound = self.sounds.get(name)
        if sound is None:
            return
        now = pygame.time.get_ticks()
        interval = SOUND_MIN_INTERVAL_MS.get(name, 0)
        if now - self._last_played_ms.get(name, -10_000) < interval:
            return
        self._last_played_ms[name] = now
        sound.set_volume(SOUND_VOLUMES.get(name, 0.7))
        sound.play()

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted and pygame.mixer.get_init():
            pygame.mixer.stop()
        return self.muted
