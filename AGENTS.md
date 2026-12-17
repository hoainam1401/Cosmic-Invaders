# AGENTS.md - Cosmic Invaders (Sky Assault)

Pygame vertical scrolling shoot 'em up (Sky Force-style). Package `cosmic_invaders/`, thin launcher `main.py`, no build step.

## Commands
- **Run**: `python3 main.py` or `python3 -m cosmic_invaders`
- **Tests**: `python3 -m pytest` (headless; `tests/conftest.py` sets SDL dummy drivers)
- **Coverage**: `python3 -m pytest --cov=cosmic_invaders --cov-report=term-missing` (CI enforces ≥85%)
- **Single test**: `python3 -m pytest tests/test_world.py::test_name`
- **Lint**: `python3 -m ruff check .`
- **Compile check**: `python3 -m compileall -q cosmic_invaders main.py`
- **Dev deps**: `pip install -r requirements-dev.txt` (runtime: `pip install -r requirements.txt`)

## Architecture (keep boundaries)
- `world.py` (`GameWorld`) owns all mutable mission simulation state (player, enemies, waves, stars, powerups, explosions) and update logic; it must not render or play audio. It emits `Event`s consumed by `game.py`.
- `waves.py` builds deterministic per-level waves (`Spawn`, `Wave`, `build_waves(level)`), ending with a boss wave; wave/spawn sequence changes belong here.
- `game.py` (`Game`) is the app layer: `AppState` (`MENU`, `PLAYING`, `PAUSED`, `HANGAR`, `GAME_OVER`), input, rendering, HUD, hangar UI, audio, screen shake, bomb flash, special laser beam rendering, letterbox scaling.
- `entities.py` holds `Ship`, `Player`, `Enemy`, `Carrier`, `Boss`, `Laser`, `Explosion`, `PowerUp`, `Star`, and mask `collide()`. Entities take `Assets`; `Player` reads upgrade levels from `settings.py` helper functions. `Player.update_lasers` returns enemies hit; `GameWorld` applies damage/scoring/drops.
- `settings.py` is the single source for tunables, `ENEMY_SPECS`, `WEAPON_PATTERNS`, `UPGRADES`, boss skill/scaling formulas (`boss_health`, `boss_speed`, `boss_shoot_cooldown`, `boss_bullet_speed`, `boss_skills`), and level formulas (`level_clear_bonus`, `waves_for_level`). Put new constants there.
- `profile.py` owns `Profile` + upgrade buying; `storage.py` persists it atomically to `~/.cosmic_invaders/profile.json` (injectable path for tests). `Game(profile_path=...)` in tests must point at `tmp_path`.
- `assets.py` loads images/sounds/fonts once from package directories (`cosmic_invaders/images`, `sounds`, `fonts` resolved via `settings.PACKAGE_DIR`), builds generated power-up icons and star layers, and throttles/sets volume in `play()`. `pygame.display.set_mode` must happen before constructing `Assets` (convert_alpha requires a display). Fonts are cached by size via `assets.font(size)`.
- Assets live inside the package for wheel/console-script installs (`pyproject.toml` package data; `cosmic-invaders` script). See `docs/ARCHITECTURE.md` for detailed layer/frame flow; keep it in sync with architecture changes.

## Gameplay invariants & gotchas
- All gameplay timing is delta-time seconds; never per-frame constants. `GameWorld.update` clamps `dt` to 0.1s.
- **Auto-fire is always on**: `GameWorld._update_player` calls `player.shoot()` every update; `PlayerInput` has no `shoot` field. Space is edge-triggered (`PlayerInput.special`) to call `player.activate_special()`, starting `special_active_timer`/`special_cooldown`. `_update_special_laser` deals `SPECIAL_LASER_DPS * dt` to every enemy overlapping the player's vertical beam column. Keep this damage path fractional/delta-based and emit `EventType.SPECIAL_LASER`.
- Laser velocities are `(vx, vy)`; `Laser.update(dt)` takes only `dt`. Use `math` for aimed/fan patterns; laser `off_screen()` uses `settings.OFF_SCREEN_MARGIN`.
- `Player.shoot` patterns come from `WEAPON_PATTERNS[weapon_level]` (offset fraction of ship width, angle degrees from straight up). `Player.update_lasers(dt, enemies)` consumes a laser on its first hit and returns hit enemies; do not kill enemies inside it.
- `GameWorld._damage_enemy` is the single path for damage -> death -> score/explosion/stars/powerup/events. Bosses also drop stars; Carriers guarantee a power-up; normal enemies use `POWERUP_DROP_CHANCE`.
- Boss skills cycle in `Boss.skills` order (`boss_skills(level)` unlocks: level 1 fan/aimed, 2 spiral, 3 ring, 4 crossfire, 5+ summon). `Boss.shoot` sets `last_skill` and queues `pending_summons`; `GameWorld._update_enemies` spawns summoned enemies after the loop and emits `BOSS_SUMMON`. `Boss.take_damage` triggers enrage at `BOSS_ENRAGE_HEALTH_FRACTION` (faster cooldown/speed/bullets, denser volleys).
- Wave lifecycle: `_wave_index` points at the next unspawned wave; when `enemies` is empty, `_wave_delay` counts down before spawning the next wave. After the final wave (boss) is cleared, `_level_clear_timer` delays, then remaining stars are auto-collected and `level_complete` is set. Preserve this when adding wave logic.
- Bomb input is edge-triggered in `Game` (`_bomb_requested` set on X/B keydown, cleared after one update); `GameWorld` clears enemy lasers and applies `BOMB_DAMAGE` to all enemies. Special input is edge-triggered the same way via `_special_requested` on Space keydown. `Q` is a global quit key in `Game._handle_key` (`self.running = False`) from any state.
- Reset flows live in `Game`: menu `R`/`MENU_RESET_RECT` toggles `_reset_confirm_pending` and calls `_reset_profile()` (new `Profile()` saved to disk) only on confirmation; Escape cancels. Paused `R` calls `start_level(current_level)` for a fresh mission while keeping profile upgrades.
- `GameWorld` takes injected `rng`; avoid module-level `random` calls in simulation so tests stay deterministic.
- Avoid mutating lists while iterating; filter into a new list.
- Pixel-mask tests need a `centered_laser` helper: placing a laser at an enemy's top-left corner fails because sprite corners are transparent.
- Headless tests: set `SDL_VIDEODRIVER=dummy` / `SDL_AUDIODRIVER=dummy` before `pygame.init()` (already in conftest). Tests share a session `assets` fixture and make fresh `world` fixtures per test.
