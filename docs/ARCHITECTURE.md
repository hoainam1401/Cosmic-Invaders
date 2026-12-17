# Architecture

Cosmic Invaders: Sky Assault is a Sky Force Reloaded–inspired vertical shoot 'em up written in Python/Pygame. The central design goal is to keep the game simulation testable and deterministic without a display or audio device, while the application layer owns rendering, input, effects, and audio.

## Layers

```mermaid
flowchart TD
    A[main.py / python -m cosmic_invaders] --> G[Game app layer<br/>game.py]
    G -->|PlayerInput| W[GameWorld simulation<br/>world.py]
    W -->|update dt| E[Entities<br/>entities.py]
    W -->|build level| V[Wave builder<br/>waves.py]
    W -->|config| S[settings.py]
    W -->|Events| G
    G -->|assets/audio| A2[Assets cache<br/>assets.py]
    G -->|render| C[800x800 canvas -> letterboxed window]
    G -->|load/save| P[Profile storage<br/>profile.py + storage.py]
```

| Module | Responsibility |
| --- | --- |
| `settings.py` | Single source of tunables: player/weapon patterns, enemy specs, boss skill/scaling formulas, upgrade specs and progression formulas. |
| `profile.py` | `Profile` dataclass and upgrade purchase rules (`can_buy_upgrade`, `buy_upgrade`). |
| `storage.py` | Atomic JSON persistence for the profile; corrupt/invalid files fall back to defaults. |
| `assets.py` | One-time cached loading of images, sounds, fonts, generated power-up/star icons, parallax star layers, audio throttling/volume. |
| `entities.py` | `Ship` hierarchy, `Player`, `Enemy`, `Carrier`, `Boss`, `Laser`, `Explosion`, `PowerUp`, `Star`, mask collision helper. |
| `waves.py` | Deterministic per-level wave/formation construction (`build_waves(level)`), ending in a boss wave. |
| `events.py` | `EventType`/`Event` values emitted by the simulation for audio, shake, flash, and UI. |
| `world.py` | `GameWorld`: owns all mutable mission state; advances gameplay in delta-time seconds; emits events; never renders or plays audio. |
| `game.py` | `Game`: state machine (`MENU`, `PLAYING`, `PAUSED`, `HANGAR`, `GAME_OVER`), input, rendering, HUD, hangar/menu UI, audio mapping, screen shake, bomb flash, beam rendering, letterboxing. |

## Frame flow

Each frame `Game.run()` does:

1. `Game.handle_events()` — translate SDL events into state/key/mouse actions; edge-triggered bomb (`X`/`B`) and special laser (`Space`) requests; global `Q` quit; `M` mute.
2. `Game.update(dt)` — advance background scroll/timers; when `PLAYING`, poll movement keys, pass `PlayerInput` to `GameWorld.update(dt, input)`, drain simulation events and map them to sounds/shake/flash; detect `level_complete`/`game_over` transitions.
3. `Game.render()` — draw background + parallax stars, entities with optional screen-shake offset, special laser beam, HUD, overlays, then scale the fixed 800x800 canvas into the resizable window with letterboxing.

`GameWorld.update` clamps `dt` to `0.1s` to avoid tunneling after long stalls.

## Simulation details

### Player and weapons

- Movement is free 2D (`PLAYER_SPEED * dt`), clamped to the canvas with a bottom margin for the ship.
- Auto-fire runs every update; `Player.shoot` chooses a pattern from `WEAPON_PATTERNS[weapon_level]` (1–5, with spread angles). A cooldown limits fire rate.
- `Space` is edge-triggered and calls `Player.activate_special()`: starts a 1.8s piercing vertical beam (cooldown 9s). `GameWorld._update_special_laser` deals `SPECIAL_LASER_DPS * dt` to every enemy whose bounding box overlaps the beam column above the player. Damage is fractional/delta-based so it is frame-rate independent.
- `X`/`B` uses a bomb stock: clears every enemy laser and applies `BOMB_DAMAGE` through the same `_damage_enemy` path.
- Shield absorbs damage while active; health/bomb/weapon/shield power-ups mutate only the mission player.

### Enemies, waves, and drops

- `waves.build_waves(level)` produces Scout rows, Interceptor V-formations/sine swarms, a Carrier crossing, Bomber lines, optional extra scaled waves, and a final boss wave.
- `GameWorld` tracks `_wave_index` (next unspawned wave) and `_wave_delay` (pause between cleared waves). Once no waves remain and the boss is dead, `_level_clear_timer` delays completion, auto-collects remaining stars, and emits `LEVEL_COMPLETE`.
- All enemy destruction flows through `_damage_enemy` → `_on_enemy_killed`, which awards score, spawns an explosion, emits events, drops stars, and applies Carrier/normal power-up drop rules.
- Lists are filtered into new lists instead of mutating during iteration; a player laser is consumed on its first hit and `Player.update_lasers` returns hit enemies for the world to damage.

### Boss skills and scaling

`settings.boss_skills(level)` unlocks skills as missions advance:

| Level | Skills |
| --- | --- |
| 1 | `fan`, `aimed` |
| 2 | + `spiral` |
| 3 | + `ring` |
| 4 | + `crossfire` (twin-wing aimed volleys) |
| 5+ | + `summon` (Scouts/Interceptors queued in `pending_summons`, spawned by the world after the enemy update loop) |

Health, movement speed, bullet speed, and shot cooldown scale with level via settings functions. `Boss.take_damage` triggers enrage at 50% health: shorter cooldown, faster movement/bullets, and denser volleys. Bosses bob vertically and bounce horizontally at screen edges.

### Determinism and testability

- `GameWorld` takes an injected `random.Random`; tests seed it. The graphical star layers use a fixed local seed at load time.
- Entities use pixel-perfect `pygame.mask` collision; tests account for transparent sprite corners via a centered-laser helper.
- Tests run under `SDL_VIDEODRIVER=dummy` / `SDL_AUDIODRIVER=dummy` set in `tests/conftest.py` before pygame initialization. A session-scoped `Assets` fixture loads real assets once; each test gets a fresh deterministic `GameWorld`.

## Persistence

`Profile` stores `high_score`, `stars`, `highest_level`, and per-upgrade levels. `storage.save_profile` creates parent directories and writes to a temporary file before `replace()` (atomic on the same filesystem). `load_profile` validates types and clamps/normalizes upgrade levels; unreadable/corrupt data yields a default `Profile()`. The default path is `~/.cosmic_invaders/profile.json`; tests and the screenshot generator inject temporary paths.

## Effects and audio

- The simulation emits `Event`s; `Game` maps `EventType` to sounds, screen-shake strength/duration, and bomb flash.
- `Assets.play` applies per-sound volume and a minimum interval between plays to prevent auto-fire/enemy-shot audio spam, and respects the mute toggle.
- Rendering draws the world with an optional `(dx, dy)` shake offset; `draw(window, offset=(0, 0))` is part of every drawable entity's interface.

## Packaging

Assets live inside the `cosmic_invaders` package (`images/`, `sounds/`, `fonts/`) and are resolved relative to `settings.py`, so the game works regardless of the current working directory. `pyproject.toml` declares the `cosmic-invaders` console script and includes package data; a built wheel was verified to contain assets and run correctly when installed into an isolated target directory.

## Possible next steps

- Split rendering/UI out of `game.py` if it grows further.
- Add typed interfaces for combat entities to allow strict type checking.
- Add difficulty selection or mission modifiers.
- Add controller remapping/volume settings.
