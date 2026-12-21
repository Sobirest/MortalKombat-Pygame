"""Растровые карточки Ильина. Один атлас: 4 строки × 4 кадра."""
import pygame
from .settings import ASSETS


FRAMES = {
    'idle': (0, 1), 'walk': (2, 4, 3, 5), 'jump': (6, 7),
    'windup': (8,), 'slash': (9, 10, 11), 'cast': (12, 13),
    'hurt': (14,), 'defeated': (15,), 'recover': (11, 0),
}


class BossSprites:
    def __init__(self):
        path = ASSETS / 'characters' / 'ilin' / 'atlas.png'
        self.frames = []
        self.anchors = []
        self.cache = {}
        self.available = False
        try:
            atlas = pygame.image.load(path).convert_alpha()
            width, height = atlas.get_size()
            for i in range(16):
                row, col = divmod(i, 4)
                x, y = col * width // 4, row * height // 4
                rect = pygame.Rect(x, y, (col+1)*width//4-x, (row+1)*height//4-y)
                cell = atlas.subsurface(rect).copy()
                bounds = cell.get_bounding_rect(min_alpha=20)
                if bounds.width < 5 or bounds.height < 5:
                    raise ValueError(f'empty sprite {i}')
                # Центр опоры ног для каждого кадра; при вытянутых мечах центр
                # общего bounding box смещается, но тело остаётся над хитбоксом.
                foot_x = (155,149,143,137,143,164,143,150,148,123,121,137,155,155,143,141)[i]
                self.anchors.append(foot_x * cell.get_width()/313 - bounds.x)
                self.frames.append(cell.subsurface(bounds).copy())
            self.available = True
            # Единственный масштаб для всех кадров, чтобы тело не меняло размер при ударе.
            self.scale = 180 / self.frames[0].get_height()
        except (pygame.error, OSError, ValueError):
            self.frames.clear()
            # Запасной вариант использует существующий растровый портрет, не рисует фигуры.
            try:
                image = pygame.image.load(ASSETS/'characters'/'commentator'/'003.png').convert_alpha()
            except (pygame.error, OSError):
                image = pygame.Surface((1,1), pygame.SRCALPHA)
            self.frames = [image] * 16
            self.anchors = [image.get_width()/2] * 16
            self.scale = 180 / max(1, image.get_height())

    def frame(self, action, animation_time, phase=None):
        frames = FRAMES.get(action, FRAMES['idle'])
        if phase is None:
            position = int(animation_time / (.14 if action == 'walk' else .23)) % len(frames)
        else:
            position = min(len(frames)-1, max(0, int(phase * len(frames))))
        return frames[position]

    def draw(self, screen, foot, action, animation_time, flip=False, perspective=1.0, opacity=255, phase=None):
        idx = self.frame(action, animation_time, phase)
        # Перспектива при выходе из двери меняется плавно, остальные кадры кешируются.
        rounded = round(max(.1, perspective), 2)
        key = (idx, bool(flip), rounded)
        if key not in self.cache:
            frame = self.frames[idx]
            factor = self.scale * rounded
            size = (max(1, round(frame.get_width()*factor)), max(1, round(frame.get_height()*factor)))
            image = pygame.transform.smoothscale(frame,size)
            if flip:
                image = pygame.transform.flip(image,True,False)
            # Кеш ограничен, чтобы переход перспективы не накапливал память.
            if len(self.cache) >= 160:
                self.cache.clear()
            self.cache[key] = image
        image = self.cache[key]
        if opacity != 255:
            image = image.copy()
            image.set_alpha(opacity)
        source_w = self.frames[idx].get_width()
        anchor = self.anchors[idx] * image.get_width() / source_w
        if flip:
            anchor = image.get_width() - anchor
        rect = image.get_rect(topleft=(round(foot[0]-anchor),round(foot[1]-image.get_height())))
        screen.blit(image, rect)
        return rect
