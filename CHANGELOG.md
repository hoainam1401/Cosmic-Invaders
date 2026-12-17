# Changelog

## 2.2.0 - Packaging, coverage, docs, and presentation polish

- Moved `images/`, `sounds/`, and `fonts/` into the `cosmic_invaders` package and updated asset resolution; built wheel/console script verified with packaged assets from an isolated install.
- Added `[build-system]`, setuptools package-data configuration, and synced package version metadata.
- Added `pytest-cov` to dev dependencies and CI coverage reporting with a minimum coverage threshold.
- Added audio volume + per-sound throttling to prevent auto-fire/enemy-shot sound spam.
- Added `docs/ARCHITECTURE.md` with layer diagram, frame flow, boss skills, testing, persistence, and packaging notes.
- Replaced stale screenshots with current renders and added `screenshots/gameplay.gif` preview.
- Added tests for asset caching and audio throttling/volume; 70 tests with ~94% line coverage.

## 2.1.2 - Reset progress and restart mission

- Added a clickable **RESET PROGRESS** button on the menu (key `R`), requiring confirmation (click again / press `R`, `Esc` cancels) before clearing high score, stars, best mission, and upgrades.
- Added `R: restart mission` from the pause screen (restarts current mission fresh, keeps profile upgrades).
- Expanded tests to cover reset confirmation/cancel and pause restart; updated README/AGENTS.

## 2.1.1 - Quick quit key

- Added global `Q` key to quit the game from any state (menu, gameplay, pause, hangar, game over).
- Updated on-screen control hints, README, and tests.

## 2.1.0 - Auto-fire, special laser, harder multi-skill bosses

### Controls & player
- Auto-fire is always on; no need to hold Space to shoot.
- Space now triggers a special piercing vertical laser beam (1.8s active, 9s cooldown) that damages all enemies and bosses in the player's column.
- Added laser beam rendering and HUD status (READY / ACTIVE / cooldown).
- Updated menu controls text for auto-fire and the special laser.

### Bosses
- Boss health, speed, bullet speed, and fire rate now scale harder per mission level.
- Boss skills unlock by level: Level 1 fan + aimed; Level 2 spiral; Level 3 ring; Level 4 crossfire wing volleys; Level 5+ summons minion waves.
- Bosses enrage at 50% health: faster movement, shorter cooldowns, faster bullets, and denser volleys; HUD shows `BOSS - ENRAGED`.
- Added boss bobbing movement, `BOSS_SUMMON` events, and per-skill attack state.

### Tests & docs
- Expanded test suite to 64 tests covering auto-fire, special laser piercing/cooldown, boss skill unlocks, enrage, summons, and rendering.
- Updated README and AGENTS.md for the new controls and boss behavior.

## 2.0.0 - Sky Assault edition

### Gameplay (Sky Force Reloaded-inspired)
- Converted to a vertical scrolling shoot 'em up with scrolling star layers, free 2D movement, and hold-to-fire weapons.
- Added data-driven enemy waves and formations: Scout rows, Interceptor V-formations and sine swarms, Bomber lines, and Carriers.
- Added a multi-phase boss at the end of every mission with fan/aimed bullet patterns and a boss health bar.
- Added weapon-level power-ups with five firing patterns up to 5-way spread, plus Shield, Bomb Stock, and Repair pickups.
- Added collectible stars, star magnet mechanics, and an escalating star drop economy.
- Added a mega bomb (`X`/`B`) that clears enemy bullets and damages all enemies, with screen flash and shake.
- Added a Hangar between missions with permanent upgrades: Weapon Damage, Hull, Shield duration, Bomb Stock, and Star Magnet.
- Added persistent player profile (high score, stars, highest unlocked mission, upgrades) with mission select menu.
- Enemies now scale health, speed, and fire rate by mission level; bosses scale health and speed.

### Engineering
- Added `waves.py` (deterministic wave layouts) and `profile.py` (profile + upgrade purchasing logic).
- Rewrote `storage.py` for atomic profile JSON persistence with safe fallback on corrupt/invalid data.
- Rewrote `world.py`/`entities.py`/`game.py` with generalized `(vx, vy)` lasers, damage drops, boss lifecycle, and new app states (`MENU`, `PLAYING`, `PAUSED`, `HANGAR`, `GAME_OVER`).
- Expanded pytest suite to 57 tests covering profile/upgrades, waves, entities/enemy patterns, stars/magnet, bombs, missions, state transitions, and render smoke tests.

## 1.0.0

### Architecture
- Split the single-file script into the `cosmic_invaders` package with separate simulation, application, asset, and storage layers.
- Removed module-level side effects and global mutable state; `main.py` is now a thin launcher.
- Added event-driven audio and screen shake, plus a `GameWorld` API that accepts injected RNG and timing.

### Gameplay
- Added delta-time movement, cooldowns, fire rates, and explosion timers (fixes refresh-rate dependence).
- Added power-ups: rapid fire, triple shot, and shield.
- Added a boss every 5th level and level-based enemy speed scaling.
- Fixed projectile/mystery interaction bugs caused by mutating lists while iterating.
- Fixed menu and game-over font sizes that were silently stuck at 30px.
- Added pause, restart, mute toggle, clearer menu labels, and enemy names.

### Engineering
- Added persistent high scores with corruption-safe JSON storage.
- Added resizable window with aspect-preserving letterbox scaling.
- Added pytest suite, ruff configuration, GitHub Actions CI, requirements files, `.gitignore`, and MIT license.
- Removed tracked `.DS_Store`.
