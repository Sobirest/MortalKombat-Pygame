import pygame
from .settings import FRAME_MS

ACTIONS = ('idle', 'walk', 'jump', 'attack1', 'attack2', 'hurt', 'death', 'taunt')


def load_animations(character):
    if character.id == 'ilin':
        from .boss_sprites import BossSprites, FRAMES
        sprites = BossSprites()
        mapping = dict(idle='idle',walk='walk',jump='jump',attack1='slash',attack2='windup',hurt='hurt',death='defeated',taunt='cast')
        size = character.sprite_size * character.scale
        foot = (character.offset[0]*character.scale+character.hitbox[0]//2,
                character.offset[1]*character.scale+character.hitbox[1])
        result = {}
        for action, pose in mapping.items():
            result[action] = []
            for index in range(len(FRAMES[pose])):
                canvas = pygame.Surface((size,size),pygame.SRCALPHA)
                sprites.draw(canvas,foot,pose,0,phase=index/len(FRAMES[pose]))
                result[action].append(canvas)
        return result
    # Отдельные PNG имеют приоритет над исходным спрайт-листом.
    sheet = None
    if character.sprite_sheet:
        try:
            sheet = pygame.image.load(character.sprite_sheet).convert_alpha()
        except (pygame.error, OSError):
            pass
    size = character.sprite_size * character.scale
    animations = {}
    for row, action in enumerate(ACTIONS):
        frames = []
        for file in sorted((character.images / action).glob('*.png')):
            try:
                image = pygame.image.load(file).convert_alpha()
                frames.append(pygame.transform.scale(image, (size, size)))
            except (pygame.error, OSError):
                pass
        if not frames and sheet and row < len(character.sprite_steps):
            for col in range(character.sprite_steps[row]):
                rect = pygame.Rect(col * character.sprite_size, row * character.sprite_size,
                                   character.sprite_size, character.sprite_size)
                if sheet.get_rect().contains(rect):
                    frames.append(pygame.transform.scale(sheet.subsurface(rect), (size, size)))
        if not frames:
            frames = animations.get('idle', [])
        if not frames:
            image = pygame.Surface((size, size), pygame.SRCALPHA)
            x, y = (value * character.scale for value in character.offset)
            pygame.draw.rect(image, character.color, (x, y, *character.hitbox), border_radius=15)
            pygame.draw.circle(image, (240, 210, 175), (x + character.hitbox[0] // 2, y + 25), 22)
            frames = [image]
        animations[action] = frames
    return animations


class Animation:
    def __init__(self, frames, durations=None):
        self.frames = frames
        self.durations = durations or FRAME_MS
        self.action = 'idle'
        self.index = 0
        self.updated = pygame.time.get_ticks()

    def set(self, action):
        if action != self.action:
            self.action, self.index = action, 0
            self.updated = pygame.time.get_ticks()

    def update(self):
        now = pygame.time.get_ticks()
        finished = False
        if now - self.updated >= self.durations.get(self.action, 100):
            self.updated = now
            self.index += 1
            if self.index >= len(self.frames[self.action]):
                finished = True
                self.index = len(self.frames[self.action]) - 1 if self.action == 'death' else 0
        return finished

    @property
    def image(self):
        return self.frames[self.action][self.index]
