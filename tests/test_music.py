import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
from unittest.mock import patch
import pygame

from game.app import App
from game.audio import Audio


class MusicTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((1000, 600))

    def tearDown(self):
        pygame.quit()

    def test_tracks_can_be_loaded_and_paused(self):
        audio = Audio()
        audio.music('menu')
        self.assertEqual(audio.current_music, 'menu')
        self.assertTrue(pygame.mixer.music.get_busy())
        audio.music('battle')
        self.assertEqual(audio.current_music, 'battle')
        self.assertTrue(pygame.mixer.music.get_busy())
        audio.pause()
        audio.resume()
        self.assertTrue(pygame.mixer.music.get_busy())
        audio.music('menu')
        self.assertEqual(audio.current_music, 'menu')

    def test_menu_battle_pause_and_return(self):
        key = lambda value: pygame.event.Event(pygame.KEYDOWN, key=value)
        click = lambda pos: pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
        events = [[key(pygame.K_RETURN)], [click((200, 250))], [click((500, 250))],
                  [click((500, 510))], [key(pygame.K_ESCAPE)], [key(pygame.K_DOWN)],
                  [key(pygame.K_RETURN)], [pygame.event.Event(pygame.QUIT)]]
        with patch('game.app.pygame.event.get', side_effect=events), \
             patch.object(Audio, 'music', autospec=True, wraps=Audio.music) as music:
            App().run()
        self.assertEqual([call.args[1:] for call in music.call_args_list], [(), ('battle',), ('menu',)])


if __name__ == '__main__':
    unittest.main()
