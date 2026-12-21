import pygame

from .settings import ASSETS, WIDTH, HEIGHT


class Menu:
    def __init__(self, font):
        self.font = font
        self.title_font = pygame.font.Font(None, 59)
        self.heading_font = pygame.font.Font(None, 26)
        self.text_font = pygame.font.Font(None, 24)
        self.small_font = pygame.font.Font(None, 21)
        self.button_font = pygame.font.Font(None, 39)
        self.key_font = pygame.font.Font(None, 16)
        self.play_button = pygame.Rect(400, 260, 200, 55)
        self.settings_button = pygame.Rect(370, 365, 260, 48)
        self.background = self.load_background('main_menu_background.png')
        self.selection_background = self.load_background('menu_background.png')

    def load_background(self, filename):
        try:
            image = pygame.image.load(ASSETS / 'backgrounds' / filename).convert()
            # Заполняем экран, сохраняя пропорции и обрезая лишнее по центру.
            scale = max(WIDTH / image.get_width(), HEIGHT / image.get_height())
            image = pygame.transform.smoothscale(image, (round(image.get_width() * scale),
                                                          round(image.get_height() * scale)))
            background = pygame.Surface((WIDTH, HEIGHT))
            background.blit(image, image.get_rect(center=background.get_rect().center))
        except (pygame.error, OSError):
            background = pygame.Surface((WIDTH, HEIGHT))
            background.fill((35, 15, 20))
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 4, 10, 145))
        background.blit(overlay, (0, 0))
        return background

    @staticmethod
    def centered(screen, font, text, color, center):
        image = font.render(text, True, color)
        rect = image.get_rect(center=center)
        # Сначала смешиваем текст с копией фона на программной поверхности.
        # Это сохраняет прозрачность букв при выводе на поверхность окна.
        area = rect.clip(screen.get_rect())
        if area.width and area.height:
            backdrop = screen.subsurface(area).copy().convert()
            backdrop.blit(image, (rect.x - area.x, rect.y - area.y))
            screen.blit(backdrop, area)

    def panel(self, screen, rect, title, rows):
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((17, 15, 22, 218))
        screen.blit(panel, rect)
        pygame.draw.rect(screen, (160, 59, 52), rect, 2, border_radius=5)
        pygame.draw.line(screen, (179, 64, 48), (rect.x + 16, rect.y + 48),
                         (rect.right - 16, rect.y + 48), 2)
        self.centered(screen, self.heading_font, title, (248, 226, 202), (rect.centerx, rect.y + 26))
        for index, (key, label) in enumerate(rows):
            y = rect.y + 65 + index * 43
            key_rect = pygame.Rect(rect.x + 15, y, 75, 31)
            pygame.draw.rect(screen, (62, 46, 48), key_rect, border_radius=4)
            pygame.draw.rect(screen, (181, 145, 128), key_rect, 1, border_radius=4)
            if key == 'ARROWS':
                # Рисуем стрелки средствами Pygame, независимо от шрифта.
                color = (255, 240, 216)
                x, y = key_rect.center
                pygame.draw.line(screen, color, (x - 25, y), (x - 9, y), 2)
                pygame.draw.polygon(screen, color, [(x - 25, y), (x - 19, y - 5), (x - 19, y + 5)])
                pygame.draw.line(screen, color, (x + 9, y), (x + 25, y), 2)
                pygame.draw.polygon(screen, color, [(x + 25, y), (x + 19, y - 5), (x + 19, y + 5)])
                pygame.draw.line(screen, color, (x, y + 7), (x, y - 7), 2)
                pygame.draw.polygon(screen, color, [(x, y - 7), (x - 5, y - 1), (x + 5, y - 1)])
            else:
                key_font = self.key_font if self.text_font.size(key)[0] > key_rect.width - 10 else self.text_font
                self.centered(screen, key_font, key, (255, 240, 216), key_rect.center)
            screen.blit(self.text_font.render(label, True, (239, 231, 219)), (rect.x + 101, y + 5))

    def draw_main(self, screen, mouse_pos, pressed=False):
        screen.blit(self.background, (0, 0))
        self.centered(screen, self.title_font, 'ИУК4-33Б', (255, 238, 211), (500, 55))
        pygame.draw.line(screen, (204, 84, 57), (385, 91), (615, 91), 3)
        self.centered(screen, self.heading_font, 'Гриша • Глеб • Егор', (242, 196, 171), (500, 115))
        left = [('WASD', 'Движение / блок'), ('R / T', 'Удары / комбо'), ('F / G', 'Эмоция / магия'), ('B', 'Суперприём')]
        right = [('ARROWS', 'Движение / блок'), ('O / P', 'Удары / комбо'), ('L / K', 'Эмоция / магия'), ('U', 'Суперприём')]
        self.panel(screen, pygame.Rect(20, 145, 280, 310), 'ИГРОК 1 — ЛЕВЫЙ БОЕЦ', left)
        self.panel(screen, pygame.Rect(700, 145, 280, 310), 'ИГРОК 2 — ПРАВЫЙ БОЕЦ', right)
        screen.blit(self.small_font.render('Двойное A/D — рывок', True, (210, 193, 181)), (35, 395))
        screen.blit(self.small_font.render('Двойная стрелка — рывок', True, (210, 193, 181)), (715, 395))
        hovered = self.play_button.collidepoint(mouse_pos)
        color = (125, 35, 30) if pressed else (196, 62, 45) if hovered else (153, 42, 35)
        shadow = self.play_button.move(0, 5)
        pygame.draw.rect(screen, (54, 14, 17), shadow, border_radius=5)
        button = self.play_button.move(0, 3) if pressed else self.play_button
        pygame.draw.rect(screen, color, button, border_radius=5)
        pygame.draw.rect(screen, (250, 184, 125), button, 2, border_radius=5)
        self.centered(screen, self.button_font, 'ИГРАТЬ', (255, 245, 229), button.center)
        self.centered(screen, self.small_font, 'ENTER — НАЧАТЬ', (226, 203, 189), (500, 338))
        pygame.draw.rect(screen, (120, 55, 45) if self.settings_button.collidepoint(mouse_pos) else (54, 39, 43), self.settings_button, border_radius=5)
        pygame.draw.rect(screen, (221, 163, 120), self.settings_button, 2, border_radius=5)
        self.centered(screen, self.heading_font, 'НАСТРОЙКИ БОССА', (255, 238, 211), self.settings_button.center)
        self.centered(screen, self.text_font, 'Pygame — библиотека для создания игр на Python.',
                      (241, 227, 218), (500, 521))
        self.centered(screen, self.small_font, 'ESC — ВЫХОД ИЗ ИГРЫ', (235, 195, 180), (500, 560))

    def draw(self, screen, title, lines):
        screen.blit(self.font.render(title, True, 'white'), (370, 170))
        for i, line in enumerate(lines):
            screen.blit(self.font.render(line, True, 'white'), (300, 260 + i * 45))
