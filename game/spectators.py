"""Два вымышленных преподавателя-зрителя и случайные реплики."""
import pygame
from .settings import ASSETS

LINES=('Вот это зачёт!', 'А где ваши конспекты?', 'Покажите комбинацию!', 'Перемена ещё не закончилась!')

class Spectators:
    def __init__(self):
        self.images=[]
        self.tick=0
        self.cache={}
        try:
            atlas=pygame.image.load(ASSETS/'characters'/'spectators'/'atlas.png').convert_alpha()
            w,h=atlas.get_size()
            for i in range(2):
                frame=atlas.subsurface((i*w//2,0,(i+1)*w//2-i*w//2,h)).copy()
                self.images.append(frame)
        except (pygame.error,OSError):
            pass
        self.font=pygame.font.Font(None,21)

    def update(self):
        self.tick+=1

    def draw(self,screen,transform):
        if not self.images:
            return
        scale,offset=transform
        # Координаты соседних окон на исходном сезонном фасаде.
        for i,(x,y) in enumerate(((1015,324),(1360,285))):
            size=max(1,round(46*scale))
            key=(i,size)
            if key not in self.cache:
                self.cache[key]=pygame.transform.smoothscale(self.images[i],(size,size))
            pos=(round(x*scale+offset[0]),round(y*scale+offset[1]))
            screen.blit(self.cache[key],pos)
        cycle=self.tick%850
        if 620<=cycle<800:
            line=LINES[(self.tick//850)%len(LINES)]
            text=self.font.render(line,True,(255,239,210))
            rect=text.get_rect(center=(500,180)).inflate(16,8)
            pygame.draw.rect(screen,(35,28,38),rect,border_radius=5)
            screen.blit(text,text.get_rect(center=rect.center))
