"""Суперприёмы с подготовкой, видимыми зонами и отдельной шкалой энергии."""
from dataclasses import dataclass
import math
import pygame
from .combat import SUPER_MAX

POWERS = {
    'player2': ('ГРОЗА', (90, 206, 255), 20, 'lightning'),
    'player1': ('ОГНЕННЫЙ ДОЖДЬ', (255, 125, 45), 23, 'fire'),
    'player3': ('ЧЁРНАЯ ДЫРА', (176, 89, 255), 24, 'shadow'),
    'ilin': ('БУРЯ МЕЧЕЙ', (255, 221, 130), 25, 'swords'),
}

@dataclass
class SuperZone:
    x: int
    y: int
    kind: str
    color: tuple
    damage: int
    target: object
    delay: int
    ticks: int = 0
    hit: bool = False

    @property
    def rect(self):
        return pygame.Rect(self.x-89,self.y-200,178,210)

    def update(self):
        self.ticks += 1
        if self.kind == 'shadow' and self.ticks < self.delay and self.target.health > 0:
            dx = self.x-self.target.rect.centerx
            self.target.rect.x += max(-4,min(4,dx))
            self.target.rect.x = max(0,min(self.target.arena_width-self.target.rect.width,self.target.rect.x)) if hasattr(self.target,'arena_width') else max(0,min(1000-self.target.rect.width,self.target.rect.x))
        if not self.hit and self.ticks >= self.delay:
            self.hit = True
            if self.target.health > 0 and self.rect.colliderect(self.target.rect):
                self.target.take_damage(self.damage)
        return self.ticks < self.delay+18

    def draw(self, screen):
        x,y = self.x,self.y
        t = self.ticks
        if not self.hit:
            pygame.draw.ellipse(screen,self.color,(x-89,y-13,178,26),3)
            pygame.draw.ellipse(screen,(255,239,220),(x-25,y-5,50,10),2)
        elif self.kind == 'lightning':
            points=[(x+int(math.sin(i*2.7+t*.7)*22),y-i*32) for i in range(13)]
            pygame.draw.lines(screen,self.color,False,points,12)
            pygame.draw.lines(screen,(241,253,255),False,points,4)
        elif self.kind == 'fire':
            for i in range(5):
                px=x+(i-2)*28; py=y-((t-self.delay+i*5)%18)*13
                pygame.draw.circle(screen,self.color,(px,py),17)
                pygame.draw.circle(screen,(255,224,142),(px,py),8)
        elif self.kind == 'shadow':
            pygame.draw.circle(screen,(27,13,49),(x,y-75),65)
            for i in range(3):
                pygame.draw.arc(screen,self.color,(x-72+i*13,y-147+i*13,144-i*26,144-i*26),t*.4+i,t*.4+i+4,4)
        else:
            for i in range(3):
                pygame.draw.arc(screen,self.color,(x-90+i*10,y-185+i*15,180-i*20,180-i*20),t*.55+i,t*.55+i+3.8,5)


class SuperSystem:
    def __init__(self):
        self.pending=[]
        self.zones=[]
        self.label=''
        self.banner=0

    def cast(self, fighter, target):
        if fighter.combat.energy < SUPER_MAX or fighter.health <= 0 or target.health <= 0:
            return False
        if not fighter.taunt('gesture' if 'gesture' in fighter.taunt_variants else 'default'):
            return False
        fighter.combat.energy=0
        fighter.magic_pending=False
        self.pending.append((fighter,target,22))
        self.label=POWERS[fighter.character.id][0]
        self.banner=100
        return True

    def update(self):
        self.banner=max(0,self.banner-1)
        remaining=[]
        for fighter,target,ticks in self.pending:
            if fighter.health <= 0 or target.health <= 0 or fighter.hurt:
                continue
            if ticks>1 and fighter.animation.index < 1:
                remaining.append((fighter,target,ticks-1))
                continue
            _,color,damage,kind=POWERS[fighter.character.id]
            # Три последовательные зоны; противник может выйти из них.
            x=target.rect.centerx
            y=target.rect.bottom if getattr(target,'grounded',getattr(target,'velocity',1)==0) else getattr(target,'ground',490)
            for i,dx in enumerate((0,-75,75)):
                self.zones.append(SuperZone(max(60,min(940,x+dx)),y,kind,color,damage,target,18+i*19))
        self.pending=remaining
        self.zones=[z for z in self.zones if z.update()]

    def draw(self,screen,font):
        for zone in self.zones:
            zone.draw(screen)
        if self.banner:
            text=font.render(self.label,True,(255,230,150))
            screen.blit(text,text.get_rect(center=(500,155)))
