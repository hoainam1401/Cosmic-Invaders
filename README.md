# Cosmic Invaders: Sky Assault

[![CI](https://github.com/hoainam1401/cosmic-invaders/actions/workflows/ci.yml/badge.svg)](https://github.com/hoainam1401/cosmic-invaders/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A Sky Force Reloaded–inspired vertical scrolling shoot 'em up built with Python and Pygame.

![Gameplay preview](screenshots/gameplay.gif)

![Title Screen](screenshots/img1.png)
![Gameplay](screenshots/img2.png)
![Boss battle](screenshots/img3.png)

## Features

- **Vertical scrolling shooter**: scrolling starfield, free 2D movement, always-on auto-fire
- **Special piercing laser**: press Space to fire a 1.8s vertical beam that damages every enemy in its column (9s cooldown)
- **Enemy waves and formations**: Scout rows, Interceptor V-formations and sine swarms, Bomber lines, and scale with level
- **Carrier enemies**: cross the screen carrying guaranteed power-ups
- **Boss battles**: every mission ends with a scaling multi-skill boss and health bar; bosses unlock new attack skills by level and enrage at 50% health
- **Power-ups**: Weapon level (changes firing pattern up to 5-way spread), Shield, Bombs, and Repair
- **Mega bomb**: `X` clears enemy bullets and damages every enemy on screen
- **Stars and hangar upgrades**: collect stars from enemies, then spend them in the Hangar on Weapon Damage, Hull, Shield, Bomb Stock, and Star Magnet
- **Mission progression**: persistent profile with high score, stars, best mission, and upgrades saved to `~/.cosmic_invaders/profile.json`
- **Game feel**: delta-time movement, scrolling parallax star layers, screen shake, bomb flash, event-driven audio
- **Full game flow**: mission select menu, pause, in-mission restart, hangar, game over/retry, profile reset with confirmation, mute, resizable letterboxed window

## Requirements

- Python 3.10+
- Pygame 2.5+ (only runtime dependency)

## Installation & Running

```bash
git clone https://github.com/hoainam1401/cosmic-invaders.git
cd cosmic-invaders
pip install -r requirements.txt
python3 main.py
```

You can also run it as a module or install a console script:

```bash
python3 -m cosmic_invaders
# or
pip install -e .
cosmic-invaders
```

## Controls

### Menu
| Action | Keys |
| --- | --- |
| Select mission | Left / Right or A / D |
| Launch | Mouse click, Enter, or Space |
| Mute | M |
| Reset progress | R or click RESET PROGRESS, then confirm |
| Quit | Q, Esc, or window close |

### Gameplay
| Action | Keys |
| --- | --- |
| Move | Arrow keys or WASD |
| Shoot | Automatic (no key needed) |
| Special laser | Space |
| Mega bomb | X or B |
| Pause / resume | Esc or P |
| Restart mission (while paused) | R |
| Mute | M |
| Quit | Q |

### Hangar (between missions)
| Action | Keys |
| --- | --- |
| Buy upgrade | 1–5 or click an upgrade row |
| Launch next mission | Enter, Space, or click LAUNCH |
| Back to menu | Esc |
| Mute | M |
| Quit | Q |

## Enemies, Scoring & Drops

| Enemy | Score | Behavior |
| --- | --- | --- |
| Scout | 20 | Straight descent, straight shot |
| Interceptor | 40 | Sine movement, aimed shot |
| Bomber | 80 | Slow tank, 3-way spread shot |
| Carrier | 60 | Crosses horizontally, drops a power-up |
| Boss | 500 | Enters from top, strafes, cycles unlocked attack skills |

Boss scaling and skills:
- Health, movement speed, bullet speed, and fire rate increase every mission level.
- Skills unlock by level: level 1 — fan + aimed; level 2 — spiral; level 3 — ring; level 4 — crossfire (twin-wing aimed); level 5+ — summon minions (Scouts/Interceptors).
- At 50% health a boss **enrages**: faster movement, faster fire cooldown, faster bullets, and denser volleys.

- Enemies drop **stars** (soft currency): Scout 1×5, Interceptor 2×5, Bomber 3×5, Carrier 1×25, Boss 15×10.
- Enemies have a small chance to drop a power-up; Carriers always drop one.
- Completing a mission awards a star bonus (`50 + 25 × (level - 1)`) plus auto-collects remaining stars.
- Enemy health, speed, and fire rate scale with mission level; bosses gain health and speed per level.
- Health is restored at the start of each mission; in-run weapon level and power-ups reset, while hangar upgrades are permanent.

## Architecture

The code separates simulation from the application layer so gameplay is testable without a display or audio device:

```
main.py                       # thin launcher
cosmic_invaders/
  settings.py                 # constants, enemy specs, weapon patterns, upgrades, boss skills, scaling formulas
  profile.py                  # Profile dataclass and upgrade purchasing logic
  storage.py                  # atomic profile JSON persistence
  assets.py                   # cached images/sounds/fonts, power-up icons, star layers, audio throttling
  entities.py                 # Player, Enemy, Carrier, Boss, Laser, PowerUp, Star, Explosion
  waves.py                    # deterministic per-level wave/formation builder
  events.py                   # Event/EventType emitted by the simulation
  world.py                    # GameWorld: mission simulation, waves, bosses, pickups, scoring
  game.py                     # Game: state machine, input, rendering, HUD, hangar UI, audio
  __main__.py                 # `python3 -m cosmic_invaders` entrypoint
  images/ sounds/ fonts/      # packaged game assets
docs/ARCHITECTURE.md          # layer diagram, frame flow, boss skills, testing and packaging notes
tests/                        # pytest suite (headless via SDL dummy drivers)
screenshots/                  # current screenshots and gameplay preview GIF
```

Design notes:

- `Game` has an explicit state machine: `MENU → PLAYING ↔ PAUSED`, `PLAYING → HANGAR` on mission complete, `PLAYING → GAME_OVER` on death.
- `GameWorld` owns all mutable mission state and takes injected `upgrades`, `level`, and `random.Random`; it never renders or plays audio.
- The simulation emits `Event` objects; `Game` maps them to sounds, screen shake, and the bomb flash.
- All movement, cooldowns, fire rates, explosions, and wave delays use delta-time seconds; `GameWorld.update` clamps `dt` to 0.1s.
- Auto-fire runs in `GameWorld._update_player`; Space is an edge-triggered special request (`PlayerInput.special`) that starts the piercing beam and its cooldown. The beam damages enemies whose x-range overlaps the player column while active.
- Waves are data-driven (`waves.build_waves(level)`) and spawn sequentially with a short delay. After the boss dies, a brief timer lets drops settle before remaining stars are auto-collected and the level finishes.
- Lists are filtered instead of mutated during iteration; a laser is consumed on its first hit.
- Profile writes are atomic (temp file + replace); missing/corrupt profile files fall back to safe defaults.

## Development

```bash
pip install -r requirements-dev.txt
python3 -m pytest                                          # full test suite
python3 -m pytest --cov=cosmic_invaders --cov-report=term-missing  # coverage
python3 -m ruff check .                                    # lint
```

Tests run headlessly: `tests/conftest.py` sets `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy` before initializing pygame. Run a single test with:

```bash
python3 -m pytest tests/test_entities.py::test_single_laser_hits_at_most_one_enemy
```

The suite has 70 tests with ~94% line coverage (CI fails below 85%) covering profile storage and upgrade purchasing, wave generation, enemy/boss/player behavior, boss skills/enrage/summons, shooting patterns, special laser, bombs, power-ups, stars/magnet, audio throttle, world simulation, mission completion, state-machine transitions, and render smoke tests. CI runs lint and tests on Python 3.10 and 3.12.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for layer boundaries, frame flow, simulation details, and design trade-offs.

### Packaging

The package includes its assets and exposes a `cosmic-invaders` console script:

```bash
pip install .
cosmic-invaders
```

A built wheel was verified to contain `images/`, `sounds/`, and `fonts/` and run from an isolated install location. For a standalone executable you can also use PyInstaller:

```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --name CosmicInvaders \
  --add-data "cosmic_invaders/images:cosmic_invaders/images" \
  --add-data "cosmic_invaders/sounds:cosmic_invaders/sounds" \
  --add-data "cosmic_invaders/fonts:cosmic_invaders/fonts" \
  main.py
```

On Windows use `;` instead of `:` in `--add-data`.

## License

MIT - see [LICENSE](LICENSE).
