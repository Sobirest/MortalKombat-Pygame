"""Игровые режимы, карты и контроллер компьютерного противника."""
import pygame
from .settings import WIDTH,HEIGHT,ASSETS
from .combat import CONTROLS,pressed

MODES=(('tournament','Турнир'),('duel','Игрок против игрока'),('bot','Игрок против бота'),
       ('coop','Двое против Ильина'),('survival','Выживание'),('training','Тренировка'))
MAPS=(('auto','Двор: смена сезонов'),('lecture','Аудитория'),('corridor','Коридор'),
      ('roof','Крыша'),('night','Ночной двор'))
MAP_RECTS={
    'lecture': ((65,418,205,15),(730,418,205,15),(390,300,220,15)),
    'corridor': ((100,380,155,15),(745,380,155,15)),
    'roof': ((370,350,260,15),),
    'night': ((340,375,320,15),),
}

def load_extra_arenas():
    try:
        atlas=pygame.image.load(ASSETS/'backgrounds'/'extra_arenas.png').convert()
        w,h=atlas.get_size()
        return {key:pygame.transform.smoothscale(atlas.subsurface((col*w//2,row*h//2,(col+1)*w//2-col*w//2,(row+1)*h//2-row*h//2)),(WIDTH,HEIGHT))
                for i,(key,_) in enumerate(MAPS[1:]) for row,col in [divmod(i,2)]}
    except (OSError, pygame.error):
        return {}


class Bot:
    def __init__(self):
        self.tick=0

    def keys(self, player, fighter, target, original, wave=1, passive=False):
        self.tick+=1
        left,right,jump,attack1,attack2,guard=CONTROLS[player]
        commands={k:False for k in CONTROLS[player]}
        dx=target.rect.centerx-fighter.rect.centerx
        if not passive and fighter.health>0:
            cycle=self.tick%max(30,75-wave*2)
            commands[left]=dx < -90
            commands[right]=dx > 90
            commands[jump]=(target.rect.bottom < fighter.rect.bottom-35 and abs(dx)<250) or cycle==12
            commands[guard]=abs(dx)<145 and getattr(target,'attacking',False) and cycle<32
            if abs(dx)<145 and abs(target.rect.bottom-fighter.rect.bottom)<110 and not commands[guard]:
                commands[attack1]=cycle%16<4
                commands[attack2]=cycle%16>=8 and cycle%16<12
        return KeyProxy(original,commands)

class KeyProxy:
    def __init__(self,original,commands):
        self.original=original
        self.commands=commands

    def __getitem__(self,key):
        return self.commands[key] if key in self.commands else pressed(self.original,key)
