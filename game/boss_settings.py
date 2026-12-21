"""Настройки босса и их локальное сохранение (без зависимости от Pygame)."""
from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path


@dataclass(frozen=True)
class BossSettings:
    health: int = 650
    sword_damage: int = 23
    magic_damage: int = 28
    speed: int = 5
    attack_interval: int = 11  # десятые доли секунды
    magic_interval: int = 50
    evade: bool = True
    intro: bool = True


# Название, минимум, максимум, шаг. Для флагов используется переключатель.
OPTIONS = (
    ('health', 'Здоровье (HP)', 100, 3000, 50),
    ('sword_damage', 'Урон мечами', 1, 100, 1),
    ('magic_damage', 'Урон магией (0 — выкл.)', 0, 100, 1),
    ('speed', 'Скорость движения', 1, 15, 1),
    ('attack_interval', 'Интервал ударов (с)', 8, 50, 1),
    ('magic_interval', 'Интервал магии (с)', 15, 150, 5),
    ('evade', 'Уклонение от снарядов', 0, 1, 1),
    ('intro', 'Сцена выхода через дверь', 0, 1, 1),
)
PRESETS = (
    ('ЛЁГКИЙ', BossSettings(350, 12, 14, 3, 18, 75, False)),
    ('ОБЫЧНЫЙ', BossSettings()),
    ('СЛОЖНЫЙ', BossSettings(1000, 35, 40, 8, 9, 30, True)),
)


def validated(data):
    defaults = BossSettings()
    values = {}
    if not isinstance(data, dict):
        return defaults
    for name, _, lo, hi, _ in OPTIONS:
        default = getattr(defaults, name)
        value = data.get(name, default)
        if isinstance(default, bool):
            values[name] = value if type(value) is bool else default
        else:
            values[name] = max(lo, min(hi, value)) if type(value) is int else default
    return BossSettings(**values)


def change(settings, index, direction):
    name, _, lo, hi, step = OPTIONS[index]
    value = getattr(settings, name)
    value = not value if isinstance(value, bool) else max(lo, min(hi, value + direction * step))
    return replace(settings, **{name: value})


def settings_path():
    return Path.home() / '.mortal_kombat_pygame' / 'boss_settings.json'


def load_settings(path=None):
    path = Path(path) if path is not None else settings_path()
    try:
        return validated(json.loads(path.read_text(encoding='utf-8')))
    except (OSError, ValueError):
        return BossSettings()


def save_settings(settings, path=None):
    path = Path(path) if path is not None else settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)
