import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import itertools
import unittest
from unittest.mock import patch
import pygame

from game.animation import ACTIONS, load_animations
from game.app import App
from game.audio import Audio
from game.battle import Battle
from game.characters import CHARACTERS, character
from game.selection import Selection
from game.settings import WIDTH, HEIGHT


class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((WIDTH, HEIGHT))
        cls.background = pygame.Surface((WIDTH, HEIGHT))
        cls.audio = Audio()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_all_ordered_pairs_and_fresh_matches(self):
        characters = list(CHARACTERS.values())
        for first, second in itertools.permutations(range(3), 2):
            selection = Selection(characters)
            selection.click(selection.cards[first].center)
            selection.click(selection.cards[first].center)
            self.assertEqual(len(selection.selected), 1)
            selection.click(selection.cards[second].center)
            self.assertEqual(selection.click(selection.start_button.center), 'start')
            battle = Battle(self.audio, self.background, selection.selected)
            self.assertEqual([f.character for f in battle.fighters], [characters[first], characters[second]])
            battle.fighters[0].health = 1
            battle.reset()
            self.assertEqual(battle.fighters[0].health, characters[first].health)
            self.assertEqual(battle.fighters[1].character, characters[second])
            fresh = Battle(self.audio, self.background, selection.selected)
            self.assertEqual(fresh.score, [0, 0])
            selection.draw(self.background, pygame.font.Font(None, 36))

    def test_back_and_missing_resources(self):
        selection = Selection(CHARACTERS.values())
        self.assertEqual(selection.click(selection.back_button.center), 'back')
        missing = character('missing', 'Missing')
        frames = load_animations(missing)
        self.assertTrue(all(frames[action] for action in ACTIONS))
        Selection.load_portrait(missing)

    def test_application_navigation(self):
        click = lambda pos: pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
        quit_event = pygame.event.Event(pygame.QUIT)
        # PLAY, возврат, повторный PLAY, выбор обоих бойцов и START FIGHT.
        events = [[click((450, 280))], [click((50, 40))],
                  [click((450, 280))], [click((200, 250))],
                  [click((500, 250))], [click((500, 510))], [quit_event]]
        with patch('game.app.pygame.event.get', side_effect=events), \
             patch('game.app.Battle', wraps=Battle) as create_battle:
            App().run()
            self.assertEqual(create_battle.call_count, 1)
            self.assertEqual([c.id for c in create_battle.call_args.args[2]], ['player2', 'player3'])
        pygame.init()
        pygame.display.set_mode((WIDTH, HEIGHT))

    def test_both_attacks_for_each_player_and_character(self):
        class Keys:
            def __init__(self, pressed):
                self.pressed = pressed
            def __getitem__(self, key):
                return key == self.pressed
        all_characters = list(CHARACTERS.values())
        for selected in itertools.permutations(all_characters, 2):
            for player, keys in enumerate(((pygame.K_r, pygame.K_t), (pygame.K_o, pygame.K_p))):
                for attack_index, key in enumerate(keys):
                    battle = Battle(self.audio, self.background, selected)
                    attacker = battle.fighters[player]
                    target = battle.fighters[1 - player]
                    attacker.rect.x = 400 if player == 0 else 480
                    target.rect.x = 480 if player == 0 else 400
                    initial = target.health
                    attacker.update(Keys(key), target)
                    self.assertEqual(target.health, initial - attacker.character.damage[attack_index])
                    self.assertTrue(attacker.attacking)


if __name__ == '__main__':
    unittest.main()
