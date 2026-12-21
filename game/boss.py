"""Секретная кооперативная битва. ИИ, атаки и визуальное представление босса."""
from dataclasses import dataclass
import math
import pygame
from .arena_physics import fall, supported
from .settings import GRAVITY, WIDTH, HEIGHT, GROUND
from .magic import MANA_MAX, MagicSystem, SPELLS
from .boss_sprites import BossSprites
from .boss_intro import BossIntro, INTRO_END
from .boss_settings import BossSettings
from .superpowers import SuperSystem
from .stage_effects import Obstacles, SceneEffects

BOSS_SIZE = (1800, 1080)
# Окно вывода расширяется, однако игровая система координат совпадает
# с обычным боем: это сохраняет масштаб спрайтов, хитбоксов и магии.
BOSS_WORLD_SIZE = (WIDTH, HEIGHT)
BOSS_GROUND = GROUND
BOSS_HP = BossSettings().health
BOSS_LINES = (
    'Ну что, вдвоём справитесь?',
    'Учебная тревога! Держите оборону!',
    'Пара пропусков — и сразу на арену?',
    'Следите за полом, а не за мной!',
    'Последний урок: работайте в команде!',
    'Ещё не зачёт!',
)


@dataclass
class Rift:
    x: int
    y: int
    elapsed: float = 0.0
    fired: bool = False
    damage: int = 28

    def update(self, dt, fighters):
        self.elapsed += dt
        if self.elapsed >= 0.9 and not self.fired:
            self.fired = True
            zone = pygame.Rect(self.x - 65, self.y - 100, 130, 110)
            for fighter in fighters:
                # Проверяется положение ног: от разлома можно уйти или перепрыгнуть.
                feet = pygame.Rect(fighter.rect.left, fighter.rect.bottom - 12, fighter.rect.width, 12)
                if fighter.health > 0 and zone.colliderect(feet):
                    fighter.take_damage(self.damage)
        return self.elapsed < 1.25

    def draw(self, surface):
        t = min(1.0, self.elapsed / .9)
        x, y = self.x, self.y
        if not self.fired:
            pygame.draw.ellipse(surface, (215, 83, 255), (x-65, y-15, 130, 30), 3)
            pygame.draw.ellipse(surface, (255, 190, 245), (x-65*t, y-15*t, max(2, 130*t), max(2, 30*t)), 2)
            pygame.draw.line(surface, (238, 120, 255), (x-15, y), (x+15, y), 3)
        else:
            # Короткий всплеск энергии над разломом.
            for i in range(-2, 3):
                bx = x + i * 18
                top = y - 100 - (2-abs(i))*24
                pygame.draw.polygon(surface, (113, 36, 185), [(bx-15,y),(bx,top),(bx+15,y)])
                pygame.draw.line(surface, (246, 190, 255), (bx, y), (bx, top+15), 3)


@dataclass
class SwordWave:
    x: float
    y: float
    direction: int
    damage: int
    hit: tuple = ()

    def update(self,dt,fighters):
        previous=self.x
        self.x+=self.direction*320*dt
        hit=set(self.hit)
        for i,f in enumerate(fighters):
            if i not in hit and f.health>0 and f.rect.inflate(24,24).clipline((round(previous),round(self.y)),(round(self.x),round(self.y))):
                f.take_damage(self.damage)
                hit.add(i)
        self.hit=tuple(hit)
        return -80<self.x<WIDTH+80

    def draw(self,screen):
        rect=pygame.Rect(round(self.x)-45,round(self.y)-55,90,110)
        pygame.draw.arc(screen,(255,183,66),rect,-1.5 if self.direction>0 else 1.65,1.5 if self.direction>0 else 4.65,10)
        pygame.draw.arc(screen,(255,245,209),rect,-1.5 if self.direction>0 else 1.65,1.5 if self.direction>0 else 4.65,3)


