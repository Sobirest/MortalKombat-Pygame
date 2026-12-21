"""Данные бойцов. Новый боец добавляется одной записью в реестр."""
from dataclasses import dataclass, field
from pathlib import Path

from .settings import ASSETS, FRAME_MS


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    images: Path
    portrait: Path
    sprite_sheet: Path | None = None
    sprite_steps: tuple[int, ...] = ()
    frame_ms: dict[str, int] = field(default_factory=lambda: dict(FRAME_MS))
    speed: int = 5
    hitbox: tuple[int, int] = (80, 180)
    sprite_size: int = 100
    scale: int = 4
    offset: tuple[int, int] = (50, 23)
    sounds: tuple[str, str] = ('punch.mp3', 'punch.mp3')
    taunt_frame_ms: int = 150
    taunt_cooldown_ms: int = 3000
    health: int = 200
    damage: tuple[int, int] = (20, 10)
    color: tuple[int, int, int] = (200, 120, 80)


def character(id, name, **kwargs):
    images = ASSETS / 'characters' / id
    return Character(id=id, name=name, images=images, portrait=images / 'portrait.png', **kwargs)


CHARACTERS = {
    'player2': character('player2', 'Гриша Попов',
        sprite_sheet=ASSETS / 'images' / 'horseman' / 'Sprites' / 'horseman.png',
        sprite_steps=(3, 3, 1, 6, 6, 2, 5), sounds=('sword.wav', 'magic.wav')),
    'player3': character('player3', 'Глеб Шимин', color=(90, 150, 220)),
    'player1': character('player1', 'Егор Морозов',
        sprite_sheet=ASSETS / 'images' / 'shaggy' / 'Sprites' / 'shaggy.png',
        sprite_steps=(6, 5, 3, 6, 3, 2, 3)),
}

# Скрытый боец; обычный реестр не меняется.
SECRET_ILIN = character('ilin', 'Ильин', health=240, damage=(23, 16), sounds=('sword.wav','sword.wav'))
