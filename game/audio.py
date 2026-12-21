"""Загрузка и управление музыкой, эффектами и голосами."""
import random

import pygame
from .settings import ASSETS, AUDIO_ENABLED, MUSIC_VOLUME, EFFECTS_VOLUME


class Audio:
    def __init__(self, enabled=AUDIO_ENABLED, music_volume=MUSIC_VOLUME,
                 effects_volume=EFFECTS_VOLUME):
        self.enabled = enabled
        self.missing_voices = set()
        self.voice_history = {}
        self.taunt_history = {}
        self.sound_cache = {}
        self.visual_cache = {}
        self.current_music = None
        self.music_volume = max(0.0, min(1.0, music_volume))
        self.effects_volume = max(0.0, min(1.0, effects_volume))
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error:
            pass

    def sound(self, name):
        return self.load_sound(ASSETS / 'audio' / name)

    def load_sound(self, path):
        path = str(path)
        if path not in self.sound_cache:
            try:
                self.sound_cache[path] = pygame.mixer.Sound(path)
            except (pygame.error, OSError):
                return None
        return self.sound_cache[path]

    def play(self, sound):
        if self.enabled and sound:
            sound.set_volume(self.effects_volume)
            sound.play()

    def music(self, scene='menu'):
        # Экран выбора использует музыку меню, пауза сохраняет позицию трека.
        tracks = {'menu': 'menu_theme.mp3', 'battle': 'battle_theme.mp3'}
        if not self.enabled or scene == self.current_music:
            return
        try:
            pygame.mixer.music.stop()
            self.current_music = None
            pygame.mixer.music.load(str(ASSETS / 'audio' / tracks[scene]))
            pygame.mixer.music.set_volume(self.music_volume)
            pygame.mixer.music.play(-1)
            self.current_music = scene
        except (pygame.error, OSError):
            pass

    def pause(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.pause()
            pygame.mixer.pause()

    def resume(self):
        if self.enabled and pygame.mixer.get_init():
            pygame.mixer.music.unpause()
            pygame.mixer.unpause()

    def stop_effects(self):
        if pygame.mixer.get_init():
            pygame.mixer.stop()


class ShuffleBag:
    """Перемешивает варианты и исключает повтор между циклами."""

    def __init__(self, items):
        self.items = tuple(items)
        self.remaining = []
        self.last = None

    def next(self):
        if not self.remaining:
            self.remaining = list(range(len(self.items)))
            random.shuffle(self.remaining)
            if len(self.remaining) > 1 and self.remaining[-1] == self.last:
                self.remaining[0], self.remaining[-1] = self.remaining[-1], self.remaining[0]
        index = self.remaining.pop()
        self.last = index
        return self.items[index]


class FighterVoice:
    """Один канал на бойца, без очереди и наложения его реплик."""

    def __init__(self, audio, character, player):
        from .settings import (VOICE_GAINS, VOICE_PRIORITIES, VOICE_COOLDOWNS_MS,
                               VOICE_VOLUME, VOICE_WALK_INTERVAL_MS, VOICE_FILE_GAINS)
        self.audio = audio
        self.priorities = VOICE_PRIORITIES
        self.cooldowns = VOICE_COOLDOWNS_MS
        self.volume = VOICE_VOLUME
        self.gains = VOICE_GAINS.get(character.id, {})
        self.sounds = {}
        self.bags = {}
        self.sound_gains = {}
        file_gains = VOICE_FILE_GAINS.get(character.id, {})
        self.walk_interval_range = VOICE_WALK_INTERVAL_MS
        self.walk_interval = 0
        self.last_played = {}
        self.current = None
        self.walking = False
        self.channel = None
        if pygame.mixer.get_init():
            pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
            pygame.mixer.set_reserved(2)
            self.channel = pygame.mixer.Channel(player - 1)
            self.channel.stop()
        for event in self.priorities:
            base = character.images / f'voice_{event}.wav'
            prefix = f'voice_{event}_'
            variants = sorted(path for path in character.images.glob(f'{prefix}*.wav')
                              if path.stem[len(prefix):].isdigit())
            paths = [base, *variants]
            sounds = []
            for path in paths:
                if path == base or path.exists():
                    sound = audio.load_sound(path)
                    if sound is not None:
                        sounds.append(sound)
                        self.sound_gains[id(sound)] = file_gains.get(path.name, 1.0)
                    elif path not in audio.missing_voices:
                        print(f'Предупреждение: голос недоступен: {path}')
                        audio.missing_voices.add(path)
            self.sounds[event] = sounds
            if sounds:
                history_key = (character.id, event)
                previous = audio.voice_history.get(history_key)
                if previous and len(previous.items) == len(sounds):
                    # Сохраняем позиции и порядок, заменяя звуковые объекты нового бойца.
                    previous.items = tuple(sounds)
                    self.bags[event] = previous
                else:
                    self.bags[event] = ShuffleBag(sounds)
                    audio.voice_history[history_key] = self.bags[event]

    def can_play(self, event, now):
        if not self.audio.enabled or self.channel is None:
            return False
        interval = self.walk_interval if event == 'walk' else self.cooldowns.get(event, 0)
        if event in self.last_played and now - self.last_played[event] < interval:
            return False
        if self.channel.get_busy() and self.current is not None:
            if event == self.current or self.priorities[event] <= self.priorities[self.current]:
                return False
        return True

    def play(self, event, now=None, sound=None):
        now = pygame.time.get_ticks() if now is None else now
        if not self.can_play(event, now) or (sound is None and event not in self.bags):
            return False
        # Вариант расходуется только при реальном запуске.
        if sound is None:
            sound = self.bags[event].next()
        self.channel.set_volume(max(0.0, min(1.0, self.volume * self.gains.get(event, 1.0) * self.sound_gains.get(id(sound), 1.0))))
        self.channel.play(sound)
        self.current = event
        self.last_played[event] = now
        if event == 'walk':
            self.walk_interval = max(random.randint(*self.walk_interval_range),
                                     round(sound.get_length() * 1000))
        return True

    def is_playing(self, event):
        """Проверяем именно реплику указанного события на канале бойца."""
        if self.channel is None or self.current != event:
            return False
        try:
            return self.channel.get_busy()
        except pygame.error:
            return False

    def stop_walk(self):
        self.walking = False
        if self.channel and self.current == 'walk':
            self.channel.stop()
            self.current = None

    def resume_after(self, elapsed):
        for event in self.last_played:
            self.last_played[event] += elapsed
