"""Run the game with `python3 -m cosmic_invaders` or `python3 main.py`."""

from .game import Game


def main() -> None:
    Game().run()


if __name__ == "__main__":
    main()
