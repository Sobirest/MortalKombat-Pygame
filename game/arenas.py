"""Сезонные фоны с единым масштабированием и запасным изображением."""
import pygame
from .settings import ASSETS, WIDTH, HEIGHT


class SeasonalArena:
    def __init__(self, fallback):
        self.backgrounds = []
        self.transforms = []
        for season in ('summer', 'winter'):
            try:
                image = pygame.image.load(ASSETS / 'backgrounds' / f'arena_{season}.png').convert()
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

    def background(self, number):
        return self.backgrounds[(number - 1) % 2]

    def transform(self, number):
        return self.transforms[(number - 1) % 2]
