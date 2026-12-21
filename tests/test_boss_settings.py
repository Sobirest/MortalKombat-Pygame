import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import pygame

from game.app import App
from game.audio import Audio
from game.battle import Battle
from game.boss import BOSS_GROUND, BOSS_SIZE
from game.boss_settings import BossSettings, PRESETS, change, load_settings, save_settings
from game.boss_settings_menu import BossSettingsMenu
from game.characters import CHARACTERS
from game.magic import Projectile, SPELLS
from game.menu import Menu


class SettingsTests(unittest.TestCase):
    def test_roundtrip_invalid_and_clamped(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'config' / 'boss.json'
            self.assertEqual(load_settings(path), BossSettings())
            custom = replace(PRESETS[2][1], intro=False)
            save_settings(custom, path)
            self.assertEqual(load_settings(path), custom)
            path.write_text('{"health":999999,"speed":-8,"evade":"false","magic_damage":true}')
            value = load_settings(path)
            self.assertEqual((value.health, value.speed, value.evade, value.magic_damage), (3000, 1, True, 28))
            path.write_text('broken')
            self.assertEqual(load_settings(path), BossSettings())
            self.assertEqual(change(replace(custom, health=3000), 0, 1).health, 3000)

    def setUp(self):
        pygame.init()
        self.screen = pygame.display.set_mode((1000,600))

    def tearDown(self):
        pygame.quit()

    def test_screen_controls(self):
        ui = BossSettingsMenu(BossSettings())
        ui.click(ui.presets[2].center)
        self.assertEqual(ui.settings, PRESETS[2][1])
        ui.click(ui.plus[0].center)
        self.assertEqual(ui.settings.health, 1050)
        ui.key(pygame.K_DOWN)
        ui.key(pygame.K_LEFT)
        self.assertEqual(ui.settings.sword_damage, 34)
        ui.click((700, ui.rows[7].centery))
        self.assertFalse(ui.settings.intro)
        self.assertEqual(ui.click(ui.save.center), 'save')
        self.assertEqual(ui.key(pygame.K_ESCAPE), 'back')
        ui.draw(self.screen, Menu(pygame.font.Font(None,36)).background, (0,0))

    def test_custom_values_affect_actual_boss(self):
        custom = BossSettings(1200, 40, 35, 10, 25, 100, False, False)
        audio = Audio(enabled=False)
        battle = Battle(audio, self.screen, list(CHARACTERS.values())[:2], custom)
        self.assertTrue(battle.summon_boss())
        event = battle.encounter
        boss = event.boss
        self.assertTrue(event.intro.done)
        self.assertEqual((boss.health, boss.max_health), (1200,1200))
        a,b = event.fighters
        a.rect.midbottom = (830,BOSS_GROUND)
        b.rect.midbottom = (970,BOSS_GROUND)
        boss.slash(event.fighters, audio)
        self.assertEqual(a.health, a.character.health-40)
        boss.health = 600
        boss.slash(event.fighters, audio)
        self.assertEqual(a.health, a.character.health-40-round(40*29/23))
        boss.health = 1200
        boss.state = 'cast'
        boss.state_until = 0
        boss.update(.02,event.fighters,event.platforms,[],audio)
        self.assertEqual(len(boss.rifts), 2)
        self.assertEqual(boss.rifts[0].damage, 35)
        before = b.health
        boss.rifts[1].update(.95,event.fighters)
        self.assertEqual(b.health, before-35)
        event.draw(pygame.Surface(BOSS_SIZE))
        boss.state = 'chase'
        boss.next_spell = 100
        boss.next_attack = 100
        a.rect.midbottom = (400,BOSS_GROUND)
        b.rect.midbottom = (1400,BOSS_GROUND)
        boss.rect.midbottom = (900,BOSS_GROUND)
        shot = Projectile(0,SPELLS['player1'],800,boss.rect.centery,1)
        x = boss.rect.x
        boss.update(.02,event.fighters,event.platforms,[shot],audio)
        self.assertEqual(abs(boss.rect.x-x),10)
        self.assertEqual(boss.velocity,0)
        boss.state = 'chase'
        boss.next_spell = 0
        boss.elapsed = 3
        boss.update(.02,event.fighters,event.platforms,[],audio)
        self.assertAlmostEqual(boss.next_spell-boss.elapsed,10)
        boss.state = 'chase'
        boss.next_spell = 100
        boss.next_attack = 0
        a.rect.centerx = boss.rect.centerx+60
        a.rect.bottom = boss.rect.bottom
        boss.update(.02,event.fighters,event.platforms,[],audio)
        self.assertAlmostEqual(boss.next_attack-boss.elapsed,2.5)
        boss.settings = replace(custom, magic_damage=0)
        boss.state = 'chase'
        boss.next_spell = 0
        boss.update(.02,event.fighters,event.platforms,[],audio)
        self.assertNotEqual(boss.state,'cast')

    def test_app_settings_save_and_battle_propagation(self):
        click = lambda p: pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=p)
        key = lambda k: pygame.event.Event(pygame.KEYDOWN,key=k)
        events = [[click((500,390))], [click((670,100))], [key(pygame.K_RETURN)],
                  [key(pygame.K_RETURN)], [click((200,250))], [click((500,250))],
                  [click((500,510))], [pygame.event.Event(pygame.QUIT)]]
        with patch('game.app.load_settings',return_value=BossSettings()), \
             patch('game.app.save_settings') as save, \
             patch('game.app.pygame.event.get',side_effect=events), \
             patch('game.app.Battle',wraps=Battle) as create:
            App().run()
        save.assert_called_once_with(PRESETS[2][1])
        self.assertEqual(create.call_args.kwargs['boss_settings'], PRESETS[2][1])


if __name__ == '__main__':
    unittest.main()
