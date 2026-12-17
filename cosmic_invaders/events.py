"""Lightweight events emitted by the simulation for the app layer to consume."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class EventType(Enum):
    PLAYER_SHOOT = auto()
    ENEMY_SHOOT = auto()
    ENEMY_KILLED = auto()
    CARRIER_ENTER = auto()
    CARRIER_KILLED = auto()
    BOSS_ENTER = auto()
    BOSS_SUMMON = auto()
    BOSS_KILLED = auto()
    SHIP_EXPLOSION = auto()
    PLAYER_HIT = auto()
    SPECIAL_LASER = auto()
    POWERUP_COLLECTED = auto()
    BOMB_USED = auto()
    LEVEL_COMPLETE = auto()
    GAME_OVER = auto()


@dataclass(frozen=True)
class Event:
    type: EventType
    payload: object = None
