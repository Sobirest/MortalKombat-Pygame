import os
os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['SDL_AUDIODRIVER']='dummy'
import unittest
from unittest.mock import patch
import pygame
from game.audio import Audio
from game.battle import Battle
from game.boss import BOSS_SIZE
from game.characters import CHARACTERS, SECRET_ILIN
from game.combat import CombatState
from game.modes import load_extra_arenas
from game.selection import Selection
from game.stage_effects import Obstacles
from game.superpowers import SuperSystem

class ExpansionTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self.screen=pygame.display.set_mode((1000,600))
        self.audio=Audio(enabled=False)
        self.characters=list(CHARACTERS.values())[:2]

    def tearDown(self):
        pygame.quit()

    def battle(self,**kwargs):
        return Battle(self.audio,self.screen,self.characters,**kwargs)

    def test_guard_dash_and_alternating_combo(self):
        b=self.battle()
        a,target=b.fighters
        a.update({pygame.K_s:True},target)
        self.assertTrue(a.combat.guard)
        a.take_damage(20)
        self.assertEqual(a.health,a.character.health-5)
        a.update({},target)
        self.assertFalse(a.combat.guard)
        a.update({pygame.K_d:True},target)
        a.update({},target)
        x=a.rect.x
        a.update({pygame.K_d:True},target)
        self.assertGreater(a.rect.x-x,a.character.speed)
        c=CombatState()
        self.assertFalse(c.landed_hit(1));self.assertFalse(c.landed_hit(2));self.assertTrue(c.landed_hit(1))
        self.assertGreater(c.energy,50)

    def test_super_targets_and_damages(self):
        b=self.battle()
        a,target=b.fighters
        a.combat.energy=100
        self.assertTrue(b.super_attack(1))
        self.assertEqual(a.combat.energy,0)
        for _ in range(105):
            b.supers.update()
        self.assertLess(target.health,target.character.health)
        self.assertEqual(a.health,a.character.health)
        self.assertFalse(b.super_attack(1))

    def test_breakable_platforms_and_map_atlas(self):
        self.assertEqual(len(load_extra_arenas()),4)
        b=self.battle(map_id='lecture')
        self.assertEqual(len(b.obstacles.platforms),3)
        field=Obstacles([(0,50,100,15)])
        field.damage(pygame.Rect(0,40,50,40))
        self.assertEqual(len(field.platforms),1)
        field.damage(pygame.Rect(0,40,50,40))
        self.assertEqual(len(field.platforms),0)
        self.assertTrue(field.debris)
        b.draw(self.screen,pygame.font.Font(None,36))

    def test_modes_and_secret(self):
        select=Selection(CHARACTERS.values())
        select.click(select.mode_button.center)
        self.assertEqual(select.mode,'duel')
        select.click(select.map_button.center)
        self.assertEqual(select.map_id,'lecture')
        select.reveal_secret()
        self.assertIn(SECRET_ILIN,select.characters)
        b=Battle(self.audio,self.screen,(SECRET_ILIN,self.characters[0]))
        self.assertEqual(b.fighters[0].character.id,'ilin')
        self.assertGreater(len(b.fighters[0].animation.frames['attack1']),1)
        b=self.battle(mode='bot')
        x=b.fighters[1].rect.x
        for _ in range(10): b.update({})
        self.assertLess(b.fighters[1].rect.x,x)
        b=self.battle(mode='training')
        b.fighters[0].health=2;b.update({})
        self.assertEqual(b.fighters[0].health,b.fighters[0].character.health)
        self.assertEqual(b.fighters[0].combat.energy,100)

    def test_survival_next_wave_keeps_player_damage(self):
        b=self.battle(mode='survival')
        a,target=b.fighters
        a.health=115
        target.health=0
        target.death_complete=True
        target.voice=None
        b.round_end=1000
        b.defeat_finished_at=1000
        b.loser=1
        with patch('pygame.time.get_ticks',return_value=1700):
            b.update({})
        self.assertEqual(b.wave,2)
        self.assertEqual(b.fighters[0].health,140)
        self.assertGreater(b.fighters[1].character.health,200)

    def test_boss_three_phases_and_automatic_coop(self):
        b=self.battle(mode='coop')
        e=b.encounter
        self.assertIsNotNone(e)
        boss=e.boss
        self.assertEqual(boss.phase,1)
        boss.health=round(boss.max_health*.6)
        self.assertEqual(boss.phase,2)
        boss.state='cast';boss.state_until=0
        boss.update(.02,e.fighters,e.platforms,[],self.audio)
        self.assertGreater(len(boss.waves),0)
        boss.health=round(boss.max_health*.25)
        self.assertEqual(boss.phase,3)
        e.intro.elapsed=7
        old=len(e.platforms);e.update({})
        self.assertLess(len(e.platforms),old)
        e.draw(pygame.Surface(BOSS_SIZE))
        self.assertEqual(len(e.fighters),2)

if __name__=='__main__': unittest.main()
