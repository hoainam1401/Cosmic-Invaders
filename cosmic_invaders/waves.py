"""Deterministic wave layouts for each level."""

from __future__ import annotations

from dataclasses import dataclass

from . import settings as s


@dataclass(frozen=True)
class Spawn:
    kind: str
    x: float
    y: float


@dataclass(frozen=True)
class Wave:
    spawns: tuple[Spawn, ...]
    is_boss: bool = False


def _scout_row(level: int) -> Wave:
    count = min(4 + level, 9)
    spacing = (s.WIDTH - 160) / (count - 1) if count > 1 else 0
    start_x = (s.WIDTH - spacing * (count - 1)) / 2
    spawns = tuple(
        Spawn("scout", start_x + i * spacing, -60 - (i % 2) * 30)
        for i in range(count)
    )
    return Wave(spawns)


def _interceptor_v(level: int) -> Wave:
    count = min(3 + level, 7)
    spacing = 75
    center = s.WIDTH / 2
    spawns = []
    for i in range(count):
        offset = i - (count - 1) / 2
        spawns.append(
            Spawn(
                "interceptor",
                center + offset * spacing - 30,
                -60 - abs(offset) * 45,
            )
        )
    return Wave(tuple(spawns))


def _sine_swarm(level: int) -> Wave:
    count = min(5 + level, 8)
    spacing = (s.WIDTH - 160) / (count - 1)
    spawns = [
        Spawn("interceptor", 80 + i * spacing - 30, -70 - (i % 3) * 25)
        for i in range(count)
    ]
    carrier_x = -80.0 if level % 2 == 1 else s.WIDTH + 80.0
    spawns.append(Spawn("carrier", carrier_x, 150.0))
    return Wave(tuple(spawns))


def _bomber_line(level: int) -> Wave:
    bomber_count = min(2 + level // 2, 4)
    spacing = 190
    center = s.WIDTH / 2
    spawns = []
    for i in range(bomber_count):
        offset = i - (bomber_count - 1) / 2
        spawns.append(
            Spawn(
                "bomber",
                center + offset * spacing - 31,
                -80 - abs(offset) * 40,
            )
        )
    for x in (100.0, s.WIDTH - 150.0):
        spawns.append(Spawn("scout", x, -190.0))
    return Wave(tuple(spawns))


def build_waves(level: int) -> list[Wave]:
    """Build the ordered waves for a level, ending with the boss wave."""
    level = max(1, level)
    waves = [
        _scout_row(level),
        _interceptor_v(level),
        _sine_swarm(level),
        _bomber_line(level),
    ]
    extra_patterns = (_scout_row, _interceptor_v, _bomber_line)
    for i in range(s.waves_for_level(level) - 4):
        extra = extra_patterns[i % len(extra_patterns)](level)
        shifted = tuple(Spawn(spawn.kind, spawn.x, spawn.y - 120) for spawn in extra.spawns)
        waves.append(Wave(shifted))
    waves.append(Wave((Spawn("boss", s.WIDTH / 2, -150.0),), is_boss=True))
    return waves
