"""Экран параметров босса: мышь и клавиатура."""
import pygame
from .boss_settings import OPTIONS, PRESETS, change
from .menu import Menu


class BossSettingsMenu:
    def __init__(self, settings):
        self.settings = settings
        self.selected = 0
        self.title = pygame.font.Font(None, 42)
        self.font = pygame.font.Font(None, 29)
        self.small = pygame.font.Font(None, 23)
        self.presets = [pygame.Rect(240+i*175, 83, 165, 35) for i in range(3)]
        self.rows = [pygame.Rect(195, 129+i*45, 610, 42) for i in range(len(OPTIONS))]
        self.minus = [pygame.Rect(590, r.y+5, 37, 32) for r in self.rows]
        self.plus = [pygame.Rect(750, r.y+5, 37, 32) for r in self.rows]
        self.back = pygame.Rect(195, 511, 175, 42)
        self.save = pygame.Rect(630, 511, 175, 42)
        self.error = ''

    def click(self, pos):
        for i, rect in enumerate(self.presets):
            if rect.collidepoint(pos):
                self.settings = PRESETS[i][1]
                return
        for i, row in enumerate(self.rows):
            if row.collidepoint(pos):
                self.selected = i
                if self.minus[i].collidepoint(pos):
                    self.settings = change(self.settings, i, -1)
                elif self.plus[i].collidepoint(pos):
                    self.settings = change(self.settings, i, 1)
                elif isinstance(getattr(self.settings, OPTIONS[i][0]), bool) and pos[0] >= 590:
                    self.settings = change(self.settings, i, 1)
                return
        if self.save.collidepoint(pos):
            return 'save'
        if self.back.collidepoint(pos):
            return 'back'

    def key(self, key):
        if key == pygame.K_UP:
            self.selected = (self.selected - 1) % len(OPTIONS)
        elif key == pygame.K_DOWN:
            self.selected = (self.selected + 1) % len(OPTIONS)
        elif key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.settings = change(self.settings, self.selected, 1 if key == pygame.K_RIGHT else -1)
        elif key == pygame.K_RETURN:
            return 'save'
        elif key == pygame.K_ESCAPE:
            return 'back'

    def button(self, screen, rect, text, mouse, active=False):
        color = (173, 65, 43) if active else (94, 60, 53) if rect.collidepoint(mouse) else (49, 37, 42)
        pygame.draw.rect(screen, color, rect, border_radius=5)
        pygame.draw.rect(screen, (181, 136, 108), rect, 1, border_radius=5)
        Menu.centered(screen, self.small, text, (255, 238, 216), rect.center)

    def draw(self, screen, background, mouse):
        screen.blit(background, (0, 0))
        panel = pygame.Surface((650, 562), pygame.SRCALPHA)
        panel.fill((18, 15, 23, 235))
        screen.blit(panel, (175, 19))
        pygame.draw.rect(screen, (160, 59, 52), (175, 19, 650, 562), 2, border_radius=6)
        Menu.centered(screen, self.title, 'НАСТРОЙКИ ИЛЬИНА', (255, 228, 199), (500, 48))
        for rect, (label, preset) in zip(self.presets, PRESETS):
            self.button(screen, rect, label, mouse, self.settings == preset)
        for i, (name, label, lo, hi, _) in enumerate(OPTIONS):
            rect = self.rows[i]
            pygame.draw.rect(screen, (66, 45, 49) if i == self.selected else (35, 30, 39), rect, border_radius=4)
            screen.blit(self.font.render(label, True, (245, 227, 210)), (rect.x+12, rect.y+11))
            value = getattr(self.settings, name)
            if isinstance(value, bool):
                self.button(screen, pygame.Rect(590, rect.y+5, 197, 32), 'ВКЛ' if value else 'ВЫКЛ', mouse, value)
            else:
                self.button(screen, self.minus[i], '−', mouse)
                self.button(screen, self.plus[i], '+', mouse)
                label = f'{value/10:.1f}' if name.endswith('_interval') else str(value)
                Menu.centered(screen, self.font, label, (255, 228, 170), (688, rect.centery))
        self.button(screen, self.back, 'НАЗАД', mouse)
        self.button(screen, self.save, 'СОХРАНИТЬ', mouse, True)
        Menu.centered(screen, self.small, self.error or 'Стрелки — выбор и изменение    Enter — сохранить',
                      (250, 160, 150) if self.error else (213, 192, 178), (500, 568))
