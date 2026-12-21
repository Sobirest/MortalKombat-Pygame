import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import unittest
from unittest.mock import patch
import pygame
from game.app import App
from game.audio import Audio
from game.battle import Battle
from game.boss import BOSS_SIZE, BOSS_WORLD_SIZE, BOSS_GROUND, BOSS_HP, Boss, Rift
from game.boss_intro import WINDOW_END, HIDE_END, INTRO_END
from game.characters import CHARACTERS
from game.display import Display
from game.magic import Projectile, SPELLS
from game.settings import WIDTH, HEIGHT


class BossTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((WIDTH, HEIGHT))
        self.audio = Audio(enabled=False)
        self.battle = Battle(self.audio, pygame.Surface((WIDTH, HEIGHT)),
                             (CHARACTERS['player1'], CHARACTERS['player2']))
        self.keys = {key: False for key in (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_r, pygame.K_t,
                     pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_o, pygame.K_p)}

    def tearDown(self):
        pygame.quit()

    def start(self):
        self.assertTrue(self.battle.summon_boss())
        event = self.battle.encounter
        event.intro.elapsed = INTRO_END
        return event

    def test_full_intro_window_hide_door_walk_and_pause(self):
        self.assertTrue(self.battle.summon_boss())
        event=self.battle.encounter
        self.assertTrue(event.boss.sprites.available)
        self.assertEqual(len(event.boss.sprites.frames),16)
        self.assertEqual(event.intro.stage,'window')
        self.assertFalse(self.battle.taunt(1,magical=True))
        self.battle.draw(pygame.Surface(BOSS_SIZE), pygame.font.Font(None,36))
        event.intro.elapsed=WINDOW_END+.1
        self.assertEqual(event.intro.stage,'inside')
        event.intro.elapsed=HIDE_END
        self.assertEqual(event.intro.stage,'walk')
        foot,scale,_=event.intro.walk_pose()
        self.assertEqual(foot,event.intro.door)
        self.assertAlmostEqual(scale,.35)
        event.intro.elapsed=(INTRO_END+HIDE_END)/2
        next_foot,next_scale,_=event.intro.walk_pose()
        self.assertGreater(next_foot[1],foot[1]); self.assertGreater(next_scale,scale)
        self.battle.draw(pygame.Surface(BOSS_SIZE),pygame.font.Font(None,36))
        self.battle.pause(1000)
        with patch('pygame.time.get_ticks',return_value=9000):
            self.battle.update(self.keys)
        self.assertEqual(event.intro.elapsed,(INTRO_END+HIDE_END)/2)
        self.battle.resume_after(8000)
        event.intro.elapsed=INTRO_END
        self.assertTrue(event.intro.done)
        self.assertEqual(event.intro.walk_pose()[0],event.intro.arrival)
        self.assertEqual(event.boss.rect.midbottom,event.intro.arrival)

    def test_summon_and_draw(self):
        event = self.start()
        self.assertEqual(self.battle.logical_size, BOSS_SIZE)
        self.assertEqual(len(event.platforms), 3)
        self.assertEqual(event.boss.rect.size, self.battle.fighters[0].rect.size)
        self.assertEqual(event.boss.health, BOSS_HP)
        self.assertFalse(self.battle.summon_boss())
        self.battle.draw(pygame.Surface(BOSS_SIZE), pygame.font.Font(None,36))
        display = Display()
        display.set_logical_size(BOSS_SIZE)
        self.assertEqual(display.screen.get_size(), BOSS_SIZE)
        center = display.window.get_rect().center
        self.assertEqual(display.logical_pos(center), (BOSS_SIZE[0]//2, BOSS_SIZE[1]//2))
        display.set_logical_size((WIDTH,HEIGHT))
        self.assertEqual(display.screen.get_size(), (WIDTH,HEIGHT))

    def test_panorama_zoom_keeps_fighter_scale(self):
        def visible_size(fighter):
            surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            fighter.draw(surface)
            return surface.get_bounding_rect().size
        before = [visible_size(f) for f in self.battle.fighters]
        for season in (1, 2):
            normal_scale, _ = self.battle.arenas.transform(season)
            wide_scale, _ = self.battle.arenas.boss_transform(season)
            self.assertLess(wide_scale, normal_scale)
            self.assertEqual(self.battle.arenas.boss_background(season).get_size(), (WIDTH, HEIGHT))
        event = self.start()
        self.assertEqual([visible_size(f) for f in event.fighters], before)
        self.assertEqual(BOSS_WORLD_SIZE, (WIDTH, HEIGHT))
        self.assertEqual(event.boss.rect.height, event.fighters[0].rect.height)
        # При прежних пропорциях окна увеличение разрешения не уменьшает фигуры.
        self.assertEqual(BOSS_SIZE[0] * HEIGHT, BOSS_SIZE[1] * WIDTH)
        self.assertEqual(event.intro.door, self.battle.arenas.boss_point(self.battle.round_number, (410, 390)))
        self.assertEqual(event.magic.arena_width, WIDTH)

    def test_platform_landing_and_jump_through(self):
        event = self.start()
        f = event.fighters[0]
        f.rect.centerx = event.platforms[0].centerx
        f.rect.bottom = event.platforms[0].top - 8
        f.velocity = 12
        f.update(self.keys,event.boss)
        self.assertEqual(f.rect.bottom,event.platforms[0].top)
        self.assertTrue(f.grounded)
        self.keys[pygame.K_w] = True
        f.update(self.keys,event.boss)
        self.assertLess(f.rect.bottom,event.platforms[0].top)
        self.assertLess(f.velocity,0)
        f.rect.bottom = event.platforms[0].top + 8
        f.velocity = -25
        self.keys[pygame.K_w] = False
        f.update(self.keys,event.boss)
        self.assertLess(f.rect.bottom,event.platforms[0].top)
        self.assertLess(f.velocity,0)

    def test_cooperative_magic_targets_boss_only(self):
        event = self.start()
        boss = event.boss
        a,b = event.fighters
        a.rect.centerx=150; b.rect.centerx=300; boss.rect.centerx=380
        boss.rect.bottom=BOSS_GROUND
        b.rect.bottom=BOSS_GROUND
        event.magic.projectiles = [Projectile(0,SPELLS['player1'],boss.rect.left-60,boss.rect.centery,1,arena_width=BOSS_WORLD_SIZE[0])]
        event.magic.last_tick=1000
        with patch('pygame.time.get_ticks', return_value=1100):
            event.magic.update(event.fighters,True,enemy=boss)
        self.assertEqual(boss.health,BOSS_HP-30)
        self.assertEqual(b.health,b.character.health)
        a.rect.centerx=boss.rect.centerx-80;a.rect.bottom=boss.rect.bottom
        self.keys[pygame.K_r]=True
        a.update(self.keys,boss)
        self.assertEqual(boss.health,BOSS_HP-50)
        self.assertEqual(b.health,b.character.health)

    def test_swords_and_rifts_hit_both_players(self):
        event = self.start()
        boss=event.boss
        a,b=event.fighters
        boss.rect.midbottom=(700,BOSS_GROUND)
        a.rect.midbottom=(630,BOSS_GROUND); b.rect.midbottom=(770,BOSS_GROUND)
        boss.slash(event.fighters,self.audio)
        self.assertEqual(a.health,a.character.health-23)
        self.assertEqual(b.health,b.character.health-23)
        rift=Rift(a.rect.centerx,a.rect.bottom)
        rift.update(.89,event.fighters)
        self.assertFalse(rift.fired)
        rift.update(.02,event.fighters)
        self.assertEqual(a.health,a.character.health-51)
        self.assertEqual(b.health,b.character.health-23)
        rift.update(.1,event.fighters)
        self.assertEqual(a.health,a.character.health-51)
        # Второй игрок может уклониться прыжком от своего разлома.
        rift=Rift(b.rect.centerx,b.rect.bottom); b.rect.bottom-=160
        rift.update(.95,event.fighters)
        self.assertEqual(b.health,b.character.health-23)

    def test_ai_switches_target_and_evades_projectile(self):
        event=self.start(); boss=event.boss; a,b=event.fighters
        boss.rect.midbottom=(700,BOSS_GROUND);a.rect.midbottom=(400,BOSS_GROUND);b.rect.midbottom=(950,BOSS_GROUND)
        first=boss.choose_target(event.fighters)
        boss.elapsed=4.0
        self.assertIsNot(boss.choose_target(event.fighters),first)
        boss.state='chase';boss.next_spell=100;boss.velocity=0
        shot=Projectile(0,SPELLS['player1'],600,boss.rect.centery,1)
        boss.update(.02,event.fighters,event.platforms,[shot],self.audio)
        self.assertLess(boss.velocity,0)
        boss.state='cast';boss.state_until=boss.elapsed
        boss.update(.02,event.fighters,event.platforms,[],self.audio)
        self.assertEqual(len(boss.rifts),2)

    def test_ai_leaves_platform_to_chase_lower_target(self):
        event = self.start(); boss = event.boss
        platform = event.platforms[1]
        boss.rect.midbottom = (platform.centerx, platform.top)
        for fighter in event.fighters:
            fighter.rect.midbottom = (platform.centerx, BOSS_GROUND)
        boss.state = 'chase'; boss.next_spell = 100; boss.next_attack = 100
        for _ in range(90):
            boss.update(1/60,event.fighters,event.platforms,[],self.audio)
        self.assertGreater(boss.rect.bottom,platform.top)

    def test_pause_completion_and_tournament_preserved(self):
        event=self.start()
        self.battle.score[:]=[2,3]
        elapsed=event.elapsed
        self.battle.pause(1000)
        with patch('pygame.time.get_ticks',return_value=9000):
            self.battle.update(self.keys)
        self.assertEqual(elapsed,event.elapsed)
        self.battle.resume_after(8000)
        event.boss.take_damage(BOSS_HP)
        self.battle.update(self.keys)
        self.assertEqual(event.result,'БОСС ПОБЕЖДЁН')
        event.elapsed=event.finished_at+3
        self.battle.update(self.keys)
        self.assertIsNone(self.battle.encounter)
        self.assertEqual(self.battle.score,[2,3])
        self.assertEqual(self.battle.logical_size,(WIDTH,HEIGHT))

    def test_chord_triggers_once_per_hold(self):
        click=lambda pos:pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos)
        key=lambda value:pygame.event.Event(pygame.KEYDOWN,key=value)
        events=[[key(pygame.K_RETURN)],[click((200,250))],[click((500,250))],
                [click((500,510))],[key(pygame.K_q),key(pygame.K_w)],
                [key(pygame.K_a)],[key(pygame.K_q)],[],[pygame.event.Event(pygame.QUIT)]]
        with patch('game.app.pygame.event.get',side_effect=events), \
             patch.object(Battle,'summon_boss',autospec=True,return_value=True) as summon:
            App().run()
        summon.assert_called_once()


if __name__ == '__main__':
    unittest.main()
