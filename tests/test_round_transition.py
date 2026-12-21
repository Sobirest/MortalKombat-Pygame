import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
from unittest.mock import Mock, patch
import pygame
from game.audio import Audio
from game.battle import Battle
from game.characters import CHARACTERS


class RoundTransitionTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((1000, 600))
        self.audio = Audio()
        self.keys = {key: False for key in (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_r, pygame.K_t,
                     pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_o, pygame.K_p)}

    def tearDown(self):
        pygame.quit()

    def battle(self, fighter_id='player1'):
        other = next(c for c in CHARACTERS.values() if c.id != fighter_id)
        return Battle(self.audio, pygame.Surface((1000, 600)), (CHARACTERS[fighter_id], other))

    def advance_at(self, battle, timestamp):
        with patch('pygame.time.get_ticks', return_value=timestamp):
            battle.update(self.keys)

    def test_all_death_variants_wait_for_sound_and_animation(self):
        for fighter_id in CHARACTERS:
            probe = self.battle(fighter_id)
            count = len(probe.fighters[0].voice.sounds['death'])
            self.assertGreater(count, 0)
            for index in range(count):
                with self.subTest(fighter=fighter_id, variant=index):
                    battle = self.battle(fighter_id)
                    fighter = battle.fighters[0]
                    sound = fighter.voice.sounds['death'][index]
                    current_time = [1000]
                    sound_end = 1000 + max(1, round(sound.get_length() * 1000))
                    channel = Mock()
                    channel.get_busy.side_effect = lambda: current_time[0] < sound_end
                    fighter.voice.channel = channel
                    with patch('pygame.time.get_ticks', return_value=1000):
                        self.assertTrue(fighter.voice.play('death', sound=sound))
                        fighter.health = 0
                        battle.update(self.keys)
                    fighter.death_complete = True
                    current_time[0] = sound_end - 1
                    self.advance_at(battle, current_time[0])
                    self.assertEqual(battle.round_number, 1)
                    self.assertIsNone(battle.defeat_finished_at)
                    current_time[0] = sound_end
                    self.advance_at(battle, current_time[0])
                    self.assertEqual(battle.round_number, 1)
                    self.advance_at(battle, sound_end + 499)
                    self.assertEqual(battle.round_number, 1)
                    self.advance_at(battle, sound_end + 500)
                    self.assertEqual(battle.round_number, 2)
                    self.assertEqual(sum(stat['wins'] for stat in battle.stats.values()), 1)

    def test_animation_outlasts_audio_and_missing_sound(self):
        for missing in (False, True):
            with self.subTest(missing=missing):
                battle = self.battle()
                fighter = battle.fighters[0]
                if missing:
                    fighter.voice = None
                else:
                    fighter.voice.current = 'death'
                    fighter.voice.channel = Mock()
                    fighter.voice.channel.get_busy.return_value = False
                fighter.health = 0
                self.advance_at(battle, 1000)
                self.advance_at(battle, 5000)
                self.assertEqual(battle.round_number, 1)
                fighter.death_complete = True
                self.advance_at(battle, 6000)
                self.assertEqual(battle.round_number, 1)
                self.advance_at(battle, 6499)
                self.assertEqual(battle.round_number, 1)
                self.advance_at(battle, 6500)
                self.assertEqual(battle.round_number, 2)

    def test_double_knockout_waits_for_both_and_replays(self):
        battle = self.battle()
        before = battle.characters
        for fighter in battle.fighters:
            fighter.health = 0
            fighter.death_complete = True
            fighter.voice.current = 'death'
            fighter.voice.channel = Mock()
        battle.fighters[0].voice.channel.get_busy.return_value = False
        battle.fighters[1].voice.channel.get_busy.return_value = True
        self.advance_at(battle, 1000)
        self.advance_at(battle, 10000)
        self.assertIsNone(battle.defeat_finished_at)
        battle.fighters[1].voice.channel.get_busy.return_value = False
        self.advance_at(battle, 11000)
        self.advance_at(battle, 11500)
        self.assertEqual(battle.round_number, 1)
        self.assertEqual(battle.characters, before)
        self.assertEqual(sum(stat['wins'] for stat in battle.stats.values()), 0)

    def test_pause_during_death_animation_freezes_frame(self):
        battle = self.battle()
        fighter = battle.fighters[0]
        fighter.health = 0
        fighter.voice = None
        self.advance_at(battle, 1000)
        frame = fighter.animation.index
        updated = fighter.animation.updated
        battle.pause(1050)
        self.advance_at(battle, 9000)
        self.assertEqual(fighter.animation.index, frame)
        self.assertFalse(fighter.death_complete)
        battle.resume_after(7950)
        self.assertEqual(fighter.animation.updated, updated + 7950)
        self.advance_at(battle, 9001)
        self.assertEqual(battle.round_number, 1)

    def test_pause_freezes_completion_timer(self):
        battle = self.battle()
        fighter = battle.fighters[0]
        fighter.health = 0
        fighter.death_complete = True
        fighter.voice = None
        self.advance_at(battle, 1000)
        self.assertEqual(battle.defeat_finished_at, 1000)
        battle.pause(1200)
        self.advance_at(battle, 10000)
        self.assertEqual(battle.round_number, 1)
        battle.resume_after(8800)
        self.assertEqual(battle.defeat_finished_at, 9800)
        self.advance_at(battle, 10299)
        self.assertEqual(battle.round_number, 1)
        self.advance_at(battle, 10300)
        self.assertEqual(battle.round_number, 2)


if __name__ == '__main__':
    unittest.main()
