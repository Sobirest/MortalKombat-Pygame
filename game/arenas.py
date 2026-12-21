"""Сезонные фоны с единым масштабированием и запасным изображением."""
import pygame
from .settings import ASSETS, WIDTH, HEIGHT


class SeasonalArena:
    def __init__(self, fallback):
        self.backgrounds = []
        self.transforms = []
        self.boss_backgrounds = []
        self.boss_transforms = []
        for season in ('summer', 'winter'):
            try:
                image = pygame.image.load(ASSETS / 'backgrounds' / f'arena_{season}.png').convert()
                # Для босса показываем исходную панораму целиком, не уменьшая бойцов.
                # Недостающие полосы не растягивают здание: продолжаем края неба/двора.
                wide_scale = min(WIDTH / image.get_width(), HEIGHT / image.get_height())
                wide_size = (round(image.get_width() * wide_scale), round(image.get_height() * wide_scale))
                wide = pygame.transform.smoothscale(image, wide_size)
                wide_offset = ((WIDTH - wide_size[0]) // 2, (HEIGHT - wide_size[1]) // 2)
                wide_canvas = pygame.Surface((WIDTH, HEIGHT)).convert()
                # Продлеваем только крайние участки неба и земли. Центральная
                # панорама с дверью и окном сохраняет геометрию без искажений.
                wx, wy = wide_offset
                wide_canvas.blit(wide, wide_offset)
                if wy > 0:
                    top = max(1, min(30, wide_size[1] // 4))
                    bottom = max(1, min(70, wide_size[1] // 4))
                    lower_gap = HEIGHT - wy - wide_size[1]
                    wide_canvas.blit(pygame.transform.smoothscale(
                        wide.subsurface((0, 0, wide_size[0], top)), (wide_size[0], wy + top)), (wx, 0))
                    wide_canvas.blit(pygame.transform.smoothscale(
                        wide.subsurface((0, wide_size[1]-bottom, wide_size[0], bottom)),
                        (wide_size[0], lower_gap + bottom)), (wx, HEIGHT-lower_gap-bottom))
                if wx > 0:
                    # Резервный вариант для портретной картинки.
                    left = wide_canvas.subsurface((wx, 0, 1, HEIGHT))
                    right = wide_canvas.subsurface((wx+wide_size[0]-1, 0, 1, HEIGHT))
                    wide_canvas.blit(pygame.transform.scale(left, (wx, HEIGHT)), (0, 0))
                    right_gap = WIDTH - wx - wide_size[0]
                    if right_gap:
                        wide_canvas.blit(pygame.transform.scale(right, (right_gap, HEIGHT)), (WIDTH-right_gap, 0))
                self.boss_backgrounds.append(wide_canvas)
                self.boss_transforms.append((wide_scale, wide_offset))
                scale = max(WIDTH / image.get_width(), HEIGHT / image.get_height())
                size = (round(image.get_width() * scale), round(image.get_height() * scale))
                image = pygame.transform.smoothscale(image, size)
                offset = ((WIDTH - size[0]) // 2, (HEIGHT - size[1]) // 2)
                canvas = pygame.Surface((WIDTH, HEIGHT)).convert()
                canvas.blit(image, offset)
                self.backgrounds.append(canvas)
                self.transforms.append((scale, offset))
            except (pygame.error, OSError):
                self.backgrounds.append(fallback)
                self.transforms.append((1, (0, 0)))
                self.boss_backgrounds.append(fallback)
                self.boss_transforms.append((1, (0, 0)))

    def background(self, number):
        return self.backgrounds[(number - 1) % 2]

    def transform(self, number):
        return self.transforms[(number - 1) % 2]

    def boss_background(self, number):
        return self.boss_backgrounds[(number - 1) % 2]

    def boss_transform(self, number):
        return self.boss_transforms[(number - 1) % 2]

    def boss_point(self, number, point):
        """Перенос точки обычного кадра в панораму через координаты исходника."""
        scale, offset = self.transform(number)
        wide_scale, wide_offset = self.boss_transform(number)
        return tuple(round((p - o) / scale * wide_scale + w)
                     for p, o, w in zip(point, offset, wide_offset))
