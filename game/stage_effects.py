"""Платформы с разрушением и эффекты сцены, без изменения масштаба бойцов."""
import math
import random
import pygame
from .settings import WIDTH,HEIGHT,GROUND

class Obstacles:
    def __init__(self, rects=(), theme="boss"):
        self.theme=theme
        self.items=[(pygame.Rect(r),2) for r in rects]
        self.seen=set()
        self.debris=[]

    @property
    def platforms(self):
        return tuple(r for r,hp in self.items)

    def damage(self, area, power=1):
        kept=[]
        for r,hp in self.items:
            if area.colliderect(r):
                hp-=power
            if hp<=0:
                self.debris.extend([[r.x+i*r.width/8,r.centery,(i-4)*1.5,-4-i%3,28] for i in range(9)])
            else:
                kept.append((r,hp))
        self.items=kept

    def update(self, fighters, shots, zones):
        for f in fighters:
            strike=f.combat.strike
            if strike and strike[1]==2:
                self.damage(strike[0].inflate(15,24))
        active=set()
        for shot in shots:
            key=id(shot); active.add(key)
            area=pygame.Rect(round(shot.x)-12,round(shot.y)-12,24,24)
            if key not in self.seen and any(area.colliderect(r) for r,_ in self.items):
                self.damage(area); self.seen.add(key)
        for z in zones:
            key=id(z); active.add(key)
            if z.hit and key not in self.seen:
                self.damage(z.rect,2); self.seen.add(key)
        self.seen.intersection_update(active)
        for d in self.debris:
            d[0]+=d[2];d[1]+=d[3];d[3]+=.4;d[4]-=1
        self.debris=[d for d in self.debris if d[4]>0]

    def draw(self, screen):
        for r,hp in self.items:
            if self.theme=='lecture':
                wood=(104,61,33)
                for x in (r.left+12,r.right-19):
                    pygame.draw.rect(screen,(75,47,30),(x,r.bottom,7,max(12,min(75,GROUND-r.bottom))))
                pygame.draw.rect(screen,wood,r,border_radius=3)
                pygame.draw.rect(screen,(203,147,85),r,2,border_radius=3)
            else:
                pygame.draw.rect(screen,(35,39,48),r,border_radius=4)
                pygame.draw.rect(screen,(194,157,101),r,2,border_radius=4)
            if hp==1:
                pygame.draw.lines(screen,(240,129,75),False,[(r.centerx-10,r.top),(r.centerx+2,r.centery),(r.centerx-4,r.bottom)],2)
        for x,y,_,_,life in self.debris:
            pygame.draw.rect(screen,(170,140,105),(int(x),int(y),7,5))


class SceneEffects:
    def __init__(self):
        self.tick=0
        self.dust=[]
        self.shake=0
        self.weather=0.
        self.rng=random.Random(44)
        self.overlay=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA)

    def update(self,fighters,storm=False):
        self.tick+=1
        self.weather=max(0.,min(1.,self.weather+max(-.012,min(.018,float(storm)-self.weather))))
        self.shake=max(0,self.shake-1)
        for f in fighters:
            if f.combat.landed:
                for _ in range(7):
                    self.dust.append([f.rect.centerx,f.rect.bottom,self.rng.uniform(-2.2,2.2),self.rng.uniform(-3,-.5),20])
            if f.combat.combo_banner==75:
                self.shake=8
        for p in self.dust:
            p[0]+=p[2];p[1]+=p[3];p[3]+=.13;p[4]-=1
        self.dust=[p for p in self.dust if p[4]>0]

    def shadow(self,screen,fighter):
        height=max(0,GROUND-fighter.rect.bottom)
        width=max(25,84-height//4)
        shadow=pygame.Surface((width,16),pygame.SRCALPHA)
        pygame.draw.ellipse(shadow,(10,10,20,max(28,110-height//2)),shadow.get_rect())
        x=fighter.visual_foot_x() if hasattr(fighter,'visual_foot_x') else fighter.rect.centerx
        screen.blit(shadow,shadow.get_rect(center=(x,GROUND-2)))

    def fighter_overlay(self,screen,f):
        if f.combat.guard:
            pygame.draw.arc(screen,(118,216,255),f.rect.inflate(24,12),-1.6,1.6,4)
        if f.combat.dash_ticks:
            for i in range(3):
                x=f.rect.centerx-f.combat.dash_dir*(55+15*i)
                pygame.draw.line(screen,(200,220,245),(x,f.rect.centery+10*i),(x-f.combat.dash_dir*20,f.rect.centery+10*i),2)
        if f.combat.combo_banner:
            font=pygame.font.Font(None,26)
            text=font.render('КОМБО!',True,(255,220,105));screen.blit(text,text.get_rect(midbottom=(f.rect.centerx,f.rect.top-12)))

    def draw(self,screen):
        for x,y,_,_,life in self.dust:
            pygame.draw.circle(screen,(197,179,156),(int(x),int(y)),max(1,life//5))
        if self.weather>0:
            self.overlay.fill((12,22,56,round(105*self.weather)))
            for i in range(52):
                x=(i*127-self.tick*4)%WIDTH;y=(i*71+self.tick*11)%HEIGHT
                pygame.draw.line(self.overlay,(172,197,245,round(160*self.weather)),(x,y),(x-8,y+22),1)
            if self.tick%180<5:
                self.overlay.fill((180,202,255,90))
            screen.blit(self.overlay,(0,0))

    def shake_frame(self,screen):
        if self.shake:
            copy=screen.copy()
            dx=round(math.sin(self.tick*2)*self.shake*.55)
            dy=round(math.cos(self.tick*2)*self.shake*.4)
            screen.blit(copy,(dx,dy))
