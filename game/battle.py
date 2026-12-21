import pygame
from .fighter import Fighter
from .characters import CHARACTERS
from .arenas import SeasonalArena
from .commentator import Commentator
from .settings import WIDTH, HEIGHT
from .magic import MagicSystem, MANA_MAX, SPELLS
from .boss import BossEncounter, BOSS_SIZE
from .boss_settings import BossSettings

class Battle:
    def __init__(self, audio, background, characters, boss_settings=None):
        self.audio, self.background = audio, background
        self.arenas = SeasonalArena(background)
        self.commentator = Commentator()
        self.transition_started = None
        self.paused_at = None
        self.characters = tuple(characters)
        self.score = [0, 0]
        self.round_number = 1
        self.small_font = pygame.font.Font(None, 22)
        self.round_font = pygame.font.Font(None, 30)
        self.reserve = next((character for character in CHARACTERS.values()
                             if character.id not in {c.id for c in self.characters}), None)
        self.stats = {character.id: {'wins': 0, 'losses': 0, 'streak': 0, 'best': 0}
                      for character in CHARACTERS.values()}
        self.encounter = None
        self.boss_settings = boss_settings or BossSettings()
        self.reset()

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
        scale, offset = self.arenas.transform(self.round_number)
        # Координаты окна из существующего рендера комментатора.
        sx, sy = BOSS_SIZE[0]/WIDTH, BOSS_SIZE[1]/HEIGHT
        window_rect = (round((653*scale+offset[0])*sx), round((357*scale+offset[1])*sy),
                       max(1,round(44*scale*sx)),max(1,round(44*scale*sy)))
        # Центр и нижний порог стеклянной двери совпадают на двух сезонах.
        door = (round(410*sx), round(390*sy))
        self.encounter = BossEncounter(self.fighters, self.audio, self.arenas.background(self.round_number),
                                       self.commentator.frames, window_rect, door, self.boss_settings)
        self.magic = self.encounter.magic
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

    def pause(self, now):
        self.paused_at = now

    def resume_after(self, elapsed):
        self.paused_at = None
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
            if self.encounter.update(keys):
                self.encounter = None
                self.reset()
                self.transition_started = pygame.time.get_ticks()
            return None
        a, b = self.fighters
        active = self.round_end is None and a.health > 0 and b.health > 0
        a.update(keys, b, active)
        active = active and a.health > 0 and b.health > 0
        b.update(keys, a, active)
        self.magic.update(self.fighters, self.round_end is None and a.health > 0 and b.health > 0)
        if self.round_end is None and (a.health <= 0 or b.health <= 0):
            self.magic.stop(self.fighters)
            self.round_end = pygame.time.get_ticks()
            self.loser = None if a.health <= 0 and b.health <= 0 else (0 if a.health <= 0 else 1)
            if self.loser is not None:
                winner = 1 - self.loser
                self.score[winner] += 1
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
                    if self.reserve is not None:
                        active = list(self.characters)
                        active[self.loser], self.reserve = self.reserve, active[self.loser]
                        self.characters = tuple(active)
                    self.round_number += 1
                    self.transition_started = pygame.time.get_ticks()
                self.reset()
        self.commentator.update(self.round_end is None)
        return None

    def draw(self, screen, font):
        if self.encounter is not None:
            self.encounter.draw(screen)
            return
        screen.blit(self.arenas.background(self.round_number), (0, 0))
        now = self.paused_at if self.paused_at is not None else pygame.time.get_ticks()
        self.commentator.draw(screen, self.arenas.transform(self.round_number), now)
        for fighter in self.fighters:
            fighter.draw(screen)
        self.magic.draw(screen, self.fighters)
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
            stats = self.stats[fighter.character.id]
            label = f"{fighter.character.name}: {stats['wins']} / {stats['losses']}"
            screen.blit(font.render(label, True, 'black'), (x + 2, 62))
            screen.blit(font.render(label, True, 'white'), (x, 60))
            streak = f"Серия: {stats['streak']}  Макс: {stats['best']}"
            screen.blit(self.small_font.render(streak, True, 'black'), (x + 1, 90))
            screen.blit(self.small_font.render(streak, True, 'white'), (x, 89))
        round_text = self.round_font.render(f'ROUND {self.round_number}', True, 'white')
        screen.blit(round_text, round_text.get_rect(center=(500, 35)))
        if self.transition_started is not None:
            elapsed = now - self.transition_started
            if elapsed < 500:
                fade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                fade.fill((0, 0, 0, round(255 * (1 - elapsed / 500))))
                screen.blit(fade, (0, 0))
            else:
                self.transition_started = None
