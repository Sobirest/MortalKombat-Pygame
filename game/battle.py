import pygame
from dataclasses import replace
from .fighter import Fighter
from .characters import CHARACTERS
from .arenas import SeasonalArena
from .commentator import Commentator
from .settings import WIDTH, HEIGHT
from .magic import MagicSystem, MANA_MAX, SPELLS
from .boss import BossEncounter, BOSS_SIZE
from .boss_settings import BossSettings
from .superpowers import SuperSystem
from .stage_effects import Obstacles, SceneEffects
from .modes import Bot, MAP_RECTS, MAPS, load_extra_arenas
from .combat import SUPER_MAX
from .spectators import Spectators

class Battle:
    def __init__(self, audio, background, characters, boss_settings=None, mode="tournament", map_id="auto"):
        self.audio, self.background = audio, background
        self.arenas = SeasonalArena(background)
        self.commentator = Commentator()
        self.spectators = Spectators()
        self.transition_started = None
        self.paused_at = None
        self.characters = tuple(characters)
        self.mode, self.map_id = mode, map_id
        self.extra_arenas = load_extra_arenas() if map_id != 'auto' else {}
        self.bot = Bot()
        self.wave = 1
        self.secret_event = 0
        self.secret_text = ''
        self.slow_until = 0
        self.score = [0, 0]
        self.round_number = 1
        self.small_font = pygame.font.Font(None, 22)
        self.round_font = pygame.font.Font(None, 30)
        self.reserve = next((character for character in CHARACTERS.values()
                             if character.id not in {c.id for c in self.characters}), None)
        self.stats = {character.id: {'wins': 0, 'losses': 0, 'streak': 0, 'best': 0}
                      for character in (*CHARACTERS.values(), *self.characters)}
        self.encounter = None
        self.boss_settings = boss_settings or BossSettings()
        self.reset()
        if self.mode == "coop":
            self.summon_boss()

    def reset(self):
        # Останавливаем реплики предыдущего раунда перед созданием новых бойцов.
        for fighter in getattr(self, 'fighters', []):
            if fighter.voice and fighter.voice.channel:
                fighter.voice.channel.stop()
        self.fighters = [
            Fighter(index + 1, character, 200 if index == 0 else 700,
                    [self.audio.sound(name) for name in character.sounds], self.audio)
            for index, character in enumerate(self.characters)
        ]
        self.magic = MagicSystem(self.audio)
        self.supers = SuperSystem()
        self.obstacles = Obstacles(MAP_RECTS.get(self.map_id,()),self.map_id)
        self.effects = SceneEffects()
        for f in self.fighters:
            f.platforms=self.obstacles.platforms
        if self.mode == 'training':
            self.fighters[0].combat.energy=SUPER_MAX
        self.round_end = None
        self.defeat_finished_at = None

    @property
    def logical_size(self):
        return BOSS_SIZE if self.encounter is not None else (WIDTH, HEIGHT)

    def summon_boss(self):
        if self.encounter is not None or self.round_end is not None or self.paused_at is not None:
            return False
        self.reset()
        self.commentator.update(False)
        scale, offset = self.arenas.boss_transform(self.round_number)
        # Окно и дверь используют тот же масштаб, что и панорамный фон.
        window_rect = (round(653*scale+offset[0]), round(357*scale+offset[1]),
                       max(1, round(44*scale)), max(1, round(44*scale)))
        door = self.arenas.boss_point(self.round_number, (410, 390))
        self.encounter = BossEncounter(self.fighters, self.audio, self.arenas.boss_background(self.round_number),
                                       self.commentator.frames, window_rect, door, self.boss_settings)
        self.magic = self.encounter.magic
        self.supers = self.encounter.supers
        return True

    def taunt(self, player, magical=False):
        if self.round_end is not None or self.paused_at is not None:
            return False
        if self.encounter is not None and (not self.encounter.intro.done or self.encounter.result is not None):
            return False
        fighter = self.fighters[player - 1]
        if magical and not self.magic.can_cast(fighter):
            return False
        started = fighter.taunt('gesture' if magical else None)
        if started:
            self.magic.arm(fighter)
        return started

    def super_attack(self, player):
        if self.paused_at is not None or self.round_end is not None:
            return False
        if self.encounter and (not self.encounter.intro.done or self.encounter.result):
            return False
        target = self.encounter.boss if self.encounter else self.fighters[2-player]
        return self.supers.cast(self.fighters[player-1],target)

    def easter_egg(self):
        if self.secret_event or (self.encounter and (not self.encounter.intro.done or self.encounter.result)):
            return False
        self.secret_event=210
        self.secret_text='Зрители: вот это зачёт!'
        for f in self.fighters:
            f.combat.gain(25)
        if self.encounter:
            self.encounter.boss.line=self.secret_text
            self.encounter.boss.line_until=self.encounter.boss.elapsed+3
        return True

    def pause(self, now):
        self.paused_at = now

    def resume_after(self, elapsed):
        self.paused_at = None
        if self.slow_until:
            self.slow_until+=elapsed
        # Исключаем время паузы из игровых таймеров.
        if self.round_end is not None:
            self.round_end += elapsed
        if self.transition_started is not None:
            self.transition_started += elapsed
        if self.defeat_finished_at is not None:
            self.defeat_finished_at += elapsed
        self.commentator.resume_after(elapsed)
        if self.encounter is not None:
            self.encounter.resume_after(elapsed)
        else:
            self.magic.resume_after(elapsed)
        for fighter in self.fighters:
            fighter.animation.updated += elapsed
            if fighter.voice:
                fighter.voice.resume_after(elapsed)
            if fighter.last_taunt is not None:
                fighter.last_taunt += elapsed

    def update(self, keys):
        if self.paused_at is not None:
            return None
        if self.encounter is not None:
            self.secret_event=max(0,self.secret_event-1)
            if self.encounter.update(keys):
                result = self.encounter.result
                self.encounter = None
                if self.mode == 'coop':
                    return '1 + 2' if result == 'БОСС ПОБЕЖДЁН' else 'ИЛЬИН'
                self.reset()
                self.transition_started = pygame.time.get_ticks()
            return None
        a, b = self.fighters
        self.secret_event=max(0,self.secret_event-1)
        self.spectators.update()
        if self.spectators.tick%850==620 and self.round_end is None:
            self.easter_egg()
        if self.mode in ('bot','survival','training'):
            keys=self.bot.keys(2,b,a,keys,self.wave,self.mode=='training')
            if self.mode != 'training' and self.bot.tick%110==0 and self.round_end is None:
                self.taunt(2,magical=True)
            if self.mode != 'training' and b.combat.energy>=100 and self.bot.tick%90==0:
                self.super_attack(2)
        active = self.round_end is None and a.health > 0 and b.health > 0
        a.prepare_guard(keys,active)
        b.prepare_guard(keys,active)
        a.update(keys, b, active)
        active = active and a.health > 0 and b.health > 0
        b.update(keys, a, active)
        self.magic.update(self.fighters, self.round_end is None and a.health > 0 and b.health > 0)
        if active:
            self.supers.update()
            self.obstacles.update(self.fighters,self.magic.projectiles,self.supers.zones)
            for f in self.fighters:
                f.platforms=self.obstacles.platforms
        self.effects.update(self.fighters,self.map_id=='night')
        if self.mode=='training':
            a.health=a.character.health
            a.mana=MANA_MAX
            a.combat.energy=SUPER_MAX
            if b.health<=0:
                b.health=b.character.health
                b.hurt=b.death_complete=False
                b.animation.set('idle')
            self.commentator.update(True)
            return None
        if self.round_end is None and (a.health <= 0 or b.health <= 0):
            self.magic.stop(self.fighters)
            self.supers.pending.clear()
            self.supers.zones.clear()
            self.round_end = pygame.time.get_ticks()
            self.slow_until=self.round_end+450
            self.effects.shake=12
            self.loser = None if a.health <= 0 and b.health <= 0 else (0 if a.health <= 0 else 1)
            if self.loser is not None:
                winner = 1 - self.loser
                self.score[winner] += 1
                self.fighters[winner].celebrate()
                win_stats = self.stats[self.characters[winner].id]
                loss_stats = self.stats[self.characters[self.loser].id]
                win_stats['wins'] += 1
                win_stats['streak'] += 1
                win_stats['best'] = max(win_stats['best'], win_stats['streak'])
                loss_stats['losses'] += 1
                loss_stats['streak'] = 0
        if self.round_end is not None:
            defeated = [fighter for fighter in self.fighters if fighter.health <= 0]
            finished = all(fighter.death_complete and
                           (fighter.voice is None or not fighter.voice.is_playing('death'))
                           for fighter in defeated)
            if finished and self.defeat_finished_at is None:
                self.defeat_finished_at = pygame.time.get_ticks()
            if not finished:
                self.defeat_finished_at = None
            if self.defeat_finished_at is not None and pygame.time.get_ticks() - self.defeat_finished_at >= 500:
                if self.loser is not None:
                    if self.mode == "tournament" and self.reserve is not None:
                        active = list(self.characters)
                        active[self.loser], self.reserve = self.reserve, active[self.loser]
                        self.characters = tuple(active)
                    self.round_number += 1
                    self.transition_started = pygame.time.get_ticks()
                if self.mode=='survival':
                    if self.loser == 0:
                        return 'Бот — волна '+str(self.wave)
                    if self.loser == 1:
                        self.wave+=1
                        available=[c for c in CHARACTERS.values() if c!=self.characters[0]]
                        base=available[(self.wave-1)%len(available)]
                        harder=replace(base,health=base.health+min(200,(self.wave-1)*25),
                                       damage=tuple(d+min(25,(self.wave-1)*3) for d in base.damage))
                        self.characters=(self.characters[0],harder)
                survivor_health=a.health
                survivor_energy=a.combat.energy
                self.reset()
                if self.mode=='survival':
                    if survivor_health>0:
                        self.fighters[0].health=min(self.fighters[0].character.health,survivor_health+25)
                        self.fighters[0].combat.energy=survivor_energy
        self.commentator.update(self.round_end is None)
        return None

    def draw(self, screen, font):
        if self.encounter is not None:
            self.encounter.draw(screen)
            return
        screen.blit(self.extra_arenas.get(self.map_id,self.arenas.background(self.round_number)), (0, 0))
        now = self.paused_at if self.paused_at is not None else pygame.time.get_ticks()
        if self.map_id=='auto':
            self.commentator.draw(screen, self.arenas.transform(self.round_number), now)
            self.spectators.draw(screen,self.arenas.transform(self.round_number))
        elif self.map_id=='corridor':
            spectator = next((c for c in CHARACTERS.values() if c not in self.characters),None)
            if spectator:
                if not hasattr(self,'spectator_image'):
                    from .selection import Selection
                    self.spectator_image=pygame.transform.smoothscale(Selection.load_portrait(spectator),(65,65))
                screen.blit(self.spectator_image,(465,240))
        self.obstacles.draw(screen)
        for fighter in self.fighters:
            self.effects.shadow(screen,fighter)
            fighter.draw(screen)
            self.effects.fighter_overlay(screen,fighter)
        self.magic.draw(screen, self.fighters)
        self.supers.draw(screen,self.round_font)
        self.effects.draw(screen)
        self.effects.shake_frame(screen)
        for i, fighter in enumerate(self.fighters):
            x = 20 if i == 0 else 580
            pygame.draw.rect(screen, 'white', (x - 2, 18, 404, 34))
            pygame.draw.rect(screen, 'red', (x, 20, 400, 30))
            pygame.draw.rect(screen, 'green', (x, 20, 400 * fighter.health / fighter.character.health, 30))
            spell = SPELLS.get(fighter.character.id)
            if spell:
                pygame.draw.rect(screen, (24, 40, 68), (x, 51, 400, 8))
                mana_width = round(400 * fighter.mana / MANA_MAX)
                pygame.draw.rect(screen, (70, 165, 255), (x, 51, mana_width, 8))
                pygame.draw.rect(screen, (185, 218, 255), (x, 51, 400, 8), 1)
                status = (f'{fighter.magic_cooldown:.1f} c' if fighter.magic_cooldown > 0
                          else 'готово' if self.magic.can_cast(fighter) else 'не готово')
                key = 'G' if i == 0 else 'K'
                caption = f'{key}: {spell.name}  |  {int(fighter.mana)}/{int(MANA_MAX)}  |  {status}'
                screen.blit(self.small_font.render(caption, True, 'black'), (x + 1, 111))
                screen.blit(self.small_font.render(caption, True, 'white'), (x, 110))
            pygame.draw.rect(screen,(44,35,28),(x,136,400,7))
            pygame.draw.rect(screen,(255,195,68),(x,136,round(400*fighter.combat.energy/SUPER_MAX),7))
            caption=self.small_font.render(('B' if i==0 else 'U')+': СУПЕР '+str(fighter.combat.energy)+'%',True,(255,229,144))
            screen.blit(caption,(x,146))
            stats = self.stats[fighter.character.id]
            label = f"{fighter.character.name}: {stats['wins']} / {stats['losses']}"
            screen.blit(font.render(label, True, 'black'), (x + 2, 62))
            screen.blit(font.render(label, True, 'white'), (x, 60))
            streak = f"Серия: {stats['streak']}  Макс: {stats['best']}"
            screen.blit(self.small_font.render(streak, True, 'black'), (x + 1, 90))
            screen.blit(self.small_font.render(streak, True, 'white'), (x, 89))
        round_text = self.round_font.render(f'ВОЛНА {self.wave}' if self.mode=='survival' else 'ТРЕНИРОВКА' if self.mode=='training' else f'ROUND {self.round_number}', True, 'white')
        screen.blit(round_text, round_text.get_rect(center=(500, 35)))
        if self.secret_event:
            text=self.round_font.render(self.secret_text,True,(255,225,140))
            screen.blit(text,text.get_rect(center=(500,190)))
        if self.transition_started is not None:
            elapsed = now - self.transition_started
            if elapsed < 500:
                fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                fade.fill((0, 0, 0, round(255 * (1 - elapsed / 500))))
                screen.blit(fade, (0, 0))
            else:
                self.transition_started = None
