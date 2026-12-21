import pygame
from .settings import ASSETS, WIDTH, HEIGHT, FPS
from .audio import Audio
from .battle import Battle
from .menu import Menu
from .characters import CHARACTERS
from .selection import Selection
from .display import Display
from .boss_settings import load_settings, save_settings
from .boss_settings_menu import BossSettingsMenu

class App:
    def run(self):
        pygame.init()
        display = Display()
        screen = display.screen
        pygame.display.set_caption('PyGame - Гриша Глеб Егор')
        clock = pygame.time.Clock()
        font = pygame.font.Font(None, 36)
        menu = Menu(font)
        boss_settings = load_settings()
        settings_menu = None
        try:
            background = pygame.transform.scale(pygame.image.load(ASSETS / 'backgrounds' / 'arena.png').convert(), (WIDTH, HEIGHT))
        except (pygame.error, OSError):
            background = pygame.Surface((WIDTH, HEIGHT))
            background.fill((35, 35, 45))
        audio = Audio()
        audio.music()
        state, battle, winner = 'menu', None, None
        selection = None
        play_button = menu.play_button
        running = True
        held_taunts = set()
        held_supers = set()
        boss_keys = {pygame.K_q, pygame.K_w, pygame.K_a}
        held_boss_keys = set()
        boss_latched = False
        pause_started = 0
        pause_selection = 0
        pause_buttons = [pygame.Rect(370, 250 + i * 65, 260, 50) for i in range(3)]
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    display.resize(event.size)
                elif event.type == pygame.KEYUP:
                    held_taunts.discard(event.key)
                    held_supers.discard(event.key)
                    held_boss_keys.discard(event.key)
                    if event.key in boss_keys:
                        boss_latched = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in boss_keys:
                        held_boss_keys.add(event.key)
                    if event.key == pygame.K_F11 or (event.key == pygame.K_f and pygame.key.get_mods() & pygame.KMOD_CTRL and pygame.key.get_mods() & pygame.KMOD_META):
                        display.toggle()
                        continue
                    if state == 'settings':
                        result = settings_menu.key(event.key)
                        if result == 'save':
                            try:
                                save_settings(settings_menu.settings)
                            except OSError:
                                settings_menu.error = 'Не удалось сохранить настройки'
                            else:
                                boss_settings = settings_menu.settings
                                state = 'menu'
                        elif result == 'back':
                            state = 'menu'
                        continue
                    if state == 'menu' and event.key == pygame.K_F2:
                        settings_menu = BossSettingsMenu(boss_settings)
                        state = 'settings'
                        continue
                    if state=='selection' and event.key==pygame.K_F3:
                        selection.reveal_secret()
                        continue
                    if state=='battle' and event.key==pygame.K_F4:
                        battle.easter_egg()
                        continue
                    if event.key in (pygame.K_b,pygame.K_u):
                        if event.key not in held_supers and state=='battle':
                            battle.super_attack(1 if event.key==pygame.K_b else 2)
                        held_supers.add(event.key)
                    if event.key in (pygame.K_f, pygame.K_l, pygame.K_g, pygame.K_k):
                        if event.key not in held_taunts and state == 'battle':
                            player = 1 if event.key in (pygame.K_f, pygame.K_g) else 2
                            if event.key in (pygame.K_g, pygame.K_k):
                                battle.taunt(player, magical=True)
                            else:
                                battle.taunt(player)
                        held_taunts.add(event.key)
                    if event.key == pygame.K_ESCAPE:
                        if state == 'battle':
                            pause_started = pygame.time.get_ticks()
                            battle.pause(pause_started)
                            pause_selection = 0
                            audio.pause()
                            state = 'pause'
                        elif state == 'pause':
                            battle.resume_after(pygame.time.get_ticks() - pause_started)
                            audio.resume()
                            state = 'battle'
                        elif state == 'selection':
                            state = 'menu'
                        else:
                            running = False
                    elif state == 'pause' and event.key in (pygame.K_UP, pygame.K_DOWN):
                        direction = -1 if event.key == pygame.K_UP else 1
                        pause_selection = (pause_selection + direction) % len(pause_buttons)
                    elif event.key == pygame.K_RETURN:
                        if state in ('menu', 'winner'):
                            selection = Selection(CHARACTERS.values())
                            state = 'selection'
                        elif state == 'pause':
                            if pause_selection == 0:
                                battle.resume_after(pygame.time.get_ticks() - pause_started)
                                audio.resume()
                                state = 'battle'
                            elif pause_selection == 1:
                                audio.stop_effects()
                                audio.music('menu')
                                audio.resume()
                                battle = None
                                state = 'menu'
                            else:
                                running = False
                        elif state == 'selection' and len(selection.selected) == 2:
                            battle = Battle(audio, background, selection.selected, boss_settings=boss_settings, mode=selection.mode, map_id=selection.map_id)
                            audio.music('battle')
                            state = 'battle'
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    event.pos = display.logical_pos(event.pos)
                    if state == 'settings':
                        result = settings_menu.click(event.pos)
                        if result == 'save':
                            try:
                                save_settings(settings_menu.settings)
                            except OSError:
                                settings_menu.error = 'Не удалось сохранить настройки'
                            else:
                                boss_settings = settings_menu.settings
                                state = 'menu'
                        elif result == 'back':
                            state = 'menu'
                    elif state == 'menu' and menu.settings_button.collidepoint(event.pos):
                        settings_menu = BossSettingsMenu(boss_settings)
                        state = 'settings'
                    elif state == 'pause':
                        if pause_buttons[0].collidepoint(event.pos):
                            battle.resume_after(pygame.time.get_ticks() - pause_started)
                            audio.resume()
                            state = 'battle'
                        elif pause_buttons[1].collidepoint(event.pos):
                            audio.stop_effects()
                            audio.music('menu')
                            audio.resume()
                            battle = None
                            state = 'menu'
                        elif pause_buttons[2].collidepoint(event.pos):
                            running = False
                    elif state == 'selection':
                        result = selection.click(event.pos)
                        if result == 'back':
                            state = 'menu'
                        elif result == 'start':
                            battle = Battle(audio, background, selection.selected, boss_settings=boss_settings, mode=selection.mode, map_id=selection.map_id)
                            audio.music('battle')
                            state = 'battle'
                    elif state in ('menu', 'winner') and play_button.collidepoint(event.pos):
                        if state == 'menu':
                            menu.draw_main(screen, event.pos, pressed=True)
                            display.present()
                        selection = Selection(CHARACTERS.values())
                        state = 'selection'
            if state == 'battle' and boss_keys.issubset(held_boss_keys) and not boss_latched:
                boss_latched = True
                battle.summon_boss()
            if state == 'battle':
                winner = battle.update(pygame.key.get_pressed())
            logical_size = battle.logical_size if battle is not None and state in ('battle','pause') else (WIDTH, HEIGHT)
            display.set_logical_size(logical_size)
            screen = display.screen
            dx, dy = (logical_size[0] - WIDTH)//2, (logical_size[1] - HEIGHT)//2
            pause_buttons = [pygame.Rect(370+dx, 250+dy+i*65, 260, 50) for i in range(3)]
            screen.blit(background, (0, 0))
            if state == 'battle':
                battle.draw(screen, font)
                if winner is not None:
                    audio.music('menu')
                    state = 'winner'
            elif state == 'settings':
                settings_menu.draw(screen, menu.background, display.logical_pos(pygame.mouse.get_pos()))
            elif state == 'selection':
                selection.draw(screen, font, menu.selection_background)
            elif state == 'pause':
                battle.draw(screen, font)
                overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 190))
                screen.blit(overlay, (0, 0))
                title = font.render('ПАУЗА', True, 'white')
                screen.blit(title, title.get_rect(center=(500+dx, 200+dy)))
                for index, (rect, label) in enumerate(zip(pause_buttons, ('ПРОДОЛЖИТЬ', 'ГЛАВНОЕ МЕНЮ', 'ВЫХОД'))):
                    color = (160, 62, 49) if index == pause_selection else (65, 75, 95)
                    pygame.draw.rect(screen, color, rect, border_radius=5)
                    Menu.centered(screen, font, label, 'white', rect.center)
            elif state == 'winner':
                menu.draw(screen, f'ПОБЕДИТЕЛЬ: {winner}', ['Enter — новый бой', 'ESC — выход'])
                pygame.draw.rect(screen, 'white', play_button, 2)
            else:
                menu.draw_main(screen, display.logical_pos(pygame.mouse.get_pos()))
            display.present()
            slow=state=='battle' and battle is not None and (pygame.time.get_ticks()<battle.slow_until or (battle.encounter and battle.encounter.result and battle.encounter.elapsed-battle.encounter.finished_at<.45))
            frame_ms=clock.tick(FPS//2 if slow else FPS)
            if slow:
                # Половинная частота физики и замедленные таймеры кадров анимаций.
                for fighter in battle.fighters:
                    fighter.animation.updated+=frame_ms//2
        pygame.quit()
