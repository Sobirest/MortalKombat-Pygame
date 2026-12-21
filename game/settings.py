from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'src' / 'assets'
WIDTH, HEIGHT, FPS = 1000, 600, 60
GRAVITY = 2
GROUND = HEIGHT - 110
IDLE_FRAME_DURATION_MS = 250
AUDIO_ENABLED = True
MUSIC_VOLUME = 0.075
EFFECTS_VOLUME = 0.5
FRAME_MS = {'idle': IDLE_FRAME_DURATION_MS, 'walk': 100, 'jump': 100, 'attack1': 100, 'attack2': 100, 'hurt': 100, 'death': 100}

# Общая громкость голосов и индивидуальные коэффициенты по результатам RMS-анализа.
VOICE_VOLUME = 0.85
VOICE_GAINS = {
    'player1': {'walk': 1.0, 'attack1': 1.0, 'attack2': 1.0, 'hurt': 1.0,
                'jump': 0.78, 'taunt': 0.74, 'death': 0.88},
    'player2': {'walk': 1.0, 'attack1': 1.0, 'attack2': 1.0, 'hurt': 0.65,
                'jump': 0.95, 'taunt': 0.98, 'death': 1.0},
    'player3': {'walk': 0.62, 'attack1': 0.47, 'attack2': 0.37, 'hurt': 0.58,
                'jump': 0.58, 'taunt': 0.58, 'death': 0.68},
}
VOICE_PRIORITIES = {'walk': 10, 'taunt': 45, 'jump': 55,
                    'attack1': 70, 'attack2': 70, 'hurt': 80, 'death': 100}
VOICE_COOLDOWNS_MS = {'jump': 400, 'hurt': 200, 'taunt': 500}
VOICE_WALK_INTERVAL_MS = (2500, 3500)

# Дополнительная коррекция громких вариантов по измеренному RMS.
VOICE_FILE_GAINS = {
    'player2': {'voice_jump_02.wav': 0.45, 'voice_jump_03.wav': 0.52,
                'voice_attack1_02.wav': 0.44, 'voice_attack1_03.wav': 0.31,
                'voice_walk_02.wav': 0.61, 'voice_walk_03.wav': 0.60,
                'voice_death_05.wav': 0.56},
}
