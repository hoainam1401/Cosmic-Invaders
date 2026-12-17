import pygame

from cosmic_invaders import settings as s
from cosmic_invaders.assets import SOUND_MIN_INTERVAL_MS, SOUND_VOLUMES


def test_assets_cache_fonts_icons_stars_and_layers(assets):
    assert assets.font(20) is assets.font(20)
    assert assets.font(20) is not assets.font(24)
    assert len(assets.star_layers) == len(s.STAR_LAYER_SPEEDS)
    assert assets.star_surface() is assets.star_surface()
    for kind in s.POWERUP_TYPES:
        surface = assets.powerup_surface(kind)
        assert surface is assets.powerup_surface(kind)
        assert surface.get_size() == (s.POWERUP_SIZE, s.POWERUP_SIZE)


def test_audio_play_applies_volume_and_throttles(assets, monkeypatch):
    calls = []

    class FakeSound:
        def set_volume(self, volume):
            calls.append(("volume", volume))

        def play(self):
            calls.append(("play",))

    fake = FakeSound()
    monkeypatch.setitem(assets.sounds, "player_shoot", fake)
    monkeypatch.setattr(assets, "muted", False)
    ticks = {"now": 1000}
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: ticks["now"])
    assets._last_played_ms.clear()

    assets.play("player_shoot")
    assets.play("player_shoot")
    assert calls.count(("play",)) == 1
    assert ("volume", SOUND_VOLUMES["player_shoot"]) in calls

    ticks["now"] += SOUND_MIN_INTERVAL_MS["player_shoot"]
    assets.play("player_shoot")
    assert calls.count(("play",)) == 2

    monkeypatch.setattr(assets, "muted", True)
    ticks["now"] += 1000
    assets.play("player_shoot")
    assert calls.count(("play",)) == 2
