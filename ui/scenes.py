"""Меню, настройка партии, сетевые лобби, правила, выбор файла карты."""
import glob
import os
import random

import pygame

from game.gamemap import GameMap
from game.mapgen import generate
from net.client import NetClient, LanScanner, parse_address
from net.server import EmbeddedServer, DEFAULT_PORT, local_ip, fetch_public_ip_async
from session import LocalSession, NetSession
from . import art
from .game_scene import GameScene
from .i18n import tr, RULES_TEXT, lang, LANG, side_name
from .widgets import Button, TextInput, Slider, ListBox, Toast, text, wrap, font, INK

import platform_info as plat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAPS_DIR = plat.maps_dir()


class Scene:
    def __init__(self, app):
        self.app = app
        self.widgets = []
        self.toast = Toast()
        self.paper = None

    def on_resize(self, size):
        self.paper = None
        self.layout(size)

    @property
    def f(self):
        """Коэффициент сжатия вертикальной раскладки для низких экранов (телефон)."""
        return min(1.0, self.app.screen.get_height() / 800)

    def Y(self, v):
        return int(v * self.f)

    def title_size(self):
        return max(38, int(52 * self.f))

    def layout(self, size):
        pass

    def event(self, e):
        for w in self.widgets:
            if w.event(e):
                return True
        return False

    def update(self, dt):
        self.toast.update(dt)

    def draw_bg(self, surf):
        if self.paper is None or self.paper.get_size() != surf.get_size():
            self.paper = art.paper_surface(*surf.get_size(), seed=21)
        surf.blit(self.paper, (0, 0))

    def draw(self, surf):
        self.draw_bg(surf)
        for w in self.widgets:
            w.draw(surf)
        self.toast.draw(surf, surf.get_width() // 2, 20)


# ====================================================================== меню
DEDICATION = "Андрею на память от брата в день рождения 21.12.2026!"
_ribbon_cache = {}


def draw_dedication(surf, cx, cy, k=1.0, t=0.0):
    """Памятная надпись на алой ленте с золотыми буквами."""
    size = max(22, int(36 * max(k, 0.7)))
    key = (size,)
    if key not in _ribbon_cache:
        f = font(size, "hand", True)
        txt = f.render(DEDICATION, True, (255, 226, 130))
        shadow = f.render(DEDICATION, True, (90, 20, 16))
        tw, th = txt.get_size()
        w, h = tw + 70, th + 16
        tail = int(h * 0.9)
        S = pygame.Surface((w + 2 * tail, h + 16), pygame.SRCALPHA)
        red, dark, darker = (182, 46, 40), (130, 28, 24), (96, 20, 18)
        y0 = 8
        # «хвосты» ленты с вырезом
        for side in (-1, 1):
            x_in = tail + (0 if side < 0 else w)
            x_out = 0 if side < 0 else w + 2 * tail
            notch = x_out + side * -tail * 0.45
            pts = [(x_in, y0 + 10), (x_out, y0 + 10), (notch, y0 + 10 + h / 2), (x_out, y0 + h + 10), (x_in, y0 + h + 10)]
            pygame.draw.polygon(S, dark, pts)
            pygame.draw.polygon(S, (60, 14, 12), pts, 2)
            # складка
            fold = [(x_in, y0 + h), (x_in, y0 + h + 10), (x_in - side * tail * 0.35, y0 + h)]
            pygame.draw.polygon(S, darker, fold)
        # основная лента
        body = pygame.Rect(tail, y0, w, h)
        pygame.draw.rect(S, red, body)
        pygame.draw.line(S, (220, 90, 70), (body.left, body.top + 3), (body.right, body.top + 3), 2)
        pygame.draw.line(S, (230, 190, 90), (body.left, body.top + 6), (body.right, body.top + 6), 1)
        pygame.draw.line(S, (230, 190, 90), (body.left, body.bottom - 7), (body.right, body.bottom - 7), 1)
        pygame.draw.rect(S, (60, 14, 12), body, 2)
        S.blit(shadow, shadow.get_rect(center=(body.centerx + 2, body.centery + 2)))
        S.blit(txt, txt.get_rect(center=body.center))
        # звёздочки по краям
        for sx in (body.left + 18, body.right - 18):
            _star(S, sx, body.centery, h * 0.22, (255, 214, 90))
        _ribbon_cache[key] = S
    S = _ribbon_cache[key]
    if S.get_width() > surf.get_width() - 20:
        sc = (surf.get_width() - 20) / S.get_width()
        S = pygame.transform.smoothscale(S, (int(S.get_width() * sc), int(S.get_height() * sc)))
    import math
    r = S.get_rect(center=(cx, cy + math.sin(t * 1.6) * 2))
    surf.blit(S, r)


def _star(S, x, y, r, col):
    import math
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    pygame.draw.polygon(S, col, pts)
    pygame.draw.polygon(S, (120, 60, 20), pts, 1)


def reset_side_style():
    from .i18n import set_side_names
    art.default_side_colors()
    set_side_names("side0", "side1")


class MenuScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.t = 0
        self.confirm = None        # (текст, действие) — подтверждение прерывания отложенной партии
        self.items = []
        if app.suspended is not None:
            self.items.append(("resume_game", app.resume))
        self.items += [
            ("play_ai", lambda: self._guard(lambda: app.push(SetupScene(app, "ai")))),
            ("play_net", lambda: self._guard(lambda: app.push(NetPlayScene(app)))),
            ("load_game", lambda: self._guard(lambda: app.push(LoadScene(app)))),
            ("editor", lambda: app.open_editor()),
            ("rules", lambda: app.push(RulesScene(app))),
            ("sounds", lambda: app.push(SoundScene(app))),
            ("language", self._lang),
            ("quit", app.quit),
        ]
        self.btns = [Button((0, 0, 340, 46), (lambda k=k: self._label(k)), cb, size=21) for k, cb in self.items]
        if app.suspended is not None:
            self.btns[0].on = True            # «Вернуться в игру» выделена
        self.widgets = self.btns
        self.deco = None
        self.b_yes = Button((0, 0, 200, 42), lambda: tr("yes_continue"), self._confirm_yes, size=17)
        self.b_no = Button((0, 0, 200, 42), lambda: tr("cancel"), self._confirm_no, size=17)
        self.layout(app.screen.get_size())

    def _label(self, k):
        gs = self.app.suspended
        if k == "resume_game" and gs is not None and gs.view is not None:
            return tr("resume_game_n", n=gs.view.turn_no)
        return tr(k)

    def _guard(self, action):
        """Перед новой партией — спросить, если есть отложенная."""
        gs = self.app.suspended
        if gs is None:
            action()
            return
        key = "abandon_net_q" if gs.session.net else "abandon_ai_q"
        self.confirm = (tr(key), action)

    def _confirm_yes(self):
        _, action = self.confirm
        self.confirm = None
        self.app.abandon_suspended()
        action()

    def _confirm_no(self):
        self.confirm = None

    def event(self, e):
        if self.confirm:
            for b in (self.b_yes, self.b_no):
                if b.event(e):
                    return True
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.confirm = None
            return True
        return super().event(e)

    def _lang(self):
        LANG[0] = "en" if LANG[0] == "ru" else "ru"
        self.app.settings["lang"] = LANG[0]
        self.app.save_settings()

    def layout(self, size):
        W, H = size
        y = max(290, H // 2 - 100) if H >= 760 else int(H * 0.40)
        step = min(54, (H - y - 12) // len(self.btns))
        for i, b in enumerate(self.btns):
            b.rect = pygame.Rect(W // 2 - 170, y + i * step, 340, step - 6)
        self.deco = None

    def update(self, dt):
        super().update(dt)
        reset_side_style()        # в меню — жёлтые и зелёные (цвета партии с компьютером не трогаем заранее)
        self.t += dt

    def draw(self, surf):
        self.draw_bg(surf)
        W, H = surf.get_size()
        # декоративные кораблики
        if self.deco is None:
            rng = random.Random(4)
            keys = ["line100", "frigate", "brig", "galleon", "steamer", "line60", "galley", "corvette"]
            self.deco = [(rng.choice(keys), rng.randint(0, 1), rng.uniform(0.05, 0.95), rng.uniform(0.15, 0.95), rng.uniform(40, 80)) for _ in range(9)]
        for k, side, fx, fy, sz in self.deco:
            x = fx * W
            if W // 2 - 240 < x < W // 2 + 240:
                x = x - 300 if x < W // 2 else x + 300
            y = fy * H + 4 * __import__("math").sin(self.t * 1.3 + fx * 10)
            band = (int(160 * min(1.0, H / 800)) + 30 + self.btns[0].rect.top) // 2
            if abs(y - band) < 60:          # не заслонять памятную ленту
                y = band + 90 if y >= band else band - 90
            spr = art.ship_sprite(k, side, sz)
            surf.blit(spr, spr.get_rect(center=(x, y)))
        k = min(1.0, H / 800)
        text(surf, tr("title"), (W // 2, int(90 * k)), int(84 * max(k, 0.75)), kind="hand", bold=True, center=True)
        text(surf, tr("subtitle"), (W // 2, int(160 * k) + 6), 22 if k > 0.8 else 18, (110, 90, 70), center=True)
        top = self.btns[0].rect.top
        draw_dedication(surf, W // 2, (int(160 * k) + 30 + top) // 2, k, self.t)
        for w in self.widgets:
            w.draw(surf)
        text(surf, "v1.0 · Python/Pygame", (W - 10, H - 24), 13, (140, 130, 110), right=True)
        if self.confirm:
            sh = pygame.Surface((W, H), pygame.SRCALPHA)
            sh.fill((40, 30, 20, 120))
            surf.blit(sh, (0, 0))
            box = pygame.Rect(0, 0, min(620, W - 40), 220)
            box.center = (W // 2, H // 2)
            pygame.draw.rect(surf, (250, 246, 234), box, border_radius=12)
            pygame.draw.rect(surf, INK, box, 2, border_radius=12)
            for i, line in enumerate(wrap(self.confirm[0], 18, box.w - 60)[:4]):
                text(surf, line, (box.x + 30, box.y + 28 + i * 26), 18)
            self.b_yes.rect.topleft = (box.centerx - 215, box.bottom - 62)
            self.b_no.rect.topleft = (box.centerx + 15, box.bottom - 62)
            self.b_yes.draw(surf)
            self.b_no.draw(surf)


# ====================================================================== настройка партии
class SetupScene(Scene):
    """mode: 'ai' — против компьютера; 'net' — создание комнаты на сервере; 'lan' — хост LAN."""

    def __init__(self, app, mode, on_ready=None):
        super().__init__(app)
        self.mode = mode
        self.on_ready = on_ready
        self.source = "random"
        self.file_map = None
        self.side = 0
        self.size = Slider((0, 0, 300, 20), 40, 80, app.settings.get("size", 50), 2)
        self.seed = TextInput((0, 0, 300, 34), "", 18, 12)
        self.room = TextInput((0, 0, 300, 34), app.settings.get("name", "Капитан") + ("" if mode == "ai" else ""), 18, 40)
        self.b_rand = Button((0, 0, 145, 36), lambda: tr("map_random"), lambda: self._src("random"), toggle=True, on=True)
        self.b_file = Button((0, 0, 145, 36), lambda: tr("map_file"), self._choose_file, toggle=True)
        k0, k1 = ("fleet_west", "fleet_east") if mode == "ai" else ("side0", "side1")
        self.b_s0 = Button((0, 0, 145, 36), lambda: tr(k0), lambda: self._side(0), toggle=True, on=True, size=16)
        self.b_s1 = Button((0, 0, 145, 36), lambda: tr(k1), lambda: self._side(1), toggle=True, size=16)
        self.b_start = Button((0, 0, 300, 46), lambda: tr("start"), self._start, size=22)
        self.b_back = Button((0, 0, 140, 40), lambda: tr("back"), app.pop)
        self.b_prev = Button((0, 0, 145, 36), lambda: tr("preview"), self._preview, size=15)
        self.widgets = [self.size, self.seed, self.b_rand, self.b_file, self.b_s0, self.b_s1, self.b_start, self.b_back, self.b_prev]
        if mode != "ai":
            self.widgets.append(self.room)
        self.preview = None
        self.preview_map = None
        self._last = None
        self.layout(app.screen.get_size())
        self._preview()

    def layout(self, size):
        W, H = size
        x = max(40, W // 2 - 420)
        self.x = x
        self.b_rand.rect.topleft = (x, self.Y(150))
        self.b_file.rect.topleft = (x + 155, self.Y(150))
        self.size.rect.topleft = (x, self.Y(240))
        self.seed.rect.topleft = (x, self.Y(300))
        self.b_prev.rect.topleft = (x + 310, self.Y(300))
        self.b_prev.rect.w = 90
        self.b_s0.rect.topleft = (x, self.Y(390))
        self.b_s1.rect.topleft = (x + 155, self.Y(390))
        self.room.rect.topleft = (x, self.Y(470))
        self.b_start.rect.topleft = (x, H - 130)
        self.b_back.rect.topleft = (20, H - 60)
        if H < 700:
            for b in (self.b_rand, self.b_file, self.b_s0, self.b_s1):
                b.rect.h = 30
            self.seed.rect.h = self.room.rect.h = 30
            self.b_prev.rect.h = 30
        self.prev_rect = pygame.Rect(x + 400, self.Y(120), min(460, W - x - 440), min(460, H - self.Y(200) - 60))

    def _src(self, s):
        self.source = s
        self.b_rand.on = s == "random"
        self.b_file.on = s == "file"
        self._preview()

    def _side(self, s):
        self.side = s
        self.b_s0.on, self.b_s1.on = s == 0, s == 1

    def _choose_file(self):
        self.b_file.on = self.source == "file"

        def picked(path):
            try:
                m = GameMap.load(path)
            except Exception as ex:
                self.toast.add(str(ex), 4)
                return
            errs = m.validate()
            if errs:
                k, p = errs[0]
                self.toast.add(self._err(k, p), 5, (160, 40, 30))
                return
            self.file_map = m
            self._src("file")
        self.app.push(FileDialog(self.app, picked))

    @staticmethod
    def _err(k, p):
        p = dict(p)
        if "side" in p:
            p["side"] = side_name(p["side"], True)
        if "fort" in p:
            p["fort"] = p["fort"] + 1
        return tr(k, **p)

    def _make_map(self):
        if self.source == "file" and self.file_map is not None:
            return self.file_map
        sd = self.seed.value.strip()
        seed = int(sd) if sd.isdigit() else None
        return generate(self.size.value, self.size.value, seed=seed)

    def _preview(self):
        try:
            m = self._make_map()
        except Exception as ex:
            self.toast.add(str(ex), 4)
            return
        self.preview_map = m
        if self.source == "random" and not self.seed.value.strip():
            self.seed.value = m.name.rsplit("-", 1)[-1]
        C = max(3, int(min(self.prev_rect.w / m.w, self.prev_rect.h / m.h)))
        s = art.render_map(m, C, fast=True)
        for f in m.forts:
            x, y = f["cell"]
            pygame.draw.rect(s, art.SIDE_COL[f["side"]], (x * C - 1, y * C - 1, C + 2, C + 2))
            pygame.draw.rect(s, INK, (x * C - 1, y * C - 1, C + 2, C + 2), 1)
        for side, r in m.royal.items():
            x, y = r["land"]
            pygame.draw.circle(s, art.SIDE_COL[side], (x * C + C // 2, y * C + C // 2), C)
            pygame.draw.circle(s, INK, (x * C + C // 2, y * C + C // 2), C, 1)
        self.preview = s
        self._last = (self.size.value, self.seed.value, self.source)

    def update(self, dt):
        super().update(dt)
        if self.source == "random" and not self.size.drag:
            key = (self.size.value, self.seed.value, self.source)
            if self._last and key[0] != self._last[0]:
                self.seed.value = ""
                self._preview()

    def _start(self):
        m = self.preview_map if self.preview_map is not None else self._make_map()
        self.app.settings["size"] = self.size.value
        self.app.save_settings()
        if self.mode == "ai":
            sess = LocalSession(m, human_side=self.side, names=["", ""])
            self.app.replace_all(GameScene(self.app, sess, m, self.side, sess.poll()[0]["state"], tr("play_ai")))
        else:
            self.on_ready(m, self.side, self.room.value.strip() or self.app.settings.get("name", "?"))

    def draw(self, surf):
        self.draw_bg(surf)
        x = self.x
        title = {"ai": "play_ai", "net": "create_room", "lan": "lan_host"}[self.mode]
        text(surf, tr(title), (x, self.Y(40) - 8), self.title_size(), kind="hand", bold=True)
        text(surf, tr("map"), (x, self.Y(122)), 18, bold=True)
        if self.source == "random":
            text(surf, f"{tr('size')}: {self.size.value} × {self.size.value}", (x, self.Y(205)), 18)
            text(surf, tr("seed"), (x, self.seed.rect.y - 18), 14)
        elif self.file_map:
            text(surf, self.file_map.name or "?", (x, self.Y(205)), 18)
        text(surf, tr("your_side"), (x, self.b_s0.rect.y - 23), 18, bold=True)
        if self.mode != "ai":
            text(surf, tr("room_name"), (x, self.room.rect.y - 23), 18, bold=True)
        if self.preview is not None:
            p = self.preview
            r = p.get_rect(center=self.prev_rect.center)
            surf.blit(p, r)
            pygame.draw.rect(surf, INK, r, 2)
        for w in self.widgets:
            if w is self.size and self.source != "random":
                continue
            if w is self.seed and self.source != "random":
                continue
            w.draw(surf)
        self.toast.draw(surf, surf.get_width() // 2, 20)

    def event(self, e):
        if self.source != "random" and (self.size.rect.collidepoint(getattr(e, "pos", (-1, -1)))):
            return False
        if e.type == pygame.KEYDOWN and e.key == pygame.K_RETURN and self.seed.focus:
            self._preview()
            return True
        return super().event(e)


# ====================================================================== звуки
class SoundScene(Scene):
    """Выбор вариантов звуков (по три на каждый вид), громкость, вкл/выкл."""

    def __init__(self, app):
        super().__init__(app)
        from . import sound
        self.snd = sound.bank()
        st = app.settings
        self.b_on = Button((0, 0, 240, 40), lambda: tr("sound_on") if st.get("sound_on", True) else tr("sound_off"),
                           self._toggle, size=17)
        self.vol = Slider((0, 0, 260, 20), 0, 100, st.get("volume", 80), 5)
        self.rows = []
        for kind in sound.KINDS:
            btns = []
            for v in sound.VARIANTS:
                btns.append(Button((0, 0, 170, 38), (lambda k=kind, v=v: tr(f"snd_{k}_{v}")),
                                   (lambda k=kind, v=v: self._pick(k, v)), toggle=True, size=15))
            listen = Button((0, 0, 130, 38), lambda: tr("listen"), (lambda k=kind: self.snd.play(k, force=True)), size=15)
            self.rows.append((kind, btns, listen))
        self.b_back = Button((20, 0, 140, 40), lambda: tr("back"), self._back)
        self.widgets = [self.b_on, self.vol, self.b_back] + [b for _, bs, l in self.rows for b in bs + [l]]
        self._sync()
        self.layout(app.screen.get_size())

    def _sync(self):
        for kind, btns, _ in self.rows:
            for i, b in enumerate(btns):
                b.on = (i + 1) == self.snd.variant(kind)

    def _pick(self, kind, v):
        self.app.settings.setdefault("sound_variant", {})[kind] = v
        self._sync()
        self.snd.play(kind, v, force=True)

    def _toggle(self):
        st = self.app.settings
        st["sound_on"] = not st.get("sound_on", True)
        if st["sound_on"]:
            self.snd.play("cannon")

    def _back(self):
        self.app.settings["volume"] = self.vol.value
        self.app.save_settings()
        self.snd.stop()
        self.app.pop()

    def layout(self, size):
        W, H = size
        c = H < 700
        self.c = c
        x = max(30, W // 2 - 460)
        self.x = x
        y = 92 if c else 130
        self.b_on.rect.topleft = (x, y)
        self.vol.rect = pygame.Rect(x + 470, y + 12, 260, 20)
        y += 62 if c else 84
        self.row_y = []
        step = 70 if c else 92
        bh = 34 if c else 38
        for kind, btns, listen in self.rows:
            self.row_y.append(y)
            for i, b in enumerate(btns):
                b.rect = pygame.Rect(x + i * 182, y + 24, 170, bh)
            listen.rect = pygame.Rect(x + 3 * 182 + 16, y + 24, 130, bh)
            y += step
        self.b_back.rect.topleft = (20, H - 56)

    def update(self, dt):
        super().update(dt)
        self.app.settings["volume"] = self.vol.value

    def draw(self, surf):
        self.draw_bg(surf)
        x = self.x
        text(surf, tr("sounds"), (x, 18 if self.c else 40), self.title_size(), kind="hand", bold=True)
        text(surf, f"{tr('volume')}: {self.vol.value}%", (x + 300, self.b_on.rect.y + 8), 17, bold=True)
        for (kind, btns, listen), y in zip(self.rows, self.row_y):
            text(surf, tr(f"snd_{kind}"), (x, y), 18, bold=True)
        for w in self.widgets:
            w.draw(surf)
        if not self.snd.ok:
            text(surf, tr("sound_unavailable"), (x, surf.get_height() - 100), 16, (170, 40, 30))
        else:
            text(surf, tr("sound_hint"), (x + 180, surf.get_height() - 46), 14, (110, 100, 90))
        self.toast.draw(surf, surf.get_width() // 2, 20)


# ====================================================================== загрузка сохранённой игры
class LoadScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.list = ListBox((0, 0, 700, 400), 16)
        self.list.on_double = self._load
        self.b_load = Button((0, 0, 200, 44), lambda: tr("load_btn"), self._load, size=19)
        self.b_del = Button((0, 0, 160, 44), lambda: tr("delete"), self._delete, size=16)
        self.b_back = Button((20, 0, 140, 40), lambda: tr("back"), app.pop)
        self.widgets = [self.list, self.b_load, self.b_del, self.b_back]
        self.del_armed = 0
        self._fill()
        self.layout(app.screen.get_size())

    def _fill(self):
        import time as _t
        import saves
        self.items = saves.list_saves()
        self.list.items = []
        for path, info in self.items:
            when = _t.strftime("%d.%m %H:%M", _t.localtime(info["saved_at"]))
            mode = tr("mode_ai") if info["mode"] == "ai" else tr("mode_net")
            name = tr("autosave") if info["auto"] else info["name"]
            a = info["alive"]
            me, them = a[info["my_side"]], a[1 - info["my_side"]]
            line = f"{name}  ·  {mode}  ·  {tr('turn_lc', n=info['turn'])}  ·  " \
                   f"{tr('save_fleets', me=me, them=them)}  ·  {info['w']}×{info['h']}  ·  {when}"
            self.list.items.append((line, path))
        if self.list.items and self.list.sel is None:
            self.list.sel = 0

    def layout(self, size):
        W, H = size
        w = min(980, W - 60)
        x = (W - w) // 2
        top = self.Y(120)
        self.list.rect = pygame.Rect(x, top, w, H - top - 150)
        self.b_load.rect.topleft = (x + w - 200, self.list.rect.bottom + 14)
        self.b_del.rect.topleft = (x + w - 380, self.list.rect.bottom + 14)
        self.hint_w = w - 400
        self.b_back.rect.topleft = (20, H - 56)
        self.x = x

    def _load(self):
        import saves
        path = self.list.value()
        if not path:
            return
        try:
            data = saves.load_game(path)
            gmap = GameMap.from_dict(data["map"])
        except (OSError, ValueError, KeyError):
            self.toast.add(tr("err_bad_save"), 4, (160, 40, 30))
            return
        side = data.get("my_side", 0)
        if data.get("mode") == "net":
            # сетевая партия: этот компьютер снова становится хозяином игры
            np_ = NetPlayScene(self.app)
            self.app.pop()
            self.app.push(np_)
            np_.start_host(gmap, side, data.get("name") or self.app.settings.get("name", "?"), data["state"])
            return
        sess = LocalSession(gmap, human_side=side, state=data["state"])
        sess.poll()
        self.app.replace_all(GameScene(self.app, sess, gmap, side, data["state"], data.get("title", ""),
                                       log=data.get("log")))

    def _delete(self):
        import saves
        path = self.list.value()
        if not path:
            return
        if self.del_armed <= 0:
            self.del_armed = 3.0
            self.toast.add(tr("delete_q"), 3)
            return
        saves.delete_save(path)
        self.del_armed = 0
        self.list.sel = None
        self._fill()

    def update(self, dt):
        super().update(dt)
        if self.del_armed > 0:
            self.del_armed -= dt

    def draw(self, surf):
        self.draw_bg(surf)
        text(surf, tr("load_game"), (self.x, self.Y(40) - 8), self.title_size(), kind="hand", bold=True)
        for w in self.widgets:
            w.draw(surf)
        if not self.list.items:
            text(surf, tr("no_saves"), (self.list.rect.x + 16, self.list.rect.y + 16), 17, (120, 110, 100))
        else:
            for i, line in enumerate(wrap(tr("load_hint"), 14, self.hint_w)[:3]):
                text(surf, line, (self.x, self.list.rect.bottom + 14 + i * 19), 14, (110, 100, 90))
        self.toast.draw(surf, surf.get_width() // 2, 20)


# ====================================================================== выбор файла
class FileDialog(Scene):
    def __init__(self, app, on_pick):
        super().__init__(app)
        self.on_pick = on_pick
        self.list = ListBox((0, 0, 500, 400))
        os.makedirs(MAPS_DIR, exist_ok=True)
        for p in sorted(glob.glob(os.path.join(MAPS_DIR, "*.json"))):
            self.list.items.append((os.path.basename(p), p))
        self.list.on_double = self._ok
        self.b_ok = Button((0, 0, 160, 40), "OK", self._ok)
        self.b_back = Button((0, 0, 160, 40), lambda: tr("back"), app.pop)
        self.widgets = [self.list, self.b_ok, self.b_back]
        self.layout(app.screen.get_size())

    def layout(self, size):
        W, H = size
        self.list.rect = pygame.Rect(W // 2 - 260, self.Y(120), 520, H - self.Y(120) - 120)
        self.b_ok.rect.topleft = (W // 2 + 100, H - 100)
        self.b_back.rect.topleft = (W // 2 - 260, H - 100)

    def _ok(self):
        v = self.list.value()
        if v:
            self.app.pop()
            self.on_pick(v)

    def draw(self, surf):
        self.draw_bg(surf)
        text(surf, tr("choose_file"), (surf.get_width() // 2, self.Y(60)), self.title_size() - 8, kind="hand", bold=True, center=True)
        if not self.list.items:
            text(surf, tr("no_files"), (surf.get_width() // 2, self.Y(200)), 20, center=True)
        for w in self.widgets:
            w.draw(surf)


# ====================================================================== правила
class RulesScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.scroll = 0
        self.b_back = Button((20, 20, 140, 40), lambda: tr("back"), app.pop)
        self.widgets = [self.b_back]

    def event(self, e):
        if super().event(e):
            return True
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self._drag = (e.pos[1], self.scroll)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self._drag = None
        elif e.type == pygame.MOUSEMOTION and getattr(self, "_drag", None):
            y0, s0 = self._drag
            self.scroll = max(0, s0 - (e.pos[1] - y0))
        if e.type == pygame.MOUSEWHEEL:
            self.scroll = max(0, self.scroll - e.y * 40)
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.pop()
        return False

    def draw(self, surf):
        self.draw_bg(surf)
        W, H = surf.get_size()
        wdt = min(900, W - 80)
        x = (W - wdt) // 2
        y = 80 - self.scroll
        lines = wrap(RULES_TEXT[lang()], 18, wdt)
        for i, line in enumerate(lines):
            if 60 < y < H:
                if i == 0:
                    text(surf, line, (x, y), 22, bold=True)
                else:
                    head, dot, rest = line.partition(". ")
                    if dot and head.isupper() and len(head) > 2:
                        r = text(surf, head + ".", (x, y), 18, bold=True)
                        text(surf, rest, (r.right + 6, y), 18)
                    else:
                        text(surf, line, (x, y), 18)
            y += 34 if i == 0 else 25
        self.scroll = min(self.scroll, max(0, y + self.scroll - H + 40))
        pygame.draw.rect(surf, art.PAPER, (0, 0, W, 70))
        for w in self.widgets:
            w.draw(surf)


# ====================================================================== общий код для сетевых экранов
class _NetBase(Scene):
    """Подключение в фоне, понятные ошибки, переход в партию после 'joined'."""

    def __init__(self, app):
        super().__init__(app)
        self.client = None
        self.server = None
        self.status = ""            # строка состояния под кнопками
        self.status_col = INK
        self.after_connect = None   # что сделать после успешного подключения
        self.connecting = None      # NetClient, который подключается

    def _set_status(self, msg, kind="info"):
        self.status = msg
        self.status_col = {"info": (90, 80, 70), "ok": (40, 110, 50), "err": (170, 40, 30)}[kind]

    def _connect(self, host, port, then):
        """Начать подключение в фоне; then() вызовется после приветствия сервера."""
        self._close()
        c = NetClient()
        c.connect_async(host, port, self.app.settings.get("name", "?"))
        self.connecting = c
        self.after_connect = then
        self._set_status(tr("connecting_to", addr=f"{host}:{port}"))

    def _close(self):
        if self.client:
            self.client.close()
            self.client = None
        self.connecting = None

    def _poll_connect(self):
        c = self.connecting
        if c is None or c.connect_result is None:
            return
        self.connecting = None
        if c.connect_result is True:
            self.client = c
            self._set_status(tr("connected_to", addr=f"{c.host}:{c.port}"), "ok")
        else:
            key, params = c.connect_result
            self._set_status(tr(key, **params), "err")
            self.after_connect = None

    def _messages(self):
        """Сообщения сервера; при 'joined' — переход в партию (остальные сообщения передаются ей)."""
        if not self.client:
            return []
        msgs = self.client.poll()
        out = []
        for i, m in enumerate(msgs):
            op = m.get("op")
            if op == "welcome":
                then, self.after_connect = self.after_connect, None
                if then:
                    then(m)
            elif op == "joined":
                gmap = GameMap.from_dict(m["map"])
                sess = NetSession(self.client, gmap, m["side"], server=self.server, room=m.get("room"),
                                  token=m.get("token"), room_name=m.get("room_name", ""))
                sess.pending = msgs[i + 1:]          # «start» часто приходит в той же пачке
                self.client = None
                self.server = None
                getattr(self, "on_leave", lambda: None)()
                self.app.replace_all(GameScene(self.app, sess, gmap, m["side"], None, m.get("room_name", "")))
                return []
            elif op == "error":
                k = m.get("key", "err_protocol")
                p = dict(m.get("params") or {})
                self._set_status(tr(k, **p), "err")
                if k == "err_version":
                    self._close()
            elif op == "disconnected":
                self._set_status(tr("disconnected"), "err")
                self.client = None
            else:
                out.append(m)
        return out

    def _save_name(self, inp):
        self.app.settings["name"] = inp.value.strip() or "?"
        self.app.save_settings()

    def draw_status(self, surf, x, y, w):
        for i, line in enumerate(wrap(self.status, 16, w)[:4]):
            text(surf, line, (x, y + i * 21), 16, self.status_col)

    def draw_steps(self, surf, x, y, w, lines, size=15):
        """Нумерованная подсказка «как подключиться»."""
        for i, line in enumerate(lines):
            parts = wrap(line, size, w - 26)
            pygame.draw.circle(surf, art.SIDE_COL[0], (x + 9, y + 10), 10)
            text(surf, str(i + 1), (x + 9, y + 10), 13, INK, bold=True, center=True)
            for j, p in enumerate(parts):
                text(surf, p, (x + 26, y + j * (size + 5)), size)
            y += len(parts) * (size + 5) + 8
        return y


# ====================================================================== игра по сети: создать или подключиться
class NetPlayScene(_NetBase):
    """Главный сетевой экран. Слева — «Создать игру» (игра на этом компьютере),
    справа — «Подключиться к игре» (найденные в сети игры или адрес хозяина)."""

    def __init__(self, app):
        super().__init__(app)
        s = app.settings
        plat.acquire_multicast_lock()
        self.scanner = LanScanner()
        fetch_public_ip_async()
        self.name = TextInput((0, 0, 260, 34), s.get("name", "Капитан"), 18, 24)
        self.b_host = Button((0, 0, 300, 50), lambda: tr("net_host_btn"), self._host, size=21)
        self.games = ListBox((0, 0, 400, 160))
        self.games.on_double = self._join_selected
        self.addr = TextInput((0, 0, 300, 34), s.get("join_addr", ""), 18, 80, tr("addr_placeholder"))
        self.addr.on_enter = self._join_addr
        self.b_join = Button((0, 0, 170, 40), lambda: tr("join"), self._join_any, size=18)
        self.b_rooms = Button((0, 0, 300, 36), lambda: tr("rooms_server_btn"), self._rooms, size=15)
        self.b_back = Button((20, 0, 140, 40), lambda: tr("back"), self._back)
        self.widgets = [self.name, self.b_host, self.games, self.addr, self.b_join, self.b_rooms, self.b_back]
        self.join_pending = False
        self.layout(app.screen.get_size())

    def layout(self, size):
        W, H = size
        c = H < 700
        self.c = c
        x = max(24, W // 2 - 600) if W > 1200 else 24
        colw = (W - 2 * x - 40) // 2
        self.x, self.colw = x, colw
        self.x2 = x + colw + 40
        y0 = 74 if c else 110
        self.name.rect = pygame.Rect(x + 140, y0 - 6, 240, 32)
        self.top = y0 + 44
        self.b_host.rect = pygame.Rect(x, self.top + (86 if c else 104), min(340, colw), 46 if c else 52)
        x2 = self.x2
        self.games.rect = pygame.Rect(x2, self.top + (64 if c else 80), colw, 96 if c else 160)
        ay = self.games.rect.bottom + (34 if c else 44)
        self.addr.rect = pygame.Rect(x2, ay, colw - 190, 34)
        self.b_join.rect = pygame.Rect(x2 + colw - 176, ay - 3, 176, 40)
        self.status_y = ay + 48
        self.b_rooms.rect = pygame.Rect(W - 24 - 320, H - 52, 320, 36)
        self.b_back.rect.topleft = (20, H - 56)

    # ---------- создать
    def _host(self):
        self._save_name(self.name)

        def ready(m, side, room_name):
            self.app.pop()
            self.start_host(m, side, room_name)
        self.app.push(SetupScene(self.app, "lan", ready))

    def start_host(self, m, side, room_name, state=None):
        """Запустить игру на этом компьютере (state — продолжение сохранённой партии)."""
        srv = EmbeddedServer(DEFAULT_PORT, room_name)
        try:
            srv.start()
        except OSError:
            self._set_status(tr("host_port_busy", port=DEFAULT_PORT), "err")
            return
        self.server = srv
        msg = {"op": "create", "map": m.to_dict(), "side": side, "room_name": room_name}
        if state is not None:
            msg["state"] = state
        self._connect("127.0.0.1", DEFAULT_PORT, lambda w: self.client.send(msg))

    # ---------- подключиться
    def _join_selected(self):
        g = self.games.value()
        if g:
            self._join(*g)

    def _join_addr(self):
        a = parse_address(self.addr.value, DEFAULT_PORT)
        if a is None:
            self._set_status(tr("addr_bad"), "err")
            return
        self.app.settings["join_addr"] = self.addr.value.strip()
        self._join(*a)

    def _join_any(self):
        if self.addr.value.strip():
            self._join_addr()
        elif self.games.value():
            self._join_selected()
        elif len(self.games.items) == 1:
            self._join(*self.games.items[0][1])
        else:
            self._set_status(tr("join_need_addr"), "err")

    def _join(self, host, port):
        self._save_name(self.name)

        def then(welcome):
            if not welcome.get("single_room"):
                # это сервер с комнатами — открыть список комнат с готовым подключением
                lob = NetLobbyScene(self.app, client=self.client)
                self.client = None
                self.app.push(lob)
                return
            free = [r for r in welcome.get("rooms", []) if r["free"] and not r["started"]]
            if free:
                self.client.send({"op": "join", "room": free[0]["id"]})
                self._set_status(tr("joining"), "ok")
            elif welcome.get("rooms"):
                self._set_status(tr("err_game_started"), "err")
            else:
                self._set_status(tr("err_no_game_yet"), "err")
        self._connect(host, port, then)

    def _rooms(self):
        self._save_name(self.name)
        self.app.push(NetLobbyScene(self.app))

    def on_leave(self):
        self.scanner.stop()

    def _back(self):
        self._close()
        if self.server:
            self.server.stop()
            self.server = None
        self.scanner.stop()
        self.app.pop()

    def update(self, dt):
        super().update(dt)
        self._poll_connect()
        self._messages()
        sel = self.games.value()
        self.games.items = [(f"{name or ip}   —   {ip}:{port}", (ip, port)) for ip, port, name in self.scanner.games()]
        self.games.sel = None
        for i, (_, v) in enumerate(self.games.items):
            if v == sel:
                self.games.sel = i

    def draw(self, surf):
        self.draw_bg(surf)
        W, H = surf.get_size()
        c = self.c
        x, x2, colw = self.x, self.x2, self.colw
        text(surf, tr("play_net"), (x, 8 if c else 24), 40 if c else 52, kind="hand", bold=True)
        text(surf, tr("your_name"), (x, self.name.rect.y + 5), 17, bold=True)
        # левая колонка
        top = self.top
        card1 = pygame.Rect(x - 12, top - 10, colw + 24, H - top - 70)
        card2 = pygame.Rect(x2 - 12, top - 10, colw + 24, H - top - 70)
        for cd in (card1, card2):
            pygame.draw.rect(surf, (250, 246, 234), cd, border_radius=10)
            pygame.draw.rect(surf, (180, 168, 146), cd, 1, border_radius=10)
        text(surf, tr("net_host_title"), (x, top), 26 if c else 30, kind="hand", bold=True)
        yy = top + (36 if c else 44)
        for line in wrap(tr("net_host_text"), 15, colw)[:5]:
            text(surf, line, (x, yy), 15)
            yy += 20
        yb = self.b_host.rect.bottom + (14 if c else 24)
        self.draw_steps(surf, x, yb, colw, [tr("net_host_step1"), tr("net_host_step2"), tr("net_host_step3")],
                        14 if c else 15)
        # правая колонка
        text(surf, tr("net_join_title"), (x2, top), 26 if c else 30, kind="hand", bold=True)
        text(surf, tr("lan_find"), (x2, self.games.rect.y - 20), 15, bold=True)
        text(surf, tr("join_addr_label"), (x2, self.addr.rect.y - 22), 15, bold=True)
        for w in self.widgets:
            w.draw(surf)
        if not self.games.items:
            for i, line in enumerate(wrap(tr("lan_searching"), 15, colw - 24)[:3]):
                text(surf, line, (self.games.rect.x + 12, self.games.rect.y + 10 + i * 20), 15, (120, 110, 100))
        if self.connecting is not None:
            dots = "." * (1 + int(pygame.time.get_ticks() / 400) % 3)
            text(surf, tr("connecting") + dots, (x2, self.status_y), 16, (90, 80, 70))
        else:
            self.draw_status(surf, x2, self.status_y, colw)
        hy = self.status_y + (52 if c else 70)
        if hy < card2.bottom - 40:
            for i, line in enumerate(wrap(tr("net_join_hint"), 14, colw)[:4]):
                text(surf, line, (x2, hy + i * 19), 14, (110, 100, 90))
        self.toast.draw(surf, surf.get_width() // 2, 20)


# ====================================================================== сервер с комнатами (для опытных)
class NetLobbyScene(_NetBase):
    def __init__(self, app, client=None):
        super().__init__(app)
        s = app.settings
        self.addr = TextInput((0, 0, 300, 34), s.get("server", ""), 18, 80, tr("addr_placeholder"))
        self.addr.on_enter = self._do_connect
        self.b_conn = Button((0, 0, 300, 40), lambda: tr("connect"), self._do_connect)
        self.rooms = ListBox((0, 0, 500, 300))
        self.rooms.on_double = self._join
        self.b_ref = Button((0, 0, 160, 40), lambda: tr("refresh"), self._refresh)
        self.b_create = Button((0, 0, 200, 40), lambda: tr("create_room"), self._create)
        self.b_join = Button((0, 0, 160, 40), lambda: tr("join"), self._join)
        self.b_back = Button((20, 0, 140, 40), lambda: tr("back"), self._back)
        self.widgets = [self.addr, self.b_conn, self.rooms, self.b_ref, self.b_create, self.b_join, self.b_back]
        self.timer = 0
        if client is not None:
            self.client = client
            self.addr.value = f"{client.host}:{client.port}"
            self._set_status(tr("connected_to", addr=self.addr.value), "ok")
            self._refresh()
        self.layout(app.screen.get_size())

    def layout(self, size):
        W, H = size
        x = max(30, W // 2 - 440)
        self.x = x
        y0 = self.Y(150)
        self.addr.rect = pygame.Rect(x, y0, 300, 34)
        self.b_conn.rect = pygame.Rect(x, y0 + 46, 300, 40)
        self.rooms.rect = pygame.Rect(x + 340, y0, min(540, W - x - 370), H - y0 - 130)
        self.b_ref.rect.topleft = (x + 340, H - 115)
        self.b_create.rect.topleft = (x + 510, H - 115)
        self.b_join.rect.topleft = (x + 720, H - 115)
        self.b_back.rect.topleft = (20, H - 56)

    def _do_connect(self):
        a = parse_address(self.addr.value, DEFAULT_PORT)
        if a is None:
            self._set_status(tr("addr_bad"), "err")
            return
        self.app.settings["server"] = self.addr.value.strip()
        self.app.save_settings()
        self._connect(*a, then=lambda w: self._refresh())

    def _refresh(self):
        if self.client:
            self.client.send({"op": "list"})

    def _create(self):
        if not self.client:
            self._set_status(tr("need_connect"), "err")
            return

        def ready(m, side, room_name):
            self.app.pop()
            if self.client:
                self.client.send({"op": "create", "map": m.to_dict(), "side": side, "room_name": room_name})
        self.app.push(SetupScene(self.app, "net", ready))

    def _join(self):
        rid = self.rooms.value()
        if not self.client:
            self._set_status(tr("need_connect"), "err")
        elif rid is None:
            self._set_status(tr("pick_room"), "err")
        else:
            self.client.send({"op": "join", "room": rid})

    def _back(self):
        self._close()
        self.app.pop()

    def update(self, dt):
        super().update(dt)
        self._poll_connect()
        for m in self._messages():
            if m.get("op") == "rooms":
                sel = self.rooms.value()
                self.rooms.items = []
                for r in m["rooms"]:
                    st = tr("started") if r["started"] else (tr("room_free") if r["free"] else tr("room_full"))
                    self.rooms.items.append((f"{r['name']}  —  {', '.join(r['players'])}  ({r['w']}×{r['h']}, {st})", r["id"]))
                self.rooms.sel = next((i for i, (_, v) in enumerate(self.rooms.items) if v == sel), None)
        if self.client:
            self.timer += dt
            if self.timer > 3:
                self.timer = 0
                self._refresh()

    def draw(self, surf):
        self.draw_bg(surf)
        x = self.x
        text(surf, tr("rooms_server_title"), (x, self.Y(40) - 8), self.title_size(), kind="hand", bold=True)
        text(surf, tr("server"), (x, self.addr.rect.y - 22), 16, bold=True)
        text(surf, tr("rooms"), (self.rooms.rect.x, self.rooms.rect.y - 22), 16, bold=True)
        for w in self.widgets:
            w.draw(surf)
        if self.client and not self.rooms.items:
            for i, line in enumerate(wrap(tr("no_rooms"), 16, self.rooms.rect.w - 24)):
                text(surf, line, (self.rooms.rect.x + 12, self.rooms.rect.y + 12 + i * 22), 16, (120, 110, 100))
        y = self.b_conn.rect.bottom + 14
        if self.connecting is not None:
            text(surf, tr("connecting"), (x, y), 16, (90, 80, 70))
        else:
            self.draw_status(surf, x, y, 300)
        y += 96
        for i, line in enumerate(wrap(tr("rooms_server_help"), 14, 300)):
            if y + i * 19 < surf.get_height() - 70:
                text(surf, line, (x, y + i * 19), 14, (110, 100, 90))
        self.toast.draw(surf, surf.get_width() // 2, 20)


# совместимость со старыми ссылками
LanScene = NetPlayScene
