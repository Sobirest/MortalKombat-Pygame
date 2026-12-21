import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
from unittest.mock import patch
import pygame
from game.app import App
from game.menu import Menu
from game.selection import Selection


class MainMenuTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self.screen = pygame.display.set_mode((1000, 600))

    def tearDown(self):
        pygame.quit()

    def test_button_states_and_cyrillic(self):
        menu = Menu(pygame.font.Font(None, 36))
        samples = []
        for pos, pressed in [((0, 0), False), (menu.play_button.center, False),
                             (menu.play_button.center, True)]:
            menu.draw_main(self.screen, pos, pressed)
            samples.append(tuple(self.screen.get_at((410, 270))))
        self.assertEqual(len(set(samples)), 3)
        for char in 'ИУКГришаГлебЕгорПрыжок':
            self.assertIsNotNone(menu.text_font.metrics(char)[0])

    def test_separate_backgrounds_and_text_compositing(self):
        menu = Menu(pygame.font.Font(None, 36))
        self.assertNotEqual(pygame.image.tostring(menu.background, 'RGB'),
                            pygame.image.tostring(menu.selection_background, 'RGB'))
        self.screen.fill((25, 35, 45))
        menu.centered(self.screen, menu.title_font, 'ИУК4-33Б', (250, 240, 230), (500, 150))
        rect = menu.title_font.render('ИУК4-33Б', True, (250, 240, 230)).get_rect(center=(500, 150))
        pixels = {tuple(self.screen.get_at((x, y))) for x in range(rect.left, rect.right)
                  for y in range(rect.top, rect.bottom)}
        self.assertIn((25, 35, 45, 255), pixels)
        self.assertGreater(len(pixels), 2)

    def test_enter_and_click_open_selection(self):
        for event in [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
                      pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(450, 280))]:
            with self.subTest(event=event):
                pygame.init()
                events = [[event], [pygame.event.Event(pygame.QUIT)]]
                with patch('game.app.pygame.event.get', side_effect=events), \
                     patch('game.app.Selection', wraps=Selection) as selection:
                    App().run()
                    self.assertEqual(selection.call_count, 1)

    def test_escape_closes_from_menu(self):
        with patch('game.app.pygame.event.get', return_value=[pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]):
            App().run()
        self.assertFalse(pygame.get_init())


if __name__ == '__main__':
    unittest.main()
