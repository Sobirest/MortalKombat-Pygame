import pygame
from .animation import load_animations
from .menu import Menu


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

    @staticmethod
    def load_portrait(character):
        try:
            image = pygame.image.load(character.portrait).convert_alpha()
        except (pygame.error, OSError):
            image = load_animations(character)['idle'][0]
        return pygame.transform.smoothscale(image, (180, 180))

    def click(self, pos):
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
        prompt = f'Игрок {len(self.selected) + 1}: выберите персонажа' if len(self.selected) < 2 else 'Оба персонажа выбраны'
        Menu.centered(screen, font, prompt, 'white', (500, 120))
        pygame.draw.rect(screen, (65, 75, 95), self.back_button, border_radius=5)
        Menu.centered(screen, font, 'НАЗАД', 'white', self.back_button.center)
        for card, character, portrait in zip(self.cards, self.characters, self.portraits):
            selected = character in self.selected
            pygame.draw.rect(screen, (65, 85, 110) if selected else (45, 52, 68), card, border_radius=8)
            pygame.draw.rect(screen, (245, 190, 70) if selected else (120, 130, 150), card, 3, border_radius=8)
            screen.blit(portrait, portrait.get_rect(center=(card.centerx, card.y + 100)))
            name = font.render(character.name, True, 'white')
            screen.blit(name, name.get_rect(center=(card.centerx, card.y + 210)))
            if selected:
                label = font.render(f'PLAYER {self.selected.index(character) + 1}', True, (255, 210, 90))
                screen.blit(label, label.get_rect(center=(card.centerx, card.y + 245)))
        if len(self.selected) == 2:
            pygame.draw.rect(screen, (120, 65, 45), self.start_button, border_radius=6)
            Menu.centered(screen, font, 'НАЧАТЬ ПОЕДИНОК', 'white', self.start_button.center)
