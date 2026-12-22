"""Морская баталия — игра в кораблики по книге О. Орлова «Кораблики и солдатики» (1989).

Запуск:  python main.py
Сервер:  python -m net.server --port 5577
Телефонный интерфейс на ПК (для проверки):  NAVAL_MOBILE=1 python main.py
"""
import json
import os
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
if hasattr(sys, "getandroidapilevel") or "ANDROID_ARGUMENT" in os.environ:
    # касания переводим в события мыши сами (см. App._translate)
    os.environ["SDL_TOUCH_MOUSE_EVENTS"] = "0"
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
        self.stack = []
        if plat.IS_ANDROID:
            info = pygame.display.Info()
            self.display = pygame.display.set_mode((info.current_w, info.current_h), pygame.FULLSCREEN)
            self.win = None                  # размер окна, под который сделана раскладка
            self.finger = None               # палец, который работает как мышь
            self.pointer = (0, 0)            # последнее касание в логических координатах
            self._fit_window()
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
        self.suspended = None      # партия, из которой вышли в меню (к ней можно вернуться)
        self.running = True
        from ui.scenes import MenuScene
        self.stack.append(MenuScene(self))

    # ---------------------------------------------------------------- экран телефона
    def _fit_window(self):
        """Подогнать логический экран под окно. Android меняет размер окна уже после запуска
        (прячет системные панели, поворачивает экран), поэтому проверяем каждый кадр."""
        win = pygame.display.get_window_size()
        if win == self.win or min(win) < 1:
            return
        self.win = win
        aspect = max(win) / min(win)
        if self.stack and not 1.2 <= aspect <= 2.7:
            return                           # окно временно сжато (экранная клавиатура)
        lh = plat.MOBILE_LOGICAL_H
        lw = max(960, int(lh * aspect))
        lh = int(lw / aspect)                # планшеты 4:3 — выше, а не растянуто
        if self.stack and self.screen.get_size() == (lw, lh):
            return
        self.screen = pygame.Surface((lw, lh))
        from ui import board
        board.LOGICAL[:] = (lw, lh)
        for s in self.stack:
            if hasattr(s, "on_resize"):
                s.on_resize((lw, lh))

    def _to_logical(self, fx, fy):
        """Доли экрана (0..1) → координаты интерфейса. Картинка всегда растянута на всё окно,
        поэтому пересчёт верен при любом его размере."""
        w, h = self.screen.get_size()
        return (min(w - 1, max(0, int(fx * w))), min(h - 1, max(0, int(fy * h))))

    def _install_mouse_mapping(self):
        pygame.mouse.get_pos = lambda: self.pointer
        orig = pygame.key.set_text_input_rect

        def text_rect(r):
            kx = self.win[0] / self.screen.get_width()
            ky = self.win[1] / self.screen.get_height()
            orig(pygame.Rect(int(r.x * kx), int(r.y * ky), int(r.w * kx), int(r.h * ky)))
        pygame.key.set_text_input_rect = text_rect

    def _translate(self, e):
        """Телефон: касание первым пальцем → события мыши в координатах интерфейса."""
        t = e.type
        if t in MOUSE_EVENTS:
            if getattr(e, "touch", False):
                return []                    # дубль касания от SDL — координаты могут быть неверными
            w, h = pygame.display.get_window_size()      # настоящая мышь, подключённая к телефону
            pos = self._to_logical(e.pos[0] / w, e.pos[1] / h)
            d = dict(e.dict, pos=pos)
            if "rel" in d:
                d["rel"] = (pos[0] - self.pointer[0], pos[1] - self.pointer[1])
            self.pointer = pos
            return [pygame.event.Event(t, d)]
        if t not in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            return [e]
        out = []
        if t == pygame.FINGERDOWN and self.finger is None:
            self.finger = e.finger_id
        if e.finger_id == self.finger:
            pos = self._to_logical(e.x, e.y)
            if t != pygame.FINGERUP:
                rel = (pos[0] - self.pointer[0], pos[1] - self.pointer[1])
                out.append(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=rel, touch=True,
                                              buttons=(int(t == pygame.FINGERMOTION), 0, 0)))
            self.pointer = pos
            if t == pygame.FINGERDOWN:
                out.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, touch=True))
            elif t == pygame.FINGERUP:
                self.finger = None
                out.append(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1, touch=True))
        out.append(e)
        return out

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
            if plat.IS_ANDROID:
                self._fit_window()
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
                    for ev in (self._translate(e) if plat.IS_ANDROID else (e,)):
                        self.scene.event(ev)
            self.scene.update(dt)
            self.scene.draw(self.screen)
            if plat.IS_ANDROID:
                self.display = pygame.display.get_surface()
                try:
                    pygame.transform.scale(self.screen, self.display.get_size(), self.display)
                except (ValueError, pygame.error):
                    continue                 # окно меняет размер прямо сейчас — пропустить кадр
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
