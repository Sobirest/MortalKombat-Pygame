"""Секретная кооперативная битва. ИИ, атаки и визуальное представление босса."""
from dataclasses import dataclass
import math
import pygame
from .arena_physics import fall, supported
from .settings import GRAVITY
from .magic import MANA_MAX, MagicSystem, SPELLS

BOSS_SIZE = (1400, 840)
BOSS_GROUND = BOSS_SIZE[1] - 110
BOSS_HP = 650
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

    def update(self, dt, fighters):
        self.elapsed += dt
        if self.elapsed >= 0.9 and not self.fired:
            self.fired = True
            zone = pygame.Rect(self.x - 65, self.y - 100, 130, 110)
            for fighter in fighters:
                # Проверяется положение ног: от разлома можно уйти или перепрыгнуть.
                feet = pygame.Rect(fighter.rect.left, fighter.rect.bottom - 12, fighter.rect.width, 12)
                if fighter.health > 0 and zone.colliderect(feet):
                    fighter.take_damage(28)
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


class Boss:
    def __init__(self, frame, spawn):
        self.rect = pygame.Rect(0, 0, 80, 180)
        self.rect.midbottom = spawn
        self.health = BOSS_HP
        self.velocity = 0
        self.magic_stun = 0.0
        self.elapsed = 0.0
        self.target_index = 0
        self.retarget_at = 0.0
        self.next_attack = 0.0
        self.next_spell = 2.8
        self.next_evade = 0.0
        self.state = 'arrive'
        self.state_until = 1.0
        self.flip = False
        self.hit_flash = 0.0
        self.walking = False
        self.rifts = []
        self.line = BOSS_LINES[0]
        self.line_until = 3.2
        self.line_index = 0
        self.font = pygame.font.Font(None, 29)
        self.torso = None
        if frame is not None:
            self.torso = pygame.transform.smoothscale(frame, (100, 100))

    def take_damage(self, damage):
        if self.health > 0:
            self.health = max(0, self.health - damage)
            self.hit_flash = .16
            if self.health == 0:
                self.state = 'defeated'
                self.rifts.clear()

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

    def slash(self, fighters, audio):
        area = self.rect.inflate(190, -20)
        for fighter in fighters:
            if fighter.health > 0 and area.colliderect(fighter.rect):
                fighter.take_damage(23 if self.health > BOSS_HP / 2 else 29)
        audio.play(audio.sound('sword.wav'))

    def update(self, dt, fighters, platforms, shots, audio):
        self.elapsed += dt
        self.hit_flash = max(0, self.hit_flash - dt)
        self.magic_stun = max(0, self.magic_stun - dt)
        self.walking = False
        if self.health <= 0:
            self.rifts.clear()
            return
        self.rifts = [r for r in self.rifts if r.update(dt, fighters)]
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
                self.rifts.append(Rift(f.rect.centerx, min(floors)))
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
            if grounded and danger and self.elapsed >= self.next_evade:
                self.velocity = -30
                self.next_evade = self.elapsed + 1.9
            elif self.elapsed >= self.next_spell and self.elapsed > 1.5:
                self.state, self.state_until = 'cast', self.elapsed + .42
                self.next_spell = self.elapsed + (5.0 if self.health > BOSS_HP / 2 else 3.8)
            elif any(f.health > 0 and self.rect.inflate(170, -30).colliderect(f.rect) for f in fighters) and self.elapsed >= self.next_attack:
                self.state, self.state_until = 'windup', self.elapsed + .34
                self.next_attack = self.elapsed + (1.1 if self.health > BOSS_HP / 2 else .9)
            else:
                speed = 5 if self.health > BOSS_HP / 2 else 7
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
        self.rect.x = max(0, min(BOSS_SIZE[0] - self.rect.width, self.rect.x))
        self.velocity = fall(self.rect, self.velocity, GRAVITY, BOSS_GROUND, platforms)

    def draw(self, screen):
        # Силуэт того же комментатора: верх взят из существующего игрового кадра,
        # ноги, рукава и клинки рисуются процедурно; исходные ресурсы не меняются.
        r = self.rect
        if self.health <= 0:
            pygame.draw.ellipse(screen, (37, 32, 46), (r.x-10, r.bottom-24, 100, 24))
            return
        direction = -1 if self.flip else 1
        pose = math.sin(self.elapsed * 16) * 10 if self.walking else 0
        pygame.draw.ellipse(screen, (27, 30, 43), (r.x-17, r.bottom-8, 114, 11))
        body = pygame.Surface((176, 190), pygame.SRCALPHA)
        cx = 88
        trousers = (31, 44, 66)
        outline = (15, 23, 38)
        for side in (-1, 1):
            hip = (cx + side*17, 91)
            foot = (round(cx + side*21 + side*pose), 175)
            knee = ((hip[0]+foot[0])//2, 134)
            pygame.draw.lines(body, outline, False, [hip,knee,foot], 23)
            pygame.draw.lines(body, trousers, False, [hip,knee,foot], 18)
            pygame.draw.lines(body, (62, 79, 105), False, [(hip[0]-5,hip[1]),(knee[0]-5,knee[1]),(foot[0]-5,foot[1])], 5)
            pygame.draw.lines(body, (40, 56, 83), False, [(hip[0]+3,hip[1]),(knee[0]+3,knee[1]),(foot[0]+3,foot[1])], 4)
            pygame.draw.ellipse(body, (20, 24, 30), (foot[0]-13, 171, 29, 11))
            pygame.draw.ellipse(body, (56, 63, 74), (foot[0]-10, 172, 20, 4))
        if self.torso is not None:
            body.blit(self.torso, (cx-50, 1))
        else:
            pygame.draw.rect(body, (57, 78, 111), (cx-37,34,74,77), border_radius=8)
            pygame.draw.circle(body, (224, 177, 139), (cx,23), 25)
        # Два клинка: расходятся в стороны при замахе, перекрещиваются при заклинании.
        if self.state == 'windup':
            tips = [(14, 14), (162, 14)]
        elif self.state == 'slash':
            tips = [(167, 69), (9, 69)]
        elif self.state == 'cast':
            tips = [(120, 10), (56, 10)]
        else:
            tips = [(21, 143), (155, 143)]
        for i, hand in enumerate(((cx-34, 88), (cx+34, 88))):
            tip = tips[i]
            hx, hy = hand
            pygame.draw.line(body, (27, 43, 69), (cx+(-30 if i==0 else 30),61), hand, 15)
            pygame.draw.circle(body, (225, 175, 140), hand, 7)
            vx, vy = tip[0]-hx, tip[1]-hy
            length = max(1, math.hypot(vx,vy)); nx,ny = -vy/length,vx/length
            guard = [(round(hx+nx*11),round(hy+ny*11)), (round(hx-nx*11),round(hy-ny*11))]
            pygame.draw.line(body, (190, 148, 73), *guard, 5)
            blade = [(round(hx+nx*5),round(hy+ny*5)),tip,(round(hx-nx*5),round(hy-ny*5))]
            pygame.draw.polygon(body, (195, 207, 220), blade)
            pygame.draw.line(body, (250,252,255), hand,tip,2)
        if direction == -1:
            body = pygame.transform.flip(body, True, False)
        if self.hit_flash > 0:
            body.set_alpha(160)
        screen.blit(body, (r.centerx-88, r.bottom-182))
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
    def __init__(self, fighters, audio, arena, frame, spawn):
        self.fighters, self.audio = fighters, audio
        self.platforms = tuple(pygame.Rect(*p) for p in ((105,590,340,20),(530,460,340,20),(955,590,340,20)))
        self.boss = Boss(frame, spawn)
        self.magic = MagicSystem(audio, *BOSS_SIZE)
        self.background = pygame.transform.smoothscale(arena, BOSS_SIZE)
        self.last_tick = pygame.time.get_ticks()
        self.finished_at = None
        self.elapsed = 0.0
        self.result = None
        for fighter, x in zip(fighters, (205,1115)):
            fighter.use_arena(BOSS_SIZE[0], BOSS_GROUND, self.platforms, x)
        self.font = pygame.font.Font(None, 28)
        self.title_font = pygame.font.Font(None, 43)

    def resume_after(self, elapsed):
        self.last_tick += elapsed
        self.magic.resume_after(elapsed)

    def update(self, keys):
        now = pygame.time.get_ticks()
        dt = max(0.0, min((now-self.last_tick)/1000, .1))
        self.last_tick = now
        self.elapsed += dt
        if self.result is not None:
            return self.elapsed - self.finished_at >= 2.8
        for fighter in self.fighters:
            fighter.update(keys, self.boss, self.boss.health > 0 and fighter.health > 0)
        self.magic.update(self.fighters, self.boss.health > 0 and any(f.health > 0 for f in self.fighters), enemy=self.boss)
        self.boss.update(dt, self.fighters, self.platforms, self.magic.projectiles, self.audio)
        if self.boss.health <= 0 or not any(f.health > 0 for f in self.fighters):
            self.result = 'БОСС ПОБЕЖДЁН' if self.boss.health <= 0 else 'БОСС ПОБЕДИЛ'
            self.finished_at = self.elapsed
            self.magic.stop(self.fighters)
            self.boss.rifts.clear()
        return False

    def draw(self, screen):
        screen.blit(self.background, (0,0))
        for platform in self.platforms:
            pygame.draw.rect(screen,(28,32,49),platform,border_radius=4)
            pygame.draw.rect(screen,(124,139,159),platform,2,border_radius=4)
            pygame.draw.line(screen,(238,194,111),platform.topleft,platform.topright,3)
            for x in range(platform.left+18, platform.right-10, 48):
                pygame.draw.rect(screen,(63,73,91),(x,platform.top+6,25,8),border_radius=2)
        for rift in self.boss.rifts:
            rift.draw(screen)
        for fighter in self.fighters:
            fighter.draw(screen)
        self.boss.draw(screen)
        self.magic.draw(screen,self.fighters)
        for i,fighter in enumerate(self.fighters):
            x = 25 if i==0 else BOSS_SIZE[0]-425
            pygame.draw.rect(screen,(70,23,36),(x,25,400,24))
            pygame.draw.rect(screen,(69,195,102),(x,25,round(400*fighter.health/fighter.character.health),24))
            pygame.draw.rect(screen,(220,233,238),(x,25,400,24),2)
            pygame.draw.rect(screen,(24,40,68),(x,52,400,8))
            pygame.draw.rect(screen,(64,165,255),(x,52,round(400*fighter.mana/MANA_MAX),8))
            spell = SPELLS.get(fighter.character.id)
            status = f'{fighter.magic_cooldown:.1f} c' if fighter.magic_cooldown>0 else 'готово' if self.magic.can_cast(fighter) else 'не готово'
            for text,y in ((fighter.character.name,64),(f'{"G" if i==0 else "K"}: {spell.name if spell else "Магия"} | {int(fighter.mana)} | {status}',86)):
                surf = self.font.render(text,True,'white'); screen.blit(self.font.render(text,True,'black'),(x+2,y+2));screen.blit(surf,(x,y))
        center = BOSS_SIZE[0]//2
        title = self.title_font.render('КОММЕНТАТОР',True,(255,205,127))
        screen.blit(self.title_font.render('КОММЕНТАТОР',True,'black'),title.get_rect(center=(center+2,29)))
        screen.blit(title,title.get_rect(center=(center,27)))
        pygame.draw.rect(screen,(45,22,42),(center-200,51,400,21))
        pygame.draw.rect(screen,(194,50,91),(center-200,51,round(400*self.boss.health/BOSS_HP),21))
        pygame.draw.rect(screen,(237,193,141),(center-200,51,400,21),2)
        hp = self.font.render(f'{self.boss.health} / {BOSS_HP} HP',True,'white');screen.blit(hp,hp.get_rect(center=(center,86)))
        if self.result:
            label = self.title_font.render(self.result,True,(255,221,125)); rect=label.get_rect(center=(center,BOSS_SIZE[1]//2)).inflate(48,30)
            pygame.draw.rect(screen,(25,20,40),rect,border_radius=12); screen.blit(label,label.get_rect(center=rect.center))
        elif self.elapsed < 2.8:
            label=self.title_font.render('СЕКРЕТНЫЙ БОСС — 2 ПРОТИВ 1',True,'white');rect=label.get_rect(center=(center,150)).inflate(30,18)
            pygame.draw.rect(screen,(30,22,45),rect,border_radius=8);screen.blit(label,label.get_rect(center=rect.center))
