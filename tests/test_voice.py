import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
import tempfile
import wave
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch
import pygame

from game.audio import Audio, FighterVoice, ShuffleBag
from game.battle import Battle
from game.characters import CHARACTERS, character


class VoiceTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((1000, 600))
        self.audio = Audio()
        self.battle = Battle(self.audio, pygame.Surface((1000, 600)),
                             [CHARACTERS['player3'], CHARACTERS['player1']])

    def tearDown(self):
        pygame.quit()

    def test_shuffle_bag_cycles_without_repeats(self):
        for count in (1, 2, 5):
            bag = ShuffleBag(range(count))
            sequence = [bag.next() for _ in range(count * 12)]
            for i in range(0, len(sequence), count):
                self.assertEqual(set(sequence[i:i + count]), set(range(count)))
            if count > 1:
                self.assertTrue(all(a != b for a, b in zip(sequence, sequence[1:])))

    def test_variant_loading_and_rejected_events_do_not_consume_bag(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = Path(temp_dir)
            for filename in ('voice_attack1.wav', 'voice_attack1_02.wav',
                             'voice_attack1_03.wav', 'voice_attack1_other.wav'):
                with wave.open(str(folder / filename), 'wb') as sound:
                    sound.setnchannels(1)
                    sound.setsampwidth(2)
                    sound.setframerate(44100)
                    sound.writeframes(b'\x00\x00' * 441)
            fighter = replace(CHARACTERS['player1'], images=folder)
            voice = FighterVoice(self.audio, fighter, 1)
            self.assertEqual(len(voice.sounds['attack1']), 3)
            self.assertFalse(voice.sounds['attack2'])
            voice.channel = Mock()
            voice.channel.get_busy.return_value = True
            voice.current = 'death'
            self.assertFalse(voice.play('attack1', 1000))
            self.assertIsNone(voice.bags['attack1'].last)
            voice.channel.get_busy.return_value = False
            self.assertTrue(voice.play('attack1', 1000))
            self.assertIsNotNone(voice.bags['attack1'].last)

    def test_per_character_and_separate_channels(self):
        a, b = self.battle.fighters
        self.assertEqual(a.character.id, 'player3')
        self.assertEqual(b.character.id, 'player1')
        self.assertNotEqual(a.voice.channel, b.voice.channel)
        for char in CHARACTERS.values():
            voice = FighterVoice(self.audio, char, 1)
            self.assertTrue(all(voice.sounds.values()), char.id)

    def test_priorities_cooldowns_and_no_queue(self):
        voice = self.battle.fighters[0].voice
        voice.channel = Mock()
        voice.channel.get_busy.return_value = True
        voice.current = 'walk'
        self.assertTrue(voice.play('jump', 1000))
        self.assertFalse(voice.play('walk', 3000))
        self.assertFalse(voice.play('jump', 3000))
        self.assertTrue(voice.play('hurt', 3000))
        self.assertTrue(voice.play('death', 3001))
        self.assertFalse(voice.play('hurt', 4000))
        self.assertFalse(voice.play('death', 4000))
        self.assertEqual(voice.channel.play.call_count, 3)
        voice.channel.get_busy.return_value = False
        voice.current = None
        self.assertTrue(voice.play('jump', 5000))
        self.assertFalse(voice.play('jump', 5399))
        self.assertTrue(voice.play('jump', 5400))

    def test_walk_interval_and_actual_mixer_channels(self):
        first, second = self.battle.fighters
        with patch('pygame.time.get_ticks', return_value=1000), \
             patch('game.audio.random.randint', return_value=2500):
            self.assertTrue(first.voice.play('walk'))
            self.assertTrue(second.voice.play('jump'))
        self.assertTrue(first.voice.channel.get_busy())
        self.assertTrue(second.voice.channel.get_busy())
        self.assertFalse(first.voice.play('walk', 3499))
        first.voice.channel.stop()
        self.assertTrue(first.voice.play('walk', 3500))
        self.audio.pause()
        self.audio.resume()
        self.assertTrue(pygame.mixer.get_init())
        first.voice.stop_walk()
        self.assertFalse(first.voice.channel.get_busy())

    def test_no_mixer(self):
        pygame.mixer.quit()
        voice = FighterVoice(self.audio, CHARACTERS['player1'], 1)
        self.assertIsNone(voice.channel)
        self.assertFalse(voice.play('jump', 1))

    def test_walk_on_transition_and_stop(self):
        a, b = self.battle.fighters
        a.voice = Mock()
        a.voice.walking = False
        keys = {pygame.K_a: False, pygame.K_d: True, pygame.K_w: False,
                pygame.K_r: False, pygame.K_t: False}
        a.update(keys, b)
        a.update(keys, b)
        a.voice.play.assert_called_once_with('walk')
        keys[pygame.K_d] = False
        a.update(keys, b)
        a.voice.stop_walk.assert_called()

    def test_attack_hurt_death_jump_and_no_miss(self):
        a, b = self.battle.fighters
        a.voice, b.voice = Mock(), Mock()
        keys = {pygame.K_a: False, pygame.K_d: False, pygame.K_w: True,
                pygame.K_r: False, pygame.K_t: False}
        a.update(keys, b)
        a.update(keys, b)
        self.assertEqual([x.args[0] for x in a.voice.play.call_args_list], ['jump'])
        for attack, key in [(1, pygame.K_r), (2, pygame.K_t)]:
            a, b = self.battle.fighters
            a.voice, b.voice = Mock(), Mock()
            a.rect.bottom = 490
            a.velocity = 0
            a.attacking = a.hurt = False
            a.cooldown = 0
            b.health = 200
            a.rect.x, b.rect.x = 400, 480
            keys = {pygame.K_a: False, pygame.K_d: False, pygame.K_w: False,
                    pygame.K_r: key == pygame.K_r, pygame.K_t: key == pygame.K_t}
            a.update(keys, b)
            a.voice.play.assert_called_once_with(f'attack{attack}')
            b.voice.play.assert_called_once_with('hurt')
            a.attacking = False
            b.voice.reset_mock()
            b.health = a.character.damage[attack - 1]
            a.update(keys, b)
            b.voice.play.assert_called_once_with('death')
            a.attacking = False
            b.voice.reset_mock()
            a.rect.x, b.rect.x = 0, 800
            a.update(keys, b)
            b.voice.play.assert_not_called()

    def test_missing_files_and_pause_time(self):
        voice = FighterVoice(self.audio, character('missing', 'Missing'), 1)
        self.assertFalse(voice.play('jump', 100))
        voice.last_played = {'jump': 100}
        voice.resume_after(5000)
        self.assertEqual(voice.last_played['jump'], 5100)


if __name__ == '__main__':
    unittest.main()
