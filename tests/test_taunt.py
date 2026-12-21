import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
from unittest.mock import Mock, patch
import pygame

from game.animation import Animation
from game.app import App
from game.audio import Audio
from game.battle import Battle
from game.characters import CHARACTERS
from game.settings import FRAME_MS, IDLE_FRAME_DURATION_MS, WIDTH, HEIGHT


class TauntTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((WIDTH, HEIGHT))
        self.audio = Audio()
        self.battle = Battle(self.audio, pygame.Surface((WIDTH, HEIGHT)),
                             [CHARACTERS['player1'], CHARACTERS['player2']])

    def tearDown(self):
        pygame.quit()

    def test_individual_voices_taunts_and_cooldown(self):
        self.assertNotEqual(self.battle.fighters[0].character.images,
                            self.battle.fighters[1].character.images)
        with patch.object(self.audio, 'load_sound') as loader:
            Battle(self.audio, pygame.Surface((WIDTH, HEIGHT)), [CHARACTERS['player1'], CHARACTERS['player2']])
            paths = [call.args[0] for call in loader.call_args_list]
            self.assertTrue(any(str(p).endswith('player1/voice_taunt.wav') for p in paths))
            self.assertTrue(any(str(p).endswith('player2/voice_taunt.wav') for p in paths))
        keys = {key: False for key in (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_r, pygame.K_t,
                                       pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_o, pygame.K_p)}
        for player in self.battle.fighters:
            player.voice = Mock()
            player.taunt_bag = Mock()
            player.taunt_bag.next.return_value = 'default'
        with patch('pygame.time.get_ticks', return_value=1000):
            self.battle.taunt(1)
            self.battle.taunt(2)
            for fighter in self.battle.fighters:
                fighter.voice.play.assert_called_once_with('taunt', 1000, sound=fighter.taunt_variants['default'][1])
            self.assertTrue(all(f.taunting and f.animation.action == 'taunt' for f in self.battle.fighters))
            self.assertFalse(self.battle.fighters[0].taunt())
        with patch('pygame.time.get_ticks', return_value=2000):
            for fighter, target in (self.battle.fighters, self.battle.fighters[::-1]):
                fighter.update(keys, target)
            # Завершение всех кадров с учётом индивидуальной длительности.
            for fighter in self.battle.fighters:
                fighter.animation.index = len(fighter.animation.frames['taunt']) - 1
                fighter.animation.updated = 0
                fighter.update(keys, self.battle.fighters[1 - (fighter.player - 1)])
                self.assertFalse(fighter.taunting)
                self.assertEqual(fighter.animation.action, 'idle')
            self.assertFalse(self.battle.fighters[0].taunt())
        with patch('pygame.time.get_ticks', return_value=4000):
            self.assertTrue(self.battle.fighters[0].taunt())

    def test_idle_and_attack_timings(self):
        self.assertEqual(IDLE_FRAME_DURATION_MS, 250)
        frames = {'idle': [object(), object()], 'attack1': [object(), object()]}
        with patch('pygame.time.get_ticks', return_value=0):
            animation = Animation(frames)
        with patch('pygame.time.get_ticks', return_value=249):
            animation.update()
            self.assertEqual(animation.index, 0)
        with patch('pygame.time.get_ticks', return_value=250):
            animation.update()
            self.assertEqual(animation.index, 1)
            animation.set('attack1')
        with patch('pygame.time.get_ticks', return_value=250 + FRAME_MS['attack1']):
            animation.update()
            self.assertEqual(animation.index, 1)

    def test_pause_preserves_timers(self):
        fighter = self.battle.fighters[0]
        fighter.last_taunt = 100
        fighter.animation.updated = 200
        self.battle.round_end = 300
        self.battle.resume_after(5000)
        self.assertEqual((fighter.last_taunt, fighter.animation.updated, self.battle.round_end), (5100, 5200, 5300))

    def test_app_pause_menu_and_key_repeat(self):
        click = lambda pos: pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
        key = lambda value: pygame.event.Event(pygame.KEYDOWN, key=value)
        events = [[key(pygame.K_RETURN)], [click((200, 250))], [click((500, 250))],
                  [click((500, 510))], [key(pygame.K_f), key(pygame.K_f), key(pygame.K_l)],
                  [key(pygame.K_ESCAPE)], [click((500, 275))], [key(pygame.K_ESCAPE)],
                  [click((500, 340))], [pygame.event.Event(pygame.QUIT)]]
        with patch('game.app.pygame.event.get', side_effect=events), \
             patch.object(Battle, 'taunt', autospec=True) as taunt, \
             patch.object(Audio, 'pause') as pause, patch.object(Audio, 'resume') as resume:
            App().run()
        self.assertEqual([call.args[1] for call in taunt.call_args_list], [1, 2])
        self.assertEqual(pause.call_count, 2)
        self.assertEqual(resume.call_count, 2)

    def test_pause_keyboard_returns_to_menu_and_starts_new_match(self):
        click = lambda pos: pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
        key = lambda value: pygame.event.Event(pygame.KEYDOWN, key=value)
        events = [
            [key(pygame.K_RETURN)], [click((200, 250))], [click((500, 250))],
            [click((500, 510))], [key(pygame.K_ESCAPE)], [key(pygame.K_DOWN)],
            [key(pygame.K_RETURN)], [key(pygame.K_RETURN)],
            [click((500, 250))], [click((800, 250))], [click((500, 510))],
            [pygame.event.Event(pygame.QUIT)],
        ]
        with patch('game.app.pygame.event.get', side_effect=events), \
             patch('game.app.Battle', wraps=Battle) as create_battle, \
             patch.object(Audio, 'stop_effects') as stop_effects:
            App().run()
        self.assertEqual(create_battle.call_count, 2)
        first, second = create_battle.call_args_list
        self.assertEqual([character.id for character in first.args[2]], ['player2', 'player3'])
        self.assertEqual([character.id for character in second.args[2]], ['player3', 'player1'])
        stop_effects.assert_called_once()


if __name__ == '__main__':
    unittest.main()
