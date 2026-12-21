import pygame
from .animation import Animation, load_animations
from .audio import FighterVoice, ShuffleBag
from .settings import GRAVITY, GROUND, WIDTH
from .magic import MANA_MAX
from .arena_physics import supported, fall

class Fighter:
    def __init__(self, player, character, x, sounds, audio=None):
        self.arena_width, self.ground = WIDTH, GROUND
        self.platforms = ()
        self.player = player
        self.character = character
        width, height = character.hitbox
        self.rect = pygame.Rect(x, GROUND - height, width, height)
        cached = audio.visual_cache.get(character.id) if audio else None
        frames = dict(cached[0]) if cached else load_animations(character)
        self.animation = Animation(frames, character.frame_ms)
        self.sounds = sounds
        self.audio = audio
        self.voice = FighterVoice(audio, character, player) if audio else None
        self.taunt_variants = {'default': (self.animation.frames['taunt'], None)}
        self.taunt_bag = None
        if cached:
            self.taunt_variants = dict(cached[1])
        if audio and not cached:
            variants_dir = character.images / 'taunt_variants'
            for folder in sorted(variants_dir.glob('*')):
                if not folder.is_dir():
                    continue
                try:
                    images = [pygame.image.load(path).convert_alpha() for path in sorted(folder.glob('*.png'))]
                    voice = audio.load_sound(folder / 'voice.wav')
                    if not images or voice is None:
                        continue
                    size = character.sprite_size * character.scale
                    frames = []
                    for image in images:
                        # Исходные жесты крупнее базовых кадров; выравниваем масштаб и опору.
                        canvas = pygame.Surface((256, 256), pygame.SRCALPHA)
                        scaled = pygame.transform.smoothscale(image, (128, 128))
                        canvas.blit(scaled, (89, 49))
                        frames.append(pygame.transform.smoothscale(canvas, (size, size)))
                    self.taunt_variants[folder.name] = (frames, voice)
                except (pygame.error, OSError):
                    continue
            audio.visual_cache[character.id] = (dict(self.animation.frames), dict(self.taunt_variants))
        if audio:
            # Старая анимация и каждый её ранее доступный голос образуют отдельный комплект.
            default_frames = self.taunt_variants['default'][0]
            for index, sound in enumerate(self.voice.sounds.get('taunt', [])):
                variant_id = 'default' if index == 0 else f'default_{index + 1:02}'
                self.taunt_variants[variant_id] = (default_frames, sound)
            options = tuple(self.taunt_variants)
            self.taunt_bag = audio.taunt_history.get(character.id)
            if self.taunt_bag is None or self.taunt_bag.items != options:
                self.taunt_bag = ShuffleBag(options)
                audio.taunt_history[character.id] = self.taunt_bag
        self.taunting = False
        self.active_taunt_variant = None
        self.mana = MANA_MAX
        self.magic_cooldown = 0.0
        self.magic_stun = 0.0
        self.magic_pending = False
        self.last_taunt = None
        self.animation.durations = dict(character.frame_ms, taunt=character.taunt_frame_ms)
        self.health = character.health
        self.death_complete = False
        self.velocity = 0
        self.attacking = False
        self.hurt = False
        self.cooldown = 0
        self.attack_type = 0
        self.flip = player == 2

    @property
    def grounded(self):
        return self.velocity >= 0 and supported(self.rect, self.ground, self.platforms)

    def use_arena(self, width, ground, platforms, x):
        self.arena_width, self.ground = width, ground
        self.platforms = tuple(platforms)
        self.rect.x, self.rect.bottom = x, ground
        self.velocity = 0

    def taunt(self, variant=None):
        now = pygame.time.get_ticks()
        if (self.health <= 0 or self.hurt or self.attacking or self.taunting
                or self.magic_stun > 0 or not self.grounded):
            return False
        if self.last_taunt is not None and now - self.last_taunt < self.character.taunt_cooldown_ms:
            return False
        if self.voice and self.voice.channel and self.audio.enabled and not self.voice.can_play('taunt', now):
            return False
        if variant is None:
            variant = self.taunt_bag.next() if self.taunt_bag else 'default'
        if variant not in self.taunt_variants:
            return False
        self.active_taunt_variant = variant
        frames, sound = self.taunt_variants[variant]
        self.animation.frames['taunt'] = frames
        duration = self.character.taunt_frame_ms
        if sound is not None:
            duration = max(duration, int(sound.get_length() * 1000 / len(frames)) + 1)
        self.animation.durations['taunt'] = duration
        self.last_taunt = now
        self.taunting = True
        self.animation.set('taunt')
        if self.voice:
            self.voice.stop_walk()
            if sound is None:
                self.voice.play('taunt', now)
            else:
                self.voice.play('taunt', now, sound=sound)
        return True

    def take_damage(self, damage):
        if self.health <= 0:
            return
        self.health = max(0, self.health - damage)
        self.hurt = True
        self.taunting = self.magic_pending = False
        if self.voice:
            self.voice.stop_walk()
            self.voice.play('death' if self.health == 0 else 'hurt')

    def update(self, keys, target, enabled=True):
        left, right, jump, attack1, attack2 = ((pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_r, pygame.K_t) if self.player == 1 else (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_o, pygame.K_p))
        moving = False
        moved = False
        if enabled and self.health > 0 and not self.attacking and not self.hurt and not self.taunting and self.magic_stun <= 0:
            dx = (int(keys[right]) - int(keys[left])) * self.character.speed
            old_x = self.rect.x
            self.rect.x += dx
            self.rect.x = max(0, min(self.arena_width - self.rect.width, self.rect.x))
            moving = dx != 0
            moved = self.rect.x != old_x
            if keys[jump] and self.grounded:
                if self.voice:
                    self.voice.stop_walk()
                    self.voice.play('jump')
                self.velocity = -30
            if not self.cooldown and (keys[attack1] or keys[attack2]):
                self.attack_type = 1 if keys[attack1] else 2
                self.attacking = True
                if self.voice:
                    self.voice.stop_walk()
                    self.voice.play('attack' + str(self.attack_type))
                sound = self.sounds[self.attack_type - 1]
                if self.audio:
                    self.audio.play(sound)
                self.flip = target.rect.centerx < self.rect.centerx
                area = pygame.Rect(self.rect.centerx - (160 if self.flip else 0), self.rect.y, 160, self.rect.height)
                if area.colliderect(target.rect):
                    target.take_damage(self.character.damage[self.attack_type - 1])
        self.velocity = fall(self.rect, self.velocity, GRAVITY, self.ground, self.platforms)
        self.flip = target.rect.centerx < self.rect.centerx
        self.cooldown = max(0, self.cooldown - 1)
        if self.hurt or self.health <= 0:
            self.taunting = False
        action = ('death' if self.health <= 0 else 'hurt' if self.hurt else 'attack' + str(self.attack_type) if self.attacking else 'taunt' if self.taunting else 'jump' if not self.grounded else 'walk' if moving else 'idle')
        self.animation.set(action)
        animation_finished = self.animation.update()
        if self.voice:
            if action == 'walk' and enabled and moved:
                if not self.voice.walking or animation_finished:
                    self.voice.play('walk')
                self.voice.walking = True
            else:
                self.voice.stop_walk()
        if animation_finished:
            if action == 'death':
                self.death_complete = True
            elif action == 'taunt':
                self.taunting = False
                self.animation.set('idle')
            elif action in ('hurt', 'attack1', 'attack2'):
                self.hurt = self.attacking = False
                self.cooldown = 20

    def draw(self, screen):
        image = pygame.transform.flip(self.animation.image, self.flip, False)
        screen.blit(image, (self.rect.x - self.character.offset[0] * self.character.scale,
                            self.rect.y - self.character.offset[1] * self.character.scale))
