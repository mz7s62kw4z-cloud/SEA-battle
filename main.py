"""Морская баталия — игра в кораблики по книге О. Орлова «Кораблики и солдатики» (1989).

Запуск:  python main.py
Сервер:  python -m net.server --port 5577
Телефонный интерфейс на ПК (для проверки):  NAVAL_MOBILE=1 python main.py
"""
import json
import os
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame  # noqa: E402

import platform_info as plat  # noqa: E402
from ui.i18n import LANG  # noqa: E402

SETTINGS = plat.settings_path()

MOUSE_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION)


class App:
    def __init__(self, size=(1280, 800)):
        try:
            pygame.mixer.pre_init(22050, -16, 1, 512)
        except Exception:
            pass
        pygame.init()
        pygame.key.set_repeat(350, 35)
        pygame.display.set_caption("Морская баталия · Naval Battle")
        self.mobile = plat.MOBILE
        self.scale = (1.0, 1.0)
        if plat.IS_ANDROID:
            info = pygame.display.Info()
            phys = (info.current_w, info.current_h)
            self.display = pygame.display.set_mode(phys, pygame.FULLSCREEN)
            phys = self.display.get_size()
            if phys[1] > phys[0]:           # на всякий случай — альбомная ориентация
                phys = (phys[1], phys[0])
            aspect = phys[0] / phys[1]
            lh = plat.MOBILE_LOGICAL_H
            lw = max(960, int(lh * aspect))
            lh = int(lw / aspect)            # планшеты 4:3 — выше, а не растянуто
            self.screen = pygame.Surface((lw, lh))
            self.scale = (phys[0] / lw, phys[1] / lh)
            self._install_mouse_mapping()
        elif self.mobile:
            # эмуляция телефона на ПК: экран 20:9 в логическом размере
            lh = plat.MOBILE_LOGICAL_H
            size = (int(lh * 20 / 9), lh)
            self.display = self.screen = pygame.display.set_mode(size)
        else:
            self.display = self.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        from ui import board
        board.LOGICAL[:] = self.screen.get_size()
        if plat.IS_ANDROID:
            board.C = 24                    # меньше памяти и быстрее отрисовка карты на телефоне
        try:
            from ui import art
            pygame.display.set_icon(art.ship_sprite("frigate", 0, 64))
        except Exception:
            pass
        self.clock = pygame.time.Clock()
        self.settings = self.load_settings()
        LANG[0] = self.settings.get("lang", "ru")
        from ui import sound
        sound.bank().bind(self.settings)
        self.stack = []
        self.suspended = None      # партия, из которой вышли в меню (к ней можно вернуться)
        self.running = True
        from ui.scenes import MenuScene
        self.stack.append(MenuScene(self))

    def _install_mouse_mapping(self):
        """На телефоне интерфейс рисуется в логическом размере — переводим координаты мыши."""
        sx, sy = self.scale
        orig = pygame.mouse.get_pos
        pygame.mouse.get_pos = lambda: (int(orig()[0] / sx), int(orig()[1] / sy))

    def _map_event(self, e):
        if self.scale == (1.0, 1.0) or e.type not in MOUSE_EVENTS:
            return e
        sx, sy = self.scale
        d = dict(e.dict)
        d["pos"] = (int(e.pos[0] / sx), int(e.pos[1] / sy))
        if "rel" in d:
            d["rel"] = (int(e.rel[0] / sx), int(e.rel[1] / sy))
        return pygame.event.Event(e.type, d)

    # ---------------------------------------------------------------- настройки
    def load_settings(self):
        try:
            with open(SETTINGS, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def save_settings(self):
        try:
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=1)
        except OSError:
            pass

    # ---------------------------------------------------------------- сцены
    @property
    def scene(self):
        return self.stack[-1]

    def push(self, s):
        self.stack.append(s)

    def pop(self):
        if len(self.stack) > 1:
            self.stack.pop()
            sc = self.stack[-1]
            if hasattr(sc, "on_resize"):
                sc.on_resize(self.screen.get_size())

    def replace_all(self, s):
        from ui.scenes import MenuScene
        if self.suspended is not None and self.suspended is not s:
            self.abandon_suspended()        # начата новая партия — прежняя (отложенная) завершается
        self.stack = [MenuScene(self), s]

    # ---------------------------------------------------------------- отложенная партия
    def pause_to_menu(self, game_scene):
        """Выйти в меню, не прерывая партию: к ней можно вернуться пунктом «Вернуться в игру»."""
        from ui import sound
        if self.suspended is not None and self.suspended is not game_scene:
            self.abandon_suspended()
        self.suspended = game_scene
        sound.bank().stop()
        self.go_menu()

    def resume(self):
        from ui.scenes import MenuScene
        gs, self.suspended = self.suspended, None
        if gs is None:
            return
        self.stack = [MenuScene(self), gs]
        gs.on_resize(self.screen.get_size())
        gs.board._cache_key = None

    def abandon_suspended(self):
        """Завершить отложенную партию: с компьютером — автосохранение, по сети — выход (= поражение)."""
        gs, self.suspended = self.suspended, None
        if gs is not None:
            gs.autosave()
            try:
                gs.session.close()
            except Exception:
                pass

    def go_menu(self):
        from ui.scenes import MenuScene
        self.stack = [MenuScene(self)]

    def open_editor(self):
        from ui.editor import EditorScene
        self.push(EditorScene(self))

    def quit(self):
        self.running = False

    def back(self):
        """Системная кнопка «Назад» на Android."""
        from ui.scenes import MenuScene
        from ui.game_scene import GameScene
        sc = self.scene
        if isinstance(sc, GameScene):
            if sc.status_open:
                sc.close_status()
                return
            if not (sc.selected or sc.pending_fire or sc.chat):
                sc._menu()           # «Назад» в бою — в меню, партия продолжится по «Вернуться в игру»
                return
            if sc.selected or sc.pending_fire or sc.chat:
                sc.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0))
            return
        if isinstance(sc, MenuScene):
            self.running = False
        elif len(self.stack) > 1:
            if hasattr(sc, "_back"):
                sc._back()
            else:
                self.pop()

    # ---------------------------------------------------------------- цикл
    def run(self):
        while self.running:
            dt = min(0.05, self.clock.tick(60) / 1000)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                elif e.type == pygame.KEYDOWN and e.key == getattr(pygame, "K_AC_BACK", -1):
                    self.back()
                elif e.type == pygame.VIDEORESIZE and not self.mobile:
                    w, h = max(1100, e.w), max(720, e.h)
                    if (w, h) != (e.w, e.h):
                        self.display = self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
                    from ui import board
                    board.LOGICAL[:] = self.screen.get_size()
                    for s in self.stack:
                        if hasattr(s, "on_resize"):
                            s.on_resize(self.screen.get_size())
                elif e.type in (getattr(pygame, "APP_WILLENTERBACKGROUND", -1),):
                    self.save_settings()
                    for sc in self.stack + ([self.suspended] if self.suspended else []):
                        if hasattr(sc, "autosave"):      # телефон может закрыть свёрнутую игру
                            sc.autosave()
                else:
                    self.scene.event(self._map_event(e))
            self.scene.update(dt)
            self.scene.draw(self.screen)
            if self.screen is not self.display:
                pygame.transform.scale(self.screen, self.display.get_size(), self.display)
            pygame.display.flip()
        for sc in self.stack + ([self.suspended] if self.suspended else []):
            if hasattr(sc, "autosave"):   # партия с компьютером сохраняется при закрытии окна
                sc.autosave()
            if hasattr(sc, "session"):
                try:
                    sc.session.close()
                except Exception:
                    pass
        pygame.quit()


def main():
    try:
        App().run()
    except Exception:
        # при запуске без консоли (Windows, Android) ошибку иначе не увидеть
        import traceback
        log = os.path.join(plat.data_dir(), "naval_battle_error.log")
        try:
            with open(log, "w", encoding="utf-8") as f:
                traceback.print_exc(file=f)
        except OSError:
            pass
        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(None, f"Ошибка запуска игры.\nПодробности: {log}",
                                                 "Морская баталия", 0x10)
            except Exception:
                pass
        raise


if __name__ == "__main__":
    main()
