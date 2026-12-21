import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
from unittest.mock import patch
import pygame
from game.audio import Audio
from game.battle import Battle
from game.characters import CHARACTERS
from game.display import Display
from game.commentator import LINES


class TournamentTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((1000, 600))
        self.audio = Audio()
        self.battle = Battle(self.audio, pygame.Surface((1000, 600)),
                             (CHARACTERS['player1'], CHARACTERS['player2']))
        self.keys = {key: False for key in (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_r, pygame.K_t,
                     pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_o, pygame.K_p)}

    def tearDown(self):
        pygame.quit()

    def test_one_hundred_round_rotations_and_draw(self):
        battle = self.battle
        now = 10000
        history = []
        for number in range(1, 101):
            loser = number % 2
            before = list(battle.characters)
            reserve = battle.reserve
            self.assertEqual(len({before[0].id, before[1].id, reserve.id}), 3)
            with patch('pygame.time.get_ticks', return_value=now):
                battle.fighters[loser].health = 0
                battle.update(self.keys)
                self.assertEqual(battle.loser, loser)
                battle.update(self.keys)
            self.assertEqual(sum(stat['wins'] for stat in battle.stats.values()), number)
            battle.fighters[loser].death_complete = True
            with patch('pygame.time.get_ticks', return_value=now + 2100):
                battle.update(self.keys)
            with patch('pygame.time.get_ticks', return_value=now + 2600):
                battle.update(self.keys)
            self.assertEqual(battle.characters[1-loser].id, before[1-loser].id)
            self.assertEqual(battle.characters[loser].id, reserve.id)
            self.assertEqual(battle.reserve.id, before[loser].id)
            self.assertEqual(battle.round_number, number + 1)
            self.assertIs(battle.arenas.background(battle.round_number), battle.arenas.backgrounds[number % 2])
            self.assertEqual([fighter.player for fighter in battle.fighters], [1, 2])
            history.append(battle.reserve.id)
            now += 5000
        self.assertEqual(sum(stat['losses'] for stat in battle.stats.values()), 100)
        self.assertEqual(set(history), set(CHARACTERS))
        before = tuple(battle.characters)
        reserve = battle.reserve
        with patch('pygame.time.get_ticks', return_value=now):
            for fighter in battle.fighters:
                fighter.health = 0
            battle.update(self.keys)
        self.assertIsNone(battle.loser)
        for fighter in battle.fighters:
            fighter.death_complete = True
        with patch('pygame.time.get_ticks', return_value=now + 2100):
            battle.update(self.keys)
        with patch('pygame.time.get_ticks', return_value=now + 2600):
            battle.update(self.keys)
        self.assertEqual(battle.characters, before)
        self.assertEqual(battle.reserve, reserve)
        self.assertEqual(battle.round_number, 101)
        self.assertEqual(sum(stat['wins'] for stat in battle.stats.values()), 100)

    def test_taunt_pair_and_history(self):
        fighter = self.battle.fighters[0]
        self.assertIn('gesture', fighter.taunt_variants)
        frames, sound = fighter.taunt_variants['gesture']
        self.assertEqual(len(frames), 4)
        with patch.object(fighter.taunt_bag, 'next', return_value='gesture'), \
             patch.object(fighter.voice, 'can_play', return_value=True), \
             patch.object(fighter.voice, 'play') as play:
            self.assertTrue(fighter.taunt())
        self.assertIs(fighter.animation.frames['taunt'], frames)
        self.assertIs(play.call_args.kwargs['sound'], sound)
        self.assertGreaterEqual(fighter.animation.durations['taunt'] * 4, sound.get_length() * 1000)
        history = fighter.taunt_bag
        self.battle.reset()
        self.assertIs(self.battle.fighters[0].taunt_bag, history)

    def test_commentator_and_pause(self):
        commentator = self.battle.commentator
        self.assertEqual(len(commentator.frames), 20)
        with patch('pygame.time.get_ticks', return_value=1000), patch('game.commentator.random.randint', return_value=3000):
            commentator.update(True)
        self.assertEqual(commentator.next_line, 4000)
        with patch('pygame.time.get_ticks', return_value=4000):
            commentator.update(True)
        self.assertIn(commentator.text, LINES)
        start = commentator.start
        commentator.resume_after(5000)
        self.assertEqual(commentator.start, start + 5000)
        with patch('pygame.time.get_ticks', return_value=start + 5100):
            commentator.draw(pygame.display.get_surface(), self.battle.arenas.transform(1))
        commentator.update(False)
        self.assertIsNone(commentator.start)

    def test_display_coordinate_scaling(self):
        display = Display()
        display.resize((1600, 900))
        self.assertEqual(display.viewport, pygame.Rect(50, 0, 1500, 900))
        self.assertEqual(display.logical_pos((800, 450)), (500, 300))
        self.assertEqual(display.logical_pos((0, 450)), (-1, -1))
        display.present()
        display.toggle()
        display.present()
        display.toggle()
        display.present()


if __name__ == '__main__':
    unittest.main()
