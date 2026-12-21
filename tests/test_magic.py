import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
from unittest.mock import patch
import pygame
from game.audio import Audio
from game.battle import Battle
from game.characters import CHARACTERS, SECRET_ILIN
from game.magic import SPELLS, MANA_MAX, Projectile, gesture_anchor


class MagicTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((1000, 600))
        self.audio = Audio(enabled=False)
        self.keys = {key: False for key in (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_r, pygame.K_t,
                     pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_o, pygame.K_p)}

    def tearDown(self):
        pygame.quit()

    def battle(self, fighter_id):
        other = next(c for c in CHARACTERS.values() if c.id != fighter_id)
        return Battle(self.audio, pygame.Surface((1000, 600)), (SECRET_ILIN if fighter_id=='ilin' else CHARACTERS[fighter_id], other))

    def start(self, battle, magical=True):
        f = battle.fighters[0]
        f.voice = None
        self.assertTrue(battle.taunt(1, magical=magical))
        self.assertEqual(f.active_taunt_variant, 'gesture')
        self.assertTrue(f.magic_pending)
        self.assertEqual(f.mana, MANA_MAX)
        self.assertFalse(battle.magic.projectiles)
        return f

    def release(self, battle, fighter):
        fighter.animation.index = 1
        battle.magic.update(battle.fighters, True)
        self.assertEqual(len(battle.magic.projectiles), 1)
        self.assertFalse(fighter.magic_pending)
        return battle.magic.projectiles[0]

    def test_all_gestures_release_once_and_cost(self):
        for fighter_id, spell in SPELLS.items():
            with self.subTest(fighter_id=fighter_id):
                b = self.battle(fighter_id)
                f = self.start(b)
                shot = self.release(b, f)
                self.assertEqual(shot.spell, spell)
                self.assertEqual(f.mana, MANA_MAX - spell.cost)
                self.assertEqual(f.magic_cooldown, spell.cooldown)
                self.assertFalse(b.taunt(1, magical=True))
                b.magic.update(b.fighters, True)
                self.assertEqual(len(b.magic.projectiles), 1)
                b.draw(pygame.display.get_surface(), pygame.font.Font(None, 36))

    def test_random_gesture_arms_but_default_does_not(self):
        b = self.battle('player2')
        f = b.fighters[0]
        with patch.object(f.taunt_bag, 'next', return_value='gesture'):
            self.start(b, magical=False)
        b.reset()
        f = b.fighters[0]
        f.voice = None
        with patch.object(f.taunt_bag, 'next', return_value='default'):
            self.assertTrue(b.taunt(1))
        self.assertFalse(f.magic_pending)

    def test_interrupt_and_no_mana(self):
        b = self.battle('player1')
        f = self.start(b)
        f.take_damage(10)
        f.animation.index = 1
        b.magic.update(b.fighters, True)
        self.assertFalse(b.magic.projectiles)
        self.assertEqual(f.mana, MANA_MAX)
        b.reset()
        f = b.fighters[0]
        f.mana = 0
        self.assertFalse(b.taunt(1, magical=True))

    def test_lightning_collision_stun_and_dash_sweep(self):
        b = self.battle('player2')
        f, target = b.fighters
        self.start(b)
        shot = self.release(b, f)
        shot.x = target.rect.left - 60
        shot.y = target.rect.centery
        b.magic.last_tick = 1000
        with patch('pygame.time.get_ticks', return_value=1100):
            b.magic.update(b.fighters, True)
        self.assertEqual(target.health, target.character.health - 20)
        self.assertEqual(target.magic_stun, 0.7)
        self.assertFalse(b.magic.projectiles)
        self.assertTrue(b.magic.impacts)

    def test_shadow_knockback_and_jump_evade(self):
        b = self.battle('player3')
        target = b.fighters[1]
        x = target.rect.x
        shot = Projectile(0, SPELLS['player3'], x - 10, target.rect.centery, 1)
        b.magic.projectiles = [shot]
        b.magic.last_tick = 1000
        with patch('pygame.time.get_ticks', return_value=1100):
            b.magic.update(b.fighters, True)
        self.assertEqual(target.health, target.character.health - 40)
        self.assertEqual(target.rect.x, x + 75)
        # Сместив хитбокс выше траектории, персонаж избегает попадания.
        shot = Projectile(0, SPELLS['player1'], target.rect.left - 10, target.rect.bottom - 20, 1)
        target.rect.y -= 200
        self.assertFalse(shot.advance(0.1, target))

    def test_pause_mana_and_reset(self):
        b = self.battle('player1')
        f = self.start(b)
        self.release(b, f)
        shot = b.magic.projectiles[0]
        old_x, old_mana, old_cd = shot.x, f.mana, f.magic_cooldown
        b.magic.last_tick = 1000
        b.pause(1000)
        with patch('pygame.time.get_ticks', return_value=9000):
            b.update(self.keys)
        self.assertEqual((shot.x, f.mana, f.magic_cooldown), (old_x, old_mana, old_cd))
        b.resume_after(8000)
        with patch('pygame.time.get_ticks', return_value=9100):
            b.magic.update(b.fighters, True)
        self.assertAlmostEqual(f.mana, old_mana + 1)
        self.assertAlmostEqual(f.magic_cooldown, old_cd - .1)
        b.reset()
        self.assertFalse(b.magic.projectiles)
        self.assertEqual(b.fighters[0].mana, MANA_MAX)

    def test_finger_anchor_mirrors_with_sprite(self):
        b = self.battle('player2')
        f = b.fighters[0]
        f.flip = False
        x, y = gesture_anchor(f, SPELLS['player2'])
        f.flip = True
        mirrored_x, mirrored_y = gesture_anchor(f, SPELLS['player2'])
        left = f.rect.x - f.character.offset[0] * f.character.scale
        self.assertAlmostEqual(x + mirrored_x, 2 * left + f.character.sprite_size * f.character.scale)
        self.assertEqual(y, mirrored_y)


if __name__ == '__main__':
    unittest.main()
