"""Логическое разрешение и преобразование координат окна."""
import pygame
from .settings import WIDTH, HEIGHT


class Display:
    def __init__(self):
        # Dummy-драйвер используется автоматическими тестами без физического монитора.
        self.fullscreen = pygame.display.get_driver() != 'dummy'
        self.window_size = (WIDTH, HEIGHT)
        self.logical_size = (WIDTH, HEIGHT)
        self.normal_window_size = self.window_size
        self.window = self.create_window()
        self.screen = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.viewport = pygame.Rect(0, 0, WIDTH, HEIGHT)
        self.update_viewport()

    def create_window(self):
        if self.fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        return pygame.display.set_mode(self.window_size, pygame.RESIZABLE)

    def toggle(self):
        self.fullscreen = not self.fullscreen
        self.window = self.create_window()
        self.update_viewport()

    def resize(self, size):
        if not self.fullscreen and size[0] > 0 and size[1] > 0:
            self.window_size = size
            self.window = pygame.display.set_mode(size, pygame.RESIZABLE)
            self.update_viewport()

    def set_logical_size(self, size):
        size = tuple(size)
        if self.logical_size == size:
            return
        if self.logical_size == (WIDTH, HEIGHT):
            self.normal_window_size = self.window_size
        self.logical_size = size
        self.screen = pygame.Surface(size).convert()
        if size == (WIDTH, HEIGHT):
            self.window_size = self.normal_window_size
        else:
            # Увеличиваем физическое окно, не выходя за границы монитора.
            desktop = pygame.display.get_desktop_sizes()[0]
            scale = min(1.0, desktop[0] / size[0], desktop[1] / size[1])
            fit = (round(size[0] * scale), round(size[1] * scale))
            # Уже большое окно не нужно уменьшать.
            self.window_size = tuple(max(a,b) for a,b in zip(self.window_size,fit))
        if not self.fullscreen:
            self.window = self.create_window()
        self.update_viewport()

    def update_viewport(self):
        width, height = self.window.get_size()
        logical_width, logical_height = self.logical_size
        scale = min(width / logical_width, height / logical_height)
        size = (max(1, round(logical_width * scale)), max(1, round(logical_height * scale)))
        self.viewport = pygame.Rect((width - size[0]) // 2, (height - size[1]) // 2, *size)

    def logical_pos(self, pos):
        # Retina может отдавать координаты окна в пунктах, а поверхность — в пикселях.
        window_size = pygame.display.get_window_size()
        pixel_size = self.window.get_size()
        x = pos[0] * pixel_size[0] / max(1, window_size[0])
        y = pos[1] * pixel_size[1] / max(1, window_size[1])
        if not self.viewport.collidepoint(x, y):
            return (-1, -1)
        return (int((x - self.viewport.x) * self.logical_size[0] / self.viewport.width),
                int((y - self.viewport.y) * self.logical_size[1] / self.viewport.height))

    def present(self):
        self.window.fill('black')
        pygame.transform.smoothscale(self.screen, self.viewport.size, self.window.subsurface(self.viewport))
        pygame.display.flip()
