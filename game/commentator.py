"""Декоративный комментатор и его неблокирующие реплики."""
import random
import pygame
from .audio import ShuffleBag
from .settings import ASSETS, WIDTH, HEIGHT

LINES = (
    'Я вас учу!', 'Вот введут закон...',
    'Илюша, подводишь. хорошое еврейское имя!',
    'Ты помогать пришёл или топить?', 'Илюша, пауза затянулась.',
    'Я вас,  сейчас спущусь удовлетворю.', 'Вы же патриоты-интеллигенты!',
    'Я вас хорошему учу!', 'За Настеньку дерётесь?',
)


class Commentator:
    def __init__(self):
        self.frames = []
        for path in sorted((ASSETS / 'characters' / 'commentator').glob('*.png')):
            try:
                self.frames.append(pygame.image.load(path).convert_alpha())
            except (pygame.error, OSError):
                continue
        self.lines = ShuffleBag(LINES)
        self.font = pygame.font.Font(None, 23)
        self.active = False
        self.next_line = None
        self.start = None
        self.duration = 0
        self.text = ''
        self.scaled = {}

    def update(self, active):
        now = pygame.time.get_ticks()
        if not active:
            self.active = False
            self.start = None
            self.next_line = None
            return
        if not self.active:
            self.active = True
            self.next_line = now + random.randint(3000, 5000)
        if self.start is not None and now - self.start >= self.duration:
            self.start = None
            self.next_line = now + random.randint(8000, 15000)
        if self.start is None and self.next_line is not None and now >= self.next_line:
            self.text = self.lines.next()
            self.start = now
            self.duration = min(6000, max(3000, 2500 + len(self.text) * 55))

    def resume_after(self, elapsed):
        if self.start is not None:
            self.start += elapsed
        if self.next_line is not None:
            self.next_line += elapsed

    def draw(self, screen, transform, now=None):
        now = pygame.time.get_ticks() if now is None else now
        if not self.frames:
            return
        scale, offset = transform
        x = round(653 * scale + offset[0])
        y = round(357 * scale + offset[1])
        size = max(1, round(44 * scale))
        index = 0 if self.start is None else ((now - self.start) // 140) % len(self.frames)
        key = (index, size)
        if key not in self.scaled:
            self.scaled[key] = pygame.transform.smoothscale(self.frames[index], (size, size))
        screen.blit(self.scaled[key], (x, y))
        if self.start is None:
            return
        words = self.text.split()
        lines, line = [], ''
        for word in words:
            candidate = f'{line} {word}'.strip()
            if line and self.font.size(candidate)[0] > 220:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        width = max(self.font.size(line)[0] for line in lines) + 24
        height = len(lines) * self.font.get_linesize() + 16
        left = max(4, min(WIDTH - width - 4, x + size // 2 - width // 2))
        top = max(112, y - height - 12)
        bubble = pygame.Surface((width + 4, height + 12), pygame.SRCALPHA)
        pygame.draw.rect(bubble, (25, 25, 30), (0, 0, width + 4, height + 4), border_radius=8)
        pygame.draw.rect(bubble, (255, 247, 225), (2, 2, width, height), border_radius=7)
        tail_x = max(12, min(width - 10, x + size // 2 - left))
        pygame.draw.polygon(bubble, (25, 25, 30), [(tail_x - 8, height), (tail_x + 8, height), (tail_x, height + 11)])
        pygame.draw.polygon(bubble, (255, 247, 225), [(tail_x - 5, height), (tail_x + 5, height), (tail_x, height + 7)])
        for i, line in enumerate(lines):
            bubble.blit(self.font.render(line, True, (25, 25, 30)), (12, 8 + i * self.font.get_linesize()))
        elapsed = now - self.start
        bubble.set_alpha(max(0, min(255, round(255 * min(elapsed / 250, (self.duration - elapsed) / 250)))))
        screen.blit(bubble, (left, top))