class Boss:
    def __init__(self, sprites, spawn, settings=None):
        self.rect = pygame.Rect(0, 0, 80, 180)
        self.rect.midbottom = spawn
        self.settings = settings or BossSettings()
        self.max_health = self.settings.health
        self.health = self.max_health
        self.velocity = 0
        self.magic_stun = 0.0
        self.elapsed = 0.0
        self.target_index = 0
        self.retarget_at = 0.0
        self.next_attack = 0.0
        self.next_spell = min(2.8, self.settings.magic_interval / 10)
        self.next_evade = 0.0
        self.state = 'chase'
        self.state_until = 1.0
        self.flip = False
        self.hit_flash = 0.0
        self.walking = False
        self.rifts = []
        self.waves = []
        self.last_phase = 1
        self.last_slash = None
        self.line = BOSS_LINES[0]
        self.line_until = 3.2
        self.line_index = 0
        self.font = pygame.font.Font(None, 23)
        self.sprites = sprites

    def take_damage(self, damage):
        if self.health > 0:
            self.health = max(0, self.health - damage)
            self.hit_flash = .16
            if self.health == 0:
                self.state = 'defeated'
                self.rifts.clear()
                self.waves.clear()

    def speak(self):
        self.line_index = (self.line_index + 1) % len(BOSS_LINES)
        self.line = BOSS_LINES[self.line_index]
        self.line_until = self.elapsed + 3.0

    def choose_target(self, fighters):
        alive = [i for i, f in enumerate(fighters) if f.health > 0]
        if not alive:
            return None
        if self.target_index not in alive or self.elapsed >= self.retarget_at:
            if len(alive) == 2 and self.retarget_at > 0:
                # Чередование целей не позволяет постоянно преследовать одного игрока.
                self.target_index = 1 - self.target_index
            else:
                self.target_index = min(alive, key=lambda i: abs(fighters[i].rect.centerx - self.rect.centerx)
                                        + abs(fighters[i].rect.bottom - self.rect.bottom) * 1.5)
            self.retarget_at = self.elapsed + 3.8
        return fighters[self.target_index]

    @property
    def phase(self):
        ratio=self.health/self.max_health
        return 3 if ratio<=.30 else 2 if ratio<=.65 else 1

    @property
    def enraged(self):
        return self.phase >= 2

    def slash(self, fighters, audio):
        area = self.rect.inflate(250 if self.phase==3 else 190, -20)
        self.last_slash = area
        for fighter in fighters:
            if fighter.health > 0 and area.colliderect(fighter.rect):
                fighter.take_damage(round(self.settings.sword_damage * (1.55 if self.phase==3 else 29/23 if self.enraged else 1)))
        audio.play(audio.sound('sword.wav'))

    def update(self, dt, fighters, platforms, shots, audio):
        self.elapsed += dt
        self.hit_flash = max(0, self.hit_flash - dt)
        self.magic_stun = max(0, self.magic_stun - dt)
        self.walking = False
        self.last_slash=None
        if self.phase!=self.last_phase and self.health>0:
            self.last_phase=self.phase
            self.line='Теперь без поблажек!' if self.phase==2 else 'Последний урок! Буря мечей!'
            self.line_until=self.elapsed+3
        if self.health <= 0:
            self.rifts.clear()
            self.waves.clear()
            return
        self.rifts = [r for r in self.rifts if r.update(dt, fighters)]
        self.waves = [r for r in self.waves if r.update(dt, fighters)]
        target = self.choose_target(fighters)
        if target is None:
            return
        grounded = supported(self.rect, BOSS_GROUND, platforms) and self.velocity >= 0
        # Пока замах/заклинание не завершены, не меняем направление и не телепортируемся.
        if self.state == 'windup' and self.elapsed >= self.state_until:
            self.slash(fighters, audio)
            self.state, self.state_until = 'slash', self.elapsed + .24
        elif self.state == 'cast' and self.elapsed >= self.state_until:
            for f in fighters:
                if f.health <= 0:
                    continue
                # Метка размещается на поверхности под игроком, даже когда он прыгает.
                floors = [BOSS_GROUND, *(p.top for p in platforms if p.left <= f.rect.centerx <= p.right and p.top >= f.rect.bottom)]
                self.rifts.append(Rift(f.rect.centerx, min(floors), damage=self.settings.magic_damage))
            if self.phase>=2 and self.settings.magic_damage:
                directions=(-1,1) if self.phase==3 else ((-1 if self.flip else 1),)
                for direction in directions:
                    self.waves.append(SwordWave(self.rect.centerx,self.rect.centery,direction,
                                                round(self.settings.magic_damage*.7)))
                if self.phase==3:
                    for x in (self.rect.centerx-145,self.rect.centerx+145):
                        self.rifts.append(Rift(max(60,min(WIDTH-60,x)),BOSS_GROUND,damage=self.settings.magic_damage))
            audio.play(audio.sound('magic.wav'))
            self.speak()
            self.state, self.state_until = 'recover', self.elapsed + .32
        elif self.state in ('arrive', 'slash', 'recover') and self.elapsed >= self.state_until:
            self.state = 'chase'
        if self.state == 'chase' and self.magic_stun <= 0:
            dx = target.rect.centerx - self.rect.centerx
            self.flip = dx < 0
            # Уклонение от летящих навстречу снарядов, без чтения нажатий игроков.
            danger = any(abs(shot.x - self.rect.centerx) < 280 and
                         (self.rect.centerx - shot.x) * shot.direction > 0 and
                         self.rect.top - 20 < shot.y < self.rect.bottom for shot in shots)
            if self.settings.evade and grounded and danger and self.elapsed >= self.next_evade:
                self.velocity = -30
                self.next_evade = self.elapsed + 1.9
            elif self.settings.magic_damage > 0 and self.elapsed >= self.next_spell and self.elapsed > 1.5:
                self.state, self.state_until = 'cast', self.elapsed + .42
                self.next_spell = self.elapsed + self.settings.magic_interval / 10 * (.57 if self.phase==3 else .76 if self.enraged else 1)
            elif any(f.health > 0 and self.rect.inflate(170, -30).colliderect(f.rect) for f in fighters) and self.elapsed >= self.next_attack:
                self.state, self.state_until = 'windup', self.elapsed + .34
                self.next_attack = self.elapsed + self.settings.attack_interval / 10 * (.6 if self.phase==3 else 9/11 if self.enraged else 1)
            else:
                speed = round(self.settings.speed * (1.7 if self.phase==3 else 1.4 if self.enraged else 1))
                # Подъём на платформу к противнику или прыжок через зону атаки.
                if grounded and target.rect.bottom < self.rect.bottom - 40 and abs(dx) < 300:
                    self.velocity = -30
                # Если цель ниже, сбегаем к ближайшему краю платформы, а не зависаем над ней.
                if grounded and target.rect.bottom > self.rect.bottom + 50:
                    platform = next((p for p in platforms if p.top == self.rect.bottom
                                     and self.rect.right > p.left and self.rect.left < p.right), None)
                    if platform is not None:
                        edges = (platform.left - self.rect.width//2 - 2, platform.right + self.rect.width//2 + 2)
                        edge = min(edges, key=lambda x: abs(x-self.rect.centerx) + .25*abs(x-target.rect.centerx))
                        dx = edge - self.rect.centerx
                if abs(dx) > 42 or (grounded and target.rect.bottom > self.rect.bottom + 50 and self.rect.bottom < BOSS_GROUND):
                    self.rect.x += max(-speed, min(speed, dx))
                    self.walking = abs(dx) > 0
        self.rect.x = max(0, min(BOSS_WORLD_SIZE[0] - self.rect.width, self.rect.x))
        self.velocity = fall(self.rect, self.velocity, GRAVITY, BOSS_GROUND, platforms)

    def draw(self, screen):
        r = self.rect
        if self.health <= 0:
            self.sprites.draw(screen,r.midbottom,'defeated',self.elapsed,self.flip)
            return
        action = self.state if self.state in ('windup','slash','cast','recover') else (
            'hurt' if self.hit_flash > 0 else 'jump' if self.velocity != 0 else 'walk' if self.walking else 'idle')
        phase = None
        if action in ('slash','cast','recover'):
            duration = {'slash': .24, 'cast': .42, 'recover': .32}[action]
            phase = max(0.,min(1.,1-(self.state_until-self.elapsed)/duration))
        if self.phase>=2:
            glow=pygame.Surface((200,150),pygame.SRCALPHA)
            # Свет вокруг оружия, сами мечи остаются растровыми карточками.
            for x,y in ((42,112),(166,118)):
                for radius,alpha in ((30,15),(21,30),(12,70)):
                    pygame.draw.circle(glow,(255,176,68,alpha), (x,y),radius)
            screen.blit(glow,glow.get_rect(midbottom=(r.centerx,r.bottom+10)))
        self.sprites.draw(screen,r.midbottom,action,self.elapsed,self.flip,phase=phase)
        if self.state == 'windup':
            pygame.draw.arc(screen, (255, 185, 89), r.inflate(190, 5), .1, 3.1, 3)
        elif self.state == 'slash':
            pygame.draw.arc(screen, (250, 239, 177), r.inflate(190, 20), .0, math.tau-.1, 6)
        elif self.state == 'cast':
            pygame.draw.circle(screen, (217, 96, 255), r.center, 68, 3)
        if self.elapsed < self.line_until:
            text = self.font.render(self.line, True, (255, 239, 212))
            bubble = text.get_rect(midbottom=(r.centerx, max(135, r.top-8))).inflate(20, 10)
            bubble.clamp_ip(screen.get_rect())
            pygame.draw.rect(screen, (28, 22, 38), bubble, border_radius=7)
            pygame.draw.rect(screen, (200, 145, 90), bubble, 2, border_radius=7)
            screen.blit(text, text.get_rect(center=bubble.center))


class BossEncounter:
    def __init__(self, fighters, audio, arena, frames, window_rect, door, settings=None):
        self.fighters, self.audio = fighters, audio
        self.obstacles=Obstacles(((65,BOSS_GROUND-105,250,14),(375,BOSS_GROUND-210,250,14),(685,BOSS_GROUND-105,250,14)))
        self.platforms=self.obstacles.platforms
        self.supers=SuperSystem()
        self.effects=SceneEffects()
        self.phase_collapse=False
        arrival = (WIDTH//2, BOSS_GROUND)
        sprites = BossSprites()
        self.boss = Boss(sprites, arrival, settings)
        self.intro = BossIntro(frames, window_rect, door, arrival, sprites)
        if not self.boss.settings.intro:
            self.intro.elapsed = INTRO_END
        self.magic = MagicSystem(audio, *BOSS_WORLD_SIZE)
        self.background = pygame.transform.smoothscale(arena, BOSS_WORLD_SIZE)
        self.canvas = pygame.Surface(BOSS_WORLD_SIZE).convert()
        self.last_tick = pygame.time.get_ticks()
        self.finished_at = None
        self.elapsed = 0.0
        self.result = None
        for fighter, x in zip(fighters, (115,WIDTH-195)):
            fighter.use_arena(WIDTH, BOSS_GROUND, self.platforms, x)
        self.font = pygame.font.Font(None, 22)
        self.title_font = pygame.font.Font(None, 32)

    def resume_after(self, elapsed):
        self.last_tick += elapsed
        self.magic.resume_after(elapsed)

    def update(self, keys):
        now = pygame.time.get_ticks()
        dt = max(0.0, min((now-self.last_tick)/1000, .1))
        self.last_tick = now
        if not self.intro.done:
            self.intro.update(dt)
            self.magic.last_tick = now
            return False
        self.elapsed += dt
        if self.result is not None:
            for fighter in self.fighters:
                fighter.update(keys,self.boss,False)
            return self.elapsed - self.finished_at >= 2.8
        for fighter in self.fighters:
            fighter.prepare_guard(keys,self.boss.health>0)
            fighter.update(keys, self.boss, self.boss.health > 0 and fighter.health > 0)
        self.magic.update(self.fighters, self.boss.health > 0 and any(f.health > 0 for f in self.fighters), enemy=self.boss)
        self.supers.update()
        self.boss.update(dt, self.fighters, self.platforms, self.magic.projectiles, self.audio)
        self.effects.update(self.fighters, 1 if self.boss.phase==3 else .55 if self.boss.phase==2 else 0)
        if self.boss.last_slash:
            self.obstacles.damage(self.boss.last_slash)
            self.effects.shake=6
        if self.boss.phase==3 and not self.phase_collapse and self.boss.health>0:
            self.phase_collapse=True
            if self.obstacles.platforms:
                self.obstacles.damage(self.obstacles.platforms[0],2)
            self.effects.shake=12
        self.obstacles.update(self.fighters,self.magic.projectiles,self.supers.zones)
        self.platforms=self.obstacles.platforms
        for f in self.fighters:
            f.platforms=self.platforms
        if self.boss.health <= 0 or not any(f.health > 0 for f in self.fighters):
            self.result = 'БОСС ПОБЕЖДЁН' if self.boss.health <= 0 else 'БОСС ПОБЕДИЛ'
            self.finished_at = self.elapsed
            if self.boss.health<=0:
                for fighter in self.fighters:
                    if fighter.health>0:
                        fighter.celebrate()
            self.magic.stop(self.fighters)
            self.supers.pending.clear()
            self.supers.zones.clear()
            self.boss.rifts.clear()
            self.boss.waves.clear()
            self.effects.shake=12
        return False

    def draw(self, screen):
        # Рисуем с тем же масштабом, что и в обычном раунде, затем
        # увеличиваем весь готовый кадр до размера вывода босса.
        self.draw_world(self.canvas)
        if screen.get_size() == BOSS_WORLD_SIZE:
            screen.blit(self.canvas, (0, 0))
        else:
            pygame.transform.smoothscale(self.canvas, screen.get_size(), screen)

    def draw_world(self, screen):
        screen.blit(self.background, (0,0))
        if not self.intro.done:
            for fighter in self.fighters:
                fighter.draw(screen)
            self.intro.draw(screen)
            return
        self.obstacles.draw(screen)
        for rift in self.boss.rifts:
            rift.draw(screen)
        for wave in self.boss.waves:
            wave.draw(screen)
        for fighter in self.fighters:
            self.effects.shadow(screen,fighter)
            fighter.draw(screen)
            self.effects.fighter_overlay(screen,fighter)
        self.effects.shadow(screen,self.boss)
        self.boss.draw(screen)
        self.magic.draw(screen,self.fighters)
        self.supers.draw(screen,self.title_font)
        self.effects.draw(screen)
        self.effects.shake_frame(screen)
        for i,fighter in enumerate(self.fighters):
            x = 18 if i==0 else WIDTH-278
            pygame.draw.rect(screen,(70,23,36),(x,16,260,18))
            pygame.draw.rect(screen,(69,195,102),(x,16,round(260*fighter.health/fighter.character.health),18))
            pygame.draw.rect(screen,(220,233,238),(x,16,260,18),2)
            pygame.draw.rect(screen,(24,40,68),(x,37,260,6))
            pygame.draw.rect(screen,(64,165,255),(x,37,round(260*fighter.mana/MANA_MAX),6))
            pygame.draw.rect(screen,(50,39,30),(x,83,260,6))
            pygame.draw.rect(screen,(255,194,71),(x,83,round(260*fighter.combat.energy/100),6))
            spell = SPELLS.get(fighter.character.id)
            status = f'{fighter.magic_cooldown:.1f} c' if fighter.magic_cooldown>0 else 'готово' if self.magic.can_cast(fighter) else 'не готово'
            for text,y in ((fighter.character.name,47),(f'{"G" if i==0 else "K"}: {spell.name if spell else "Магия"} | {int(fighter.mana)} | {status}',65)):
                surf = self.font.render(text,True,'white'); screen.blit(self.font.render(text,True,'black'),(x+2,y+2));screen.blit(surf,(x,y))
        center = WIDTH//2
        title = self.title_font.render('ИЛЬИН',True,(255,205,127))
        screen.blit(self.title_font.render('ИЛЬИН',True,'black'),title.get_rect(center=(center+2,20)))
        screen.blit(title,title.get_rect(center=(center,18)))
        pygame.draw.rect(screen,(45,22,42),(center-135,32,270,16))
        pygame.draw.rect(screen,(194,50,91),(center-135,32,round(270*self.boss.health/self.boss.max_health),16))
        pygame.draw.rect(screen,(237,193,141),(center-135,32,270,16),2)
        hp = self.font.render(f'{self.boss.health} / {self.boss.max_health} HP • ФАЗА {self.boss.phase}',True,'white');screen.blit(hp,hp.get_rect(center=(center,60)))
        if self.result:
            label = self.title_font.render(self.result,True,(255,221,125)); rect=label.get_rect(center=(center,HEIGHT//2)).inflate(48,30)
            pygame.draw.rect(screen,(25,20,40),rect,border_radius=12); screen.blit(label,label.get_rect(center=rect.center))
        elif self.elapsed < 2.8:
            label=self.title_font.render('СЕКРЕТНЫЙ БОСС — 2 ПРОТИВ 1',True,'white');rect=label.get_rect(center=(center,100)).inflate(30,18)
            pygame.draw.rect(screen,(30,22,45),rect,border_radius=8);screen.blit(label,label.get_rect(center=rect.center))
