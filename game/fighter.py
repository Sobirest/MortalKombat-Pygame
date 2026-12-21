import pygame
from .animation import Animation, load_animations
from .audio import FighterVoice, ShuffleBag
from .settings import GRAVITY, GROUND, WIDTH
from .magic import MANA_MAX
from .arena_physics import supported, fall
from .combat import CombatState, CONTROLS, pressed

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
        if character.id=='ilin':
            self.taunt_variants['gesture']=(self.animation.frames['taunt'],None)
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
        self.combat = CombatState()
        self.victory = False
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

    def celebrate(self):
        self.victory = True
        frames,sound=self.taunt_variants.get('gesture',self.taunt_variants['default'])
        self.animation.frames['victory']=frames
        self.animation.durations['victory']=self.character.taunt_frame_ms
        if self.voice and sound is not None:
            self.voice.play('taunt',sound=sound)

    def prepare_guard(self, keys, enabled):
        # Оба бойца получают состояние блока ещё до обработки первого удара.
        self.combat.guard = (enabled and self.health>0 and self.grounded and
                            not (self.hurt or self.attacking or self.taunting or self.magic_stun>0)
                            and pressed(keys,CONTROLS[self.player][5]))

    def take_damage(self, damage):
        if self.health <= 0:
            return
        blocked = self.combat.guard
        damage = max(1, round(damage * .25)) if blocked and damage else damage
        self.health = max(0, self.health - damage)
        self.combat.gain(round(damage * .7))
        if blocked and self.health > 0:
            return
        self.hurt = True
        self.taunting = self.magic_pending = False
        if self.voice:
            self.voice.stop_walk()
            self.voice.play('death' if self.health == 0 else 'hurt')

    def update(self, keys, target, enabled=True):
        controls = CONTROLS[self.player]
        left, right, jump, attack1, attack2, block = controls
        can_act = enabled and self.health > 0 and not self.attacking and not self.hurt and not self.taunting and self.magic_stun <= 0
        was_grounded = self.grounded
        self.combat.begin(keys, controls, can_act, was_grounded)
        moving = False
        moved = False
        if can_act and not self.combat.guard:
            dx = (int(pressed(keys,right)) - int(pressed(keys,left))) * self.character.speed
            if self.combat.dash_ticks:
                dx = self.combat.dash_dir * self.character.speed * 3
            old_x = self.rect.x
            self.rect.x += dx
            self.rect.x = max(0, min(self.arena_width - self.rect.width, self.rect.x))
            moving = dx != 0
            moved = self.rect.x != old_x
            if pressed(keys,jump) and self.grounded:
                if self.voice:
                    self.voice.stop_walk()
                    self.voice.play('jump')
                self.velocity = -30
            if not self.cooldown and (pressed(keys,attack1) or pressed(keys,attack2)):
                self.attack_type = 1 if pressed(keys,attack1) else 2
                self.attacking = True
                if self.voice:
                    self.voice.stop_walk()
                    self.voice.play('attack' + str(self.attack_type))
                sound = self.sounds[self.attack_type - 1]
                if self.audio:
                    self.audio.play(sound)
                self.flip = target.rect.centerx < self.rect.centerx
                area = pygame.Rect(self.rect.centerx - (160 if self.flip else 0), self.rect.y, 160, self.rect.height)
                self.combat.strike = (area, self.attack_type)
                if area.colliderect(target.rect):
                    damage = self.character.damage[self.attack_type - 1]
                    combo = self.combat.landed_hit(self.attack_type)
                    target.take_damage(damage + 25 if combo else damage)
        self.velocity = fall(self.rect, self.velocity, GRAVITY, self.ground, self.platforms)
        self.combat.landed = not was_grounded and self.grounded
        self.flip = target.rect.centerx < self.rect.centerx
        self.cooldown = max(0, self.cooldown - 1)
        if self.hurt or self.health <= 0:
            self.taunting = False
        action = ('death' if self.health <= 0 else 'hurt' if self.hurt else 'attack' + str(self.attack_type) if self.attacking else 'victory' if self.victory else 'taunt' if self.taunting else 'jump' if not self.grounded else 'walk' if moving else 'idle')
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

    def visual_foot_x(self):
        image=self.animation.image
        bounds=image.get_bounding_rect(min_alpha=20)
        center=image.get_width()-bounds.centerx if self.flip else bounds.centerx
        return self.rect.x-self.character.offset[0]*self.character.scale+center

    def draw(self, screen):
        image = pygame.transform.flip(self.animation.image, self.flip, False)
        screen.blit(image, (self.rect.x - self.character.offset[0] * self.character.scale,
                            self.rect.y - self.character.offset[1] * self.character.scale))
