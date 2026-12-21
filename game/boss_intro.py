"""Неблокирующая сцена: реплика из окна, путь внутри здания, выход из двери."""
import pygame

WINDOW_END = 2.8
HIDE_END = 4.0
INTRO_END = 7.0
INTRO_LINE = 'Так, хватит! Сейчас спущусь и сам покажу, как надо!'


def smooth(t):
    t = max(0.0, min(1.0,t))
    return t*t*(3-2*t)


class BossIntro:
    def __init__(self, frames, window_rect, door, arrival, sprites):
        self.frames = tuple(frames)
        self.window_rect = pygame.Rect(window_rect)
        self.door = door
        self.arrival = arrival
        self.sprites = sprites
        self.elapsed = 0.0
        self.font = pygame.font.Font(None, 24)
        self.scaled = [pygame.transform.smoothscale(f, self.window_rect.size) for f in self.frames]

    @property
    def stage(self):
        return ('window' if self.elapsed < WINDOW_END else 'inside' if self.elapsed < HIDE_END
                else 'walk' if self.elapsed < INTRO_END else 'done')

    @property
    def done(self):
        return self.elapsed >= INTRO_END

    def update(self, dt):
        self.elapsed = min(INTRO_END,self.elapsed + max(0.0,dt))

    def walk_pose(self):
        t = max(0.0,min(1.0,(self.elapsed-HIDE_END)/(INTRO_END-HIDE_END)))
        # Сначала несколько шагов по лестнице, затем выход на передний план.
        middle = (self.door[0]+22, self.door[1]+(self.arrival[1]-self.door[1])*.24)
        if t < .3:
            u=smooth(t/.3); a,b=self.door,middle
        else:
            u=smooth((t-.3)/.7); a,b=middle,self.arrival
        foot=(a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u)
        scale=.35+.65*smooth(t)
        return foot,scale,t

    def draw(self, screen):
        if self.stage == 'window':
            fade = max(0.0,min(1.0,(WINDOW_END-self.elapsed)/.5))
            alpha = round(255*min(fade,self.elapsed/.2))
            if self.scaled:
                image=self.scaled[int(self.elapsed/.14)%len(self.scaled)].copy()
                image.set_alpha(alpha)
                screen.blit(image,self.window_rect)
            text=self.font.render(INTRO_LINE,True,(255,239,214)); rect=text.get_rect(midbottom=(self.window_rect.centerx,self.window_rect.top-10)).inflate(24,18)
            rect.clamp_ip(screen.get_rect())
            bubble=pygame.Surface(rect.size,pygame.SRCALPHA)
            pygame.draw.rect(bubble,(25,22,32),bubble.get_rect(),border_radius=9)
            pygame.draw.rect(bubble,(200,145,90),bubble.get_rect(),2,border_radius=9)
            bubble.blit(text,text.get_rect(center=bubble.get_rect().center));bubble.set_alpha(alpha)
            screen.blit(bubble,rect)
        elif self.stage == 'walk':
            foot,scale,t=self.walk_pose()
            # Небольшая перспектива размытия/появления в дверном проёме заменяется
            # натуральным ростом карточки по мере подхода к переднему плану.
            opacity=round(255*min(1.0,t*12))
            self.sprites.draw(screen,foot,'walk',self.elapsed-HIDE_END,flip=self.arrival[0]<self.door[0],perspective=scale,opacity=opacity)
