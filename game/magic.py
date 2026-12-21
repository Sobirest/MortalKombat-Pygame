"""Магические эмоции, снаряды и эффекты. Координаты привязаны к кадрам жестов."""
from dataclasses import dataclass
import math

import pygame
from .settings import WIDTH, HEIGHT

MANA_MAX = 100.0
MANA_REGEN = 10.0


@dataclass(frozen=True)
class Spell:
    name: str
    kind: str
    damage: int
    cost: int
    cooldown: float
    color: tuple[int, int, int]
    speed: float
    radius: int
    # Пиксель исходного кадра 256x256; кадр 2 (индекс 1) — начало жеста.
    anchor: tuple[int, int]
    stun: float = 0.0
    knockback: int = 0


SPELLS = {
    'player1': Spell('Огненный шар', 'fire', 30, 35, 3.0, (255, 115, 30), 520, 17, (85, 72)),
    'player2': Spell('Молния', 'lightning', 20, 40, 4.0, (95, 205, 255), 1250, 9, (202, 68), stun=0.7),
    'player3': Spell('Сфера тьмы', 'shadow', 40, 50, 5.0, (175, 80, 255), 410, 23, (154, 118), knockback=75),
    'ilin': Spell('Разлом меча','swords',32,40,4.0,(255,205,105),540,20,(0,0)),
}


def gesture_anchor(fighter, spell):
    # Те же преобразования, что и при загрузке жеста и Fighter.draw.
    if fighter.character.id=='ilin':
        return (fighter.rect.centerx+(-48 if fighter.flip else 48),fighter.rect.centery)
    size = fighter.character.sprite_size * fighter.character.scale
    x = (89 + spell.anchor[0] / 2) * size / 256
    y = (49 + spell.anchor[1] / 2) * size / 256
    if fighter.flip:
        x = size - x
    return (fighter.rect.x - fighter.character.offset[0] * fighter.character.scale + x,
            fighter.rect.y - fighter.character.offset[1] * fighter.character.scale + y)


