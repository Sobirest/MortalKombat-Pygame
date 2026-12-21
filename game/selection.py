import pygame
from .animation import load_animations
from .menu import Menu
from .modes import MODES, MAPS
from .characters import SECRET_ILIN


class Selection:
    def __init__(self, characters):
        self.characters = list(characters)
        self.selected = []
        card_width = min(240, 920 // max(1, len(self.characters)) - 20)
        spacing = card_width + 20
        left = (1000 - (spacing * len(self.characters) - 20)) // 2
        self.cards = [pygame.Rect(left + i * spacing, 175, card_width, 270)
                      for i in range(len(self.characters))]
        self.start_button = pygame.Rect(365, 490, 270, 55)
        self.back_button = pygame.Rect(25, 25, 100, 40)
        self.portraits = [self.load_portrait(character) for character in self.characters]
        self.mode_index = self.map_index = 0
        self.mode_button = pygame.Rect(155,76,335,35)
        self.map_button = pygame.Rect(510,76,335,35)

    @property
    def mode(self):
        return MODES[self.mode_index][0]

    @property
    def map_id(self):
        return MAPS[self.map_index][0]

    def reveal_secret(self):
        if SECRET_ILIN in self.characters:
            return
        self.characters.append(SECRET_ILIN)
        width = 210
        self.cards = [pygame.Rect(50+i*230,175,width,270) for i in range(len(self.characters))]
        self.portraits.append(self.load_portrait(SECRET_ILIN))

    @staticmethod
    def load_portrait(character):
        if character.id == 'ilin':
            from .boss_sprites import BossSprites
            image=BossSprites().frames[0]
            w,h=image.get_size()
            # Крупный портрет, а не уменьшенная карточка в полный рост.
            crop=image.subsurface((max(0,w//2-h//5),0,min(w-w//2+h//5,h*2//5),max(1,h*2//5)))
            return pygame.transform.smoothscale(crop,(180,180))
        try:
            image = pygame.image.load(character.portrait).convert_alpha()
        except (pygame.error, OSError):
            image = load_animations(character)['idle'][0]
        return pygame.transform.smoothscale(image, (180, 180))

    def click(self, pos):
        if self.mode_button.collidepoint(pos):
            self.mode_index = (self.mode_index+1)%len(MODES)
            return
        if self.map_button.collidepoint(pos):
            self.map_index = (self.map_index+1)%len(MAPS)
            return
        if self.back_button.collidepoint(pos):
            return 'back'
        if len(self.selected) == 2:
            if self.start_button.collidepoint(pos):
                return 'start'
            return None
        for card, character in zip(self.cards, self.characters):
            if card.collidepoint(pos) and character not in self.selected:
                self.selected.append(character)
                break
        return None

    def draw(self, screen, font, background=None):
        if background is None:
            screen.fill((24, 29, 43))
        else:
            screen.blit(background, (0, 0))
        Menu.centered(screen, font, 'Выберите два персонажа', 'white', (500, 45))
        for rect,label in ((self.mode_button,MODES[self.mode_index][1]),(self.map_button,MAPS[self.map_index][1])):
            pygame.draw.rect(screen,(58,48,53),rect,border_radius=5)
            pygame.draw.rect(screen,(195,147,94),rect,1,border_radius=5)
            Menu.centered(screen,pygame.font.Font(None,25),label+'  >',(255,231,193),rect.center)
        prompt = f'Игрок {len(self.selected) + 1}: выберите персонажа' if len(self.selected) < 2 else 'Оба персонажа выбраны'
        Menu.centered(screen, font, prompt, 'white', (500, 145))
        pygame.draw.rect(screen, (65, 75, 95), self.back_button, border_radius=5)
        Menu.centered(screen, font, 'НАЗАД', 'white', self.back_button.center)
        for card, character, portrait in zip(self.cards, self.characters, self.portraits):
            selected = character in self.selected
            pygame.draw.rect(screen, (65, 85, 110) if selected else (45, 52, 68), card, border_radius=8)
            pygame.draw.rect(screen, (245, 190, 70) if selected else (120, 130, 150), card, 3, border_radius=8)
            screen.blit(portrait, portrait.get_rect(center=(card.centerx, card.y + 100)))
            name = pygame.font.Font(None,30 if len(self.characters)>3 else 36).render(character.name, True, 'white')
            screen.blit(name, name.get_rect(center=(card.centerx, card.y + 210)))
            if selected:
                label = font.render(f'PLAYER {self.selected.index(character) + 1}', True, (255, 210, 90))
                screen.blit(label, label.get_rect(center=(card.centerx, card.y + 245)))
        if len(self.selected) == 2:
            pygame.draw.rect(screen, (120, 65, 45), self.start_button, border_radius=6)
            Menu.centered(screen, font, 'НАЧАТЬ ПОЕДИНОК', 'white', self.start_button.center)
