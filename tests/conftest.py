"""Shared pytest fixtures. Forces SDL dummy drivers so tests run headless."""

import os
import random

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


@pytest.fixture(scope="session")
def pygame_display():
    pygame.init()
    pygame.display.set_mode((800, 800))
    yield
    pygame.quit()


@pytest.fixture(scope="session")
def assets(pygame_display):
    from cosmic_invaders.assets import Assets

    return Assets()


@pytest.fixture
def world(assets):
    from cosmic_invaders.world import GameWorld

    return GameWorld(assets, rng=random.Random(0))
