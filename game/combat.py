"""Дополнительные боевые механики; счётчики обновляются только во время боя."""
import pygame

SUPER_MAX = 100
CONTROLS = {
    1: (pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_r, pygame.K_t, pygame.K_s),
    2: (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_o, pygame.K_p, pygame.K_DOWN)
}


def pressed(keys, key):
    try:
        return bool(keys[key])
    except (IndexError, KeyError, TypeError):
        return False


class CombatState:
    def __init__(self):
        self.guard = False
        self.energy = 0
        self.combo = []
        self.combo_ticks = 0
        self.combo_banner = 0
        self.last_tap = [999, 999]
        self.was_down = [False, False]
        self.dash_ticks = 0
        self.dash_dir = 0
        self.dash_cooldown = 0
        self.strike = None
        self.landed = False

    def begin(self, keys, controls, can_act, grounded):
        self.strike = None
        self.landed = False
        self.combo_ticks = max(0, self.combo_ticks-1)
        self.combo_banner = max(0, self.combo_banner-1)
        if not self.combo_ticks:
            self.combo.clear()
        self.dash_ticks = max(0, self.dash_ticks-1)
        self.dash_cooldown = max(0, self.dash_cooldown-1)
        self.guard = can_act and grounded and pressed(keys, controls[5])
        for i, key in enumerate(controls[:2]):
            down = pressed(keys, key)
            self.last_tap[i] += 1
            if down and not self.was_down[i]:
                if self.last_tap[i] <= 17 and can_act and not self.guard and not self.dash_cooldown:
                    self.dash_ticks = 9
                    self.dash_dir = -1 if i == 0 else 1
                    self.dash_cooldown = 35
                self.last_tap[i] = 0
            self.was_down[i] = down
        if not can_act or self.guard:
            self.dash_ticks = 0

    def gain(self, n):
        self.energy = min(SUPER_MAX, self.energy + max(0,n))

    def landed_hit(self, attack):
        if self.combo and self.combo[-1] == attack:
            self.combo.clear()
        self.combo.append(attack)
        self.combo_ticks = 120
        self.gain(18)
        if len(self.combo) == 3:
            self.combo.clear()
            self.combo_banner = 75
            self.gain(12)
            return True
        return False