@dataclass
class Projectile:
    owner: int
    spell: Spell
    x: float
    y: float
    direction: int
    age: float = 0.0
    arena_width: int = WIDTH

    def advance(self, dt, target):
        previous = self.x
        self.x += self.direction * self.spell.speed * dt
        self.age += dt
        # Проверяем весь путь за кадр: молния не проскочит сквозь хитбокс.
        pad = self.spell.radius * 2
        hitbox = target.rect.inflate(pad, pad)
        return bool(hitbox.clipline((round(previous), round(self.y)), (round(self.x), round(self.y))))

    @property
    def expired(self):
        return self.x < -80 or self.x > self.arena_width + 80 or self.age > 3.5

    def draw(self, surface):
        x, y = round(self.x), round(self.y)
        color, r = self.spell.color, self.spell.radius
        if self.spell.kind == 'swords':
            rect=pygame.Rect(x-25,y-38,50,76)
            a,b=(-1.5,1.5) if self.direction>0 else (1.65,4.65)
            pygame.draw.arc(surface,color,rect,a,b,8)
            pygame.draw.arc(surface,(255,246,218),rect,a,b,3)
        elif self.spell.kind == 'lightning':
            # Наращиваем след от пальца; в момент выпуска он не рисуется поверх руки.
            length = min(72, self.spell.speed * self.age)
            points = [(round(x - self.direction * length * i / 6), y + (0 if i in (0, 6) else round(math.sin(self.age * 40 + i * 3) * min(9, length / 8)))) for i in range(7)]
            if length < 2:
                pygame.draw.circle(surface, color, (x, y), 6)
                pygame.draw.circle(surface, (245, 255, 255), (x, y), 3)
                return
            pygame.draw.lines(surface, (28, 95, 200), False, points, 10)
            pygame.draw.lines(surface, color, False, points, 5)
            pygame.draw.lines(surface, (245, 255, 255), False, points, 2)
        else:
            for i in range(1, 7):
                tx = round(x - self.direction * min(i * 8, self.spell.speed * self.age))
                ty = y + round(math.sin(self.age * 18 + i * 1.7) * i * 1.4)
                pygame.draw.circle(surface, color, (tx, ty), max(2, r - i * 3))
            pygame.draw.circle(surface, color, (x, y), r)
            core = (255, 232, 150) if self.spell.kind == 'fire' else (57, 15, 99)
            pygame.draw.circle(surface, core, (x, y), max(4, r - 6))
            pygame.draw.circle(surface, (255, 255, 255), (x, y), max(2, r // 4))


@dataclass
class Impact:
    x: float
    y: float
    color: tuple[int, int, int]
    age: float = 0.0

    def draw(self, surface):
        radius = round(8 + 100 * self.age)
        pygame.draw.circle(surface, self.color, (round(self.x), round(self.y)), radius, 2)
        for i in range(10):
            angle = i * math.tau / 10
            px = round(self.x + math.cos(angle) * radius)
            py = round(self.y + math.sin(angle) * radius)
            pygame.draw.circle(surface, self.color, (px, py), max(1, round(4 - self.age * 9)))


class MagicSystem:
    def __init__(self, audio, arena_width=WIDTH, arena_height=HEIGHT):
        self.audio = audio
        self.arena_width, self.arena_height = arena_width, arena_height
        self.sound = audio.sound('magic.wav')
        self.projectiles = []
        self.impacts = []
        self.last_tick = pygame.time.get_ticks()

    def resume_after(self, elapsed):
        self.last_tick += elapsed

    def can_cast(self, fighter):
        spell = SPELLS.get(fighter.character.id)
        return bool(spell and 'gesture' in fighter.taunt_variants and fighter.mana >= spell.cost
                    and fighter.magic_cooldown <= 0 and fighter.magic_stun <= 0)

    def arm(self, fighter):
        if fighter.active_taunt_variant == 'gesture' and self.can_cast(fighter):
            fighter.magic_pending = True

    def stop(self, fighters):
        self.projectiles.clear()
        for fighter in fighters:
            fighter.magic_pending = False

    def update(self, fighters, active, enemy=None):
        now = pygame.time.get_ticks()
        dt = max(0.0, min((now - self.last_tick) / 1000, 0.1))
        self.last_tick = now
        for effect in self.impacts:
            effect.age += dt
        self.impacts = [effect for effect in self.impacts if effect.age < 0.3]
        if not active:
            self.stop(fighters)
            return
        for fighter in fighters:
            fighter.mana = min(MANA_MAX, fighter.mana + MANA_REGEN * dt)
            fighter.magic_cooldown = max(0.0, fighter.magic_cooldown - dt)
            fighter.magic_stun = max(0.0, fighter.magic_stun - dt)
        survivors = []
        hits = []
        for shot in self.projectiles:
            target = enemy if enemy is not None else fighters[1 - shot.owner]
            if target.health > 0 and shot.advance(dt, target):
                hits.append((shot, target))
            elif not shot.expired:
                survivors.append(shot)
        self.projectiles = survivors
        for shot, target in hits:
            if target.health <= 0:
                continue
            target.take_damage(shot.spell.damage)
            if hasattr(fighters[shot.owner],'combat'):
                fighters[shot.owner].combat.gain(18)
            target.magic_stun = max(target.magic_stun, shot.spell.stun)
            if shot.spell.knockback:
                target.rect.x += shot.direction * shot.spell.knockback
                target.rect.x = max(0, min(self.arena_width - target.rect.width, target.rect.x))
            self.impacts.append(Impact(shot.x, shot.y, shot.spell.color))
        # Снаряд появляется только на кадре действия, не при нажатии клавиши.
        for i, fighter in enumerate(fighters):
            if not fighter.magic_pending:
                continue
            if not fighter.taunting or fighter.hurt or fighter.health <= 0 or fighter.active_taunt_variant != 'gesture':
                fighter.magic_pending = False
                continue
            if fighter.animation.index < 1:
                continue
            fighter.magic_pending = False
            if not self.can_cast(fighter) or (enemy if enemy is not None else fighters[1-i]).health <= 0:
                continue
            spell = SPELLS[fighter.character.id]
            x, y = gesture_anchor(fighter, spell)
            fighter.mana -= spell.cost
            fighter.magic_cooldown = spell.cooldown
            self.projectiles.append(Projectile(i, spell, x, y, -1 if fighter.flip else 1, arena_width=self.arena_width))
            self.audio.play(self.sound)

    def draw(self, surface, fighters):
        for fighter in fighters:
            if fighter.magic_pending and fighter.taunting:
                spell = SPELLS[fighter.character.id]
                x, y = gesture_anchor(fighter, spell)
                pygame.draw.circle(surface, spell.color, (round(x), round(y)), 9, 2)
            if fighter.magic_stun > 0 and fighter.health > 0:
                pygame.draw.arc(surface, (95, 205, 255), fighter.rect.inflate(12, 12), 0.3, 5.8, 2)
        for shot in self.projectiles:
            shot.draw(surface)
        for effect in self.impacts:
            effect.draw(surface)
