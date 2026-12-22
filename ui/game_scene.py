"""Экран партии: поле, вертушка, панель с информацией, журнал, анимации событий."""
import math
import random

import pygame

from game.gamemap import GameMap
from game.rules import Game, Ship, Fort, unit_ref, RuleError
from game.data import FORT_REPAIR_CREW
from . import art
from .board import Board, C
from .spinner import Spinner
from .widgets import Button, TextInput, Toast, font, text, wrap, INK
from . import sound
from .i18n import tr, side_name, type_name, ship_name, dir_name, cell_label

PANEL_W = 340


# ====================================================================== анимации
class Anim:
    done = False

    def update(self, dt):
        pass

    def draw(self, scene, surf):
        pass


class Wait(Anim):
    def __init__(self, secs):
        self.t = secs

    def update(self, dt):
        self.t -= dt
        self.done = self.t <= 0


class SpinAnim(Anim):
    def __init__(self, scene, angle, dur, turns, after=0.35, on_end=None):
        self.scene = scene
        self.after = after
        self.on_end = on_end
        self.stopped = False
        scene.spinner.spin_to(angle, dur, self._stop, turns=turns)

    def _stop(self):
        self.stopped = True
        if self.on_end:
            self.on_end()

    def update(self, dt):
        if self.stopped:
            self.after -= dt
            self.done = self.after <= 0


class PathAnim(Anim):
    def __init__(self, scene, sid, cells, per_cell=0.13):
        self.scene = scene
        self.sid = sid
        self.pts = [((x + 0.5) * C, (y + 0.5) * C) for x, y in cells]
        self.T = max(0.25, per_cell * (len(cells) - 1))
        self.t = 0

    def update(self, dt):
        self.t += dt
        u = min(1, self.t / self.T)
        n = len(self.pts) - 1
        if n <= 0:
            pos = self.pts[0]
        else:
            k = u * n
            i = min(n - 1, int(k))
            f = k - i
            f = f * f * (3 - 2 * f) if n == 1 else f
            a, b = self.pts[i], self.pts[i + 1]
            pos = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        self.scene.overrides[self.sid] = (pos[0], pos[1], {})
        if u >= 1:
            self.scene.overrides.pop(self.sid, None)
            self.done = True


class SinkAnim(Anim):
    def __init__(self, scene, sid):
        self.scene = scene
        self.sid = sid
        s = scene.view.ships[sid]
        self.pos = ((s.x + 0.5) * C, (s.y + 0.5) * C)
        self.t = 0
        self.T = 0.9

    def update(self, dt):
        self.t += dt
        u = min(1, self.t / self.T)
        self.scene.overrides[self.sid] = (self.pos[0], self.pos[1] + u * C * 0.3,
                                          {"alpha": int(255 * (1 - u)), "tilt": -35 * u * (1 if self.sid % 2 else -1)})
        if u >= 1:
            self.scene.overrides.pop(self.sid, None)
            self.done = True


class Banner(Anim):
    def __init__(self, text_, color, secs=1.0):
        self.text = text_
        self.color = color
        self.t = 0
        self.T = secs

    def update(self, dt):
        self.t += dt
        self.done = self.t >= self.T

    def draw(self, scene, surf):
        u = self.t / self.T
        a = int(255 * min(1, 4 * min(u, 1 - u) + 0.2))
        r = scene.board.rect
        img = font(54, "hand", True).render(self.text, True, INK)
        bg = pygame.Surface((img.get_width() + 80, img.get_height() + 24), pygame.SRCALPHA)
        bg.fill((*self.color, int(a * 0.85)))
        img.set_alpha(a)
        rr = bg.get_rect(center=(r.centerx, r.top + 90))
        surf.blit(bg, rr)
        surf.blit(img, img.get_rect(center=rr.center))


class Effect:
    """Короткий визуальный эффект в мировых координатах: дым, всплеск, огонь, надпись."""

    def __init__(self, kind, wx, wy, secs=0.9, text_=None):
        self.kind, self.wx, self.wy, self.T, self.t, self.text = kind, wx, wy, secs, 0.0, text_
        self.seed = random.random()

    def draw(self, board, surf):
        u = self.t / self.T
        x, y = board.world_to_screen(self.wx, self.wy)
        z = board.zoom
        if self.kind == "smoke":
            rng = random.Random(self.seed)
            for i in range(5):
                r = (6 + 18 * u) * z * rng.uniform(0.6, 1.1)
                ox, oy = rng.uniform(-12, 12) * z, rng.uniform(-10, 4) * z - u * 14 * z
                s = pygame.Surface((int(r * 2) + 2, int(r * 2) + 2), pygame.SRCALPHA)
                pygame.draw.circle(s, (250, 250, 248, int(200 * (1 - u))), (r + 1, r + 1), r)
                surf.blit(s, (x + ox - r, y + oy - r))
        elif self.kind == "splash":
            for i in range(3):
                r = (4 + 22 * u + i * 6) * z
                pygame.draw.circle(surf, (90, 140, 200), (x, y), r, max(1, int(3 * (1 - u))))
        elif self.kind == "fire":
            rng = random.Random(self.seed)
            for i in range(7):
                r = (5 + 10 * (1 - u)) * z * rng.uniform(0.5, 1.2)
                ox, oy = rng.uniform(-10, 10) * z, rng.uniform(-10, 6) * z - u * 10 * z
                col = (250, int(140 + 80 * rng.random()), 40)
                pygame.draw.circle(surf, col, (x + ox, y + oy), r)
            pygame.draw.circle(surf, (60, 60, 60), (x, y - 14 * z * u), 8 * z * u)
        elif self.kind == "text":
            img = font(30, "hand", True).render(self.text, True, (180, 30, 20) if self.text == tr("hit") else (40, 80, 140))
            img.set_alpha(int(255 * min(1, 3 * (1 - u))))
            surf.blit(img, img.get_rect(center=(x, y - 30 - 25 * u)))
        elif self.kind == "ball":
            (x0, y0), (x1, y1) = board.world_to_screen(*self.text[0]), board.world_to_screen(*self.text[1])
            k = min(1, u * 1.6)
            px, py = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k - math.sin(k * math.pi) * 20 * z
            if k < 1:
                pygame.draw.circle(surf, (30, 30, 30), (px, py), max(2, 3 * z))


# ====================================================================== сцена
class GameScene:
    def __init__(self, app, session, gmap: GameMap, my_side, start_state=None, title="", log=None):
        self.session = session
        self.my_side = my_side
        self._apply_style()
        self.app = app
        self.session = session
        self.map = gmap
        self.my_side = my_side
        self.title = title
        self.view = None
        self.board = Board(gmap)
        self.board.pan_buttons = (2,)       # правая кнопка — ход корабля, карту двигает средняя или ЛКМ
        self.spinner = Spinner((0, 0), 110)
        self.toast = Toast()
        self.log = []
        self.queue = []            # [(events, state)]
        self.anims = []            # текущая очередь анимаций одного пакета
        self.pending_state = None
        self.pending_events = []
        self.effects = []
        self.overrides = {}
        self.trails = []
        self.selected = []         # refs своих юнитов
        self.focus_ref = None
        self.salvo = False
        self.pending_fire = None
        self.waiting = False
        self.surrender_armed = 0
        self.spin_text = ""
        self.ai_timer = 0.0
        self.t = 0.0
        self.chat = None
        self.disconnected = False
        self.reconnecting = False
        self._ov_btns = []
        self.opp_left = False
        self.hover = None
        self._fitted = False
        self._build_ui()
        if start_state is not None:
            self._start(start_state)
        if log:
            self.log = list(log) + self.log

    def _apply_style(self):
        """Цвета и названия сторон этой партии: с компьютером человек — красный, компьютер — синий."""
        from .i18n import set_side_names
        if not self.session.net:
            if self.my_side == 0:
                art.set_side_colors(art.RED, art.RED_D, art.BLUE, art.BLUE_D)
                set_side_names("red", "blue")
            else:
                art.set_side_colors(art.BLUE, art.BLUE_D, art.RED, art.RED_D)
                set_side_names("blue", "red")
        else:
            art.default_side_colors()
            set_side_names("side0", "side1")

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        self.btns = {
            "salvo": Button((0, 0, 100, 36), lambda: tr("salvo"), self._toggle_salvo, toggle=True),
            "fort": Button((0, 0, 100, 36), lambda: tr("repair_fort"), self._repair_fort),
            "end": Button((0, 0, 100, 36), lambda: tr("end_turn"), self._end_turn, size=19),
            "surr": Button((0, 0, 100, 36), lambda: tr("surrender"), self._surrender, size=16),
            "menu": Button((0, 0, 100, 36), lambda: tr("menu"), self._menu, size=16),
            "multi": Button((0, 0, 100, 36), lambda: tr("multi"), None, toggle=True, size=16),
            "status": Button((0, 0, 100, 36), lambda: tr("battle_status"), self._toggle_status, toggle=True, size=16),
            "save": Button((0, 0, 100, 36), lambda: tr("save_game"), self._save_dialog, size=16),
        }
        self.press = None
        self.status_open = False
        self.status_scroll = 0
        self.status_drag = None
        self.layout(self.app.screen.get_size())

    def layout(self, size):
        W, H = size
        self.compact = H < 700
        pw = PANEL_W if not self.compact else 300
        self.pw = pw
        bar = 26
        self.board.set_rect((0, 0, W - pw, H - bar))
        px = W - pw
        bw = (pw - 36) // 2
        if self.compact:
            # телефон: маленькая вертушка, короткая карточка, журнал — строкой под картой
            R = 66
            self.spinner.set_geometry((px + pw // 2, 50 + R + 2), R)
            self.card_top = 50 + 2 * R + 76
            self.card_h = 92
            self.btn_top = self.card_top + self.card_h + 6
            bh, step = 34, 38
            order = [("salvo", "multi"), ("fort", "status"), ("save", "menu"), ("surr", "end")]
        else:
            R = 112
            self.spinner.set_geometry((px + pw // 2, 70 + R + 6), R)
            self.card_top = 70 + 2 * R + 130
            self.card_h = 150
            self.btn_top = self.card_top + 170
            bh, step = 36, 42
            order = [("salvo", "multi"), ("fort", "status"), ("save", "menu"), ("surr", "end")]
        for i, (a, b) in enumerate(order):
            y = self.btn_top + i * step
            if b is None:
                self.btns[a].rect = pygame.Rect(px + 12, y, pw - 24, bh)
            else:
                self.btns[a].rect = pygame.Rect(px + 12, y, bw, bh)
                self.btns[b].rect = pygame.Rect(px + 24 + bw, y, bw, bh)
        self.log_top = self.btn_top + len(order) * step + 6
        self.panel = pygame.Rect(px, 0, pw, H)
        self.paper = art.paper_surface(pw, H, seed=11)
        if self._fitted:
            self.board._clamp()

    def on_resize(self, size):
        self.layout(size)

    # ------------------------------------------------------------ состояние
    def _start(self, state):
        self.view = Game.from_state(self.map, state)
        if not self._fitted:
            self.board.fit()
            # приблизить к своему флоту
            mine = [s for s in self.view.ships if s.side == self.my_side]
            if mine:
                cx = sum(s.x for s in mine) / len(mine)
                cy = sum(s.y for s in mine) / len(mine)
                self.board.focus((cx, cy), zoom=max(self.board.zoom, 0.8))
            self._fitted = True
        self._log(tr("ev_turn", n=self.view.turn_no, side=side_name(self.view.current, True)))
        self.anims.append(Banner(tr("your_turn") if self.view.current == self.my_side else tr("turn_of", side=side_name(self.view.current, True)),
                                 art.SIDE_COL[self.view.current], 1.2))

    def my_turn(self):
        v = self.view
        return v is not None and v.winner is None and v.current == self.my_side

    def idle(self):
        return not self.anims and not self.queue and self.pending_state is None and not self.spinner.busy

    def can_act(self):
        return self.my_turn() and self.idle() and not self.waiting

    # ------------------------------------------------------------ сообщения сессии
    def _poll(self):
        for m in self.session.poll():
            op = m.get("op")
            if op == "start":
                if self.view is None:
                    self._start(m["state"])
                else:
                    self.queue.append(([], m["state"]))
            elif op == "update":
                self.queue.append((m["events"], m["state"]))
                if m.get("by") == self.my_side:
                    self.waiting = False
            elif op == "error":
                self.waiting = False
                self.toast.add(tr(m.get("key", "err_bad_action"), **(m.get("params") or {})), 3, (160, 40, 30))
            elif op == "chat":
                self._log(f"{m.get('name', '?')}: {m.get('text', '')}")
                if m.get("side") != self.my_side:
                    self.toast.add(f"{m.get('name')}: {m.get('text')}", 5)
            elif op == "opponent_left":
                self.opp_left = True
                if self.view is None:
                    pass       # до начала партии — просто ждём другого соперника
                elif m.get("explicit"):
                    self.toast.add(tr("opponent_quit"), 6, (160, 40, 30))
                else:
                    self.toast.add(tr("opponent_left"), 6, (160, 40, 30))
            elif op == "opponent_back":
                self.opp_left = False
                self.toast.add(tr("opponent_back"), 4)
            elif op == "disconnected":
                self.disconnected = True

    def _next_batch(self):
        if self.anims or self.pending_state is not None or not self.queue:
            return
        events, state = self.queue.pop(0)
        self.pending_events = list(events)
        self.pending_state = state
        if self.view is None:
            self._start(state)

    def _step_events(self):
        """Запустить анимацию следующего события пакета или применить итоговое состояние."""
        while not self.anims and self.pending_state is not None:
            if not self.pending_events:
                self.view.load_state(self.pending_state)
                self.pending_state = None
                self._validate_selection()
                return
            ev = self.pending_events.pop(0)
            self._event(ev)

    def _event(self, ev):
        v = self.view
        e = ev["e"]
        if v.current != self.my_side:     # следим камерой за действиями соперника
            if e in ("move", "drift"):
                self.board.ensure_visible(tuple(ev["to"] if e == "move" else ev["path"][-1]))
            elif e == "shot":
                t = v.unit(ev["target"])
                self.board.ensure_visible((t.x, t.y))
        if e == "wind":
            def fin(ev=ev):
                v.wind = {"dir": ev["dir"], "strength": ev["strength"], "angle": ev["angle"]}
                self.spin_text = f"{tr(ev['strength'])} {tr('toward')} {dir_name(ev['dir'])}"
            self.anims.append(SpinAnim(self, ev["angle"], 1.7, 3, on_end=fin))
            self._log(tr("ev_wind", side=side_name(ev["side"]), strength=tr(ev["strength"]), dir=dir_name(ev["dir"])))
        elif e in ("move", "drift"):
            sid = ev["ship"]
            cells = ev["path"] if e == "drift" else self._line(ev["from"], ev["to"])
            s = v.ships[sid]
            a = PathAnim(self, sid, cells, 0.11 if e == "move" else 0.2)
            orig = a.update

            def upd(dt, a=a, orig=orig, s=s, cells=cells):
                orig(dt)
                if a.done:
                    s.x, s.y = cells[-1]
            a.update = upd
            self.anims.append(a)
            p0, p1 = cells[0], cells[-1]
            if p0 != p1:
                self.trails.append((((p0[0] + .5) * C, (p0[1] + .5) * C), ((p1[0] + .5) * C, (p1[1] + .5) * C)))
            if e == "move":
                self._log(tr("ev_move", ship=f"«{ship_name(s)}»" if self._ru() else ship_name(s), to=cell_label(*ev["to"])))
            else:
                n = len(ev["path"]) - 1
                key = {"reef": "ev_drift_reef", "shore": "ev_drift_shore", "edge": "ev_drift_edge"}.get(ev["result"], "ev_drift")
                self._log(tr(key, ship=ship_name(s), n=n))
        elif e == "shot":
            tgt = v.unit(ev["target"])
            shooters = [v.unit(r) for r in ev["shooters"]]
            tw = ((tgt.x + .5) * C, (tgt.y + .5) * C)
            sound.play("cannon")
            for u in shooters:
                sw = ((u.x + .5) * C, (u.y + .5) * C)
                self.effects.append(Effect("smoke", *sw, 1.2))
                self.effects.append(Effect("ball", 0, 0, 0.9, (sw, tw)))

            def fin(ev=ev, tgt=tgt, tw=tw):
                hit = ev["hit"]
                self.spin_text = tr("hit") if hit else tr("miss")
                self.effects.append(Effect("fire" if hit else "splash", *tw, 0.9))
                self.effects.append(Effect("text", *tw, 1.2, tr("hit") if hit else tr("miss")))
                if hit:
                    tgt.hits += ev["holes"]
                    sound.play("hit")
            self.anims.append(SpinAnim(self, ev["angle"], 1.0 if not ev["salvo"] else 1.4, 2, after=0.45, on_end=fin))
            res = (tr("hit") + (f" ×{ev['holes']}" if ev["holes"] > 1 else "")) if ev["hit"] else tr("miss")
            if ev["salvo"]:
                n = sum(u.t.shots for u in shooters)
                self._log(tr("ev_salvo", n=n, tgt=self._uname(tgt), res=res))
            else:
                self._log(tr("ev_shot", who=self._uname(shooters[0]), tgt=self._uname(tgt), res=res))
        elif e == "sunk":
            s = v.ships[ev["ship"]]
            sound.play("sink")
            a = SinkAnim(self, s.id)
            orig = a.update

            def upd(dt, a=a, orig=orig, s=s):
                orig(dt)
                if a.done:
                    s.sunk = True
            a.update = upd
            self.anims.append(a)
            self._log(tr("ev_sunk_fort" if ev["why"] == "fort" else "ev_sunk", ship=ship_name(s)))
        elif e == "fort_destroyed":
            f = v.forts[ev["fort"]]
            f.destroyed = True
            sound.play("fort")
            for i in range(3):
                self.effects.append(Effect("smoke", (f.x + .5) * C + (i - 1) * 8, (f.y + .3) * C, 1.6))
            self.anims.append(Wait(0.6))
            self._log(tr("ev_fort_destroyed", fort=self._uname(f)))
        elif e == "turn":
            v.current = ev["side"]
            v.turn_no = ev["turn"]
            v.wind = None
            self.trails = []
            self.spin_text = ""
            self.selected = []
            self.pending_fire = None
            self.salvo = False
            self.btns["salvo"].on = False
            self._log(tr("ev_turn", n=ev["turn"], side=side_name(ev["side"], True)))
            mine = ev["side"] == self.my_side
            self.anims.append(Banner(tr("your_turn") if mine else tr("turn_of", side=side_name(ev["side"], True)),
                                     art.SIDE_COL[ev["side"]], 1.0))
        elif e == "port_repair":
            self._log(tr("ev_port_repair", ship=ship_name(v.ships[ev["ship"]]), n=ev["left"]))
        elif e == "shore_hit":
            s = v.ships[ev["ship"]]
            sound.play("hit", volume=0.8)
            self.effects.append(Effect("fire", (s.x + .5) * C, (s.y + .5) * C, 0.8))
            self._log(tr("ev_shore_hit", ship=ship_name(s)))
        elif e == "dock":
            self._log(tr("ev_dock", ship=ship_name(v.ships[ev["ship"]]), n=ev["turns"]))
        elif e == "repaired":
            self._log(tr("ev_repaired", ship=ship_name(v.ships[ev["ship"]])))
        elif e == "fort_repair_start":
            self._log(tr("ev_fort_repair_start", fort=self._uname(v.forts[ev["fort"]])))
        elif e == "fort_repair_progress":
            self._log(tr("ev_fort_repair_progress", fort=self._uname(v.forts[ev["fort"]]), n=ev["left"]))
        elif e == "fort_repaired":
            k = "ev_fort_captured" if ev.get("captured") else "ev_fort_repaired"
            self._log(tr(k, fort=self._uname(v.forts[ev["fort"]]), side=side_name(ev["side"], True)))
        elif e == "fort_repair_cancel":
            self._log(tr("ev_fort_repair_cancel", fort=self._uname(v.forts[ev["fort"]])))
        elif e == "fort_repair_paused":
            self._log(tr("ev_fort_repair_paused"))
        elif e == "royal_hold":
            self._log(tr("ev_royal_hold", side=side_name(ev["side"]), n=ev["n"]))
            self.toast.add(tr("ev_royal_hold", side=side_name(ev["side"]), n=ev["n"]), 3, (160, 40, 30))
        elif e == "royal_saved":
            self._log(tr("ev_royal_saved", side=side_name(ev["side"], True)))
        elif e == "win":
            v.winner = ev["side"]
            v.win_reason = ev["reason"]
            self._log(tr("win_" + ev["reason"], side=side_name(ev["side"], True)))

    def _ru(self):
        from .i18n import lang
        return lang() == "ru"

    @staticmethod
    def _line(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = max(abs(dx), abs(dy))
        if n == 0:
            return [tuple(a)]
        sx, sy = dx // n if dx else 0, dy // n if dy else 0
        if abs(dx) not in (0, n) or abs(dy) not in (0, n):   # перестановка в порту — не по прямой
            return [tuple(a), tuple(b)]
        return [(a[0] + sx * i, a[1] + sy * i) for i in range(n + 1)]

    def _uname(self, u):
        if isinstance(u, Ship):
            return f"«{ship_name(u)}»" if self._ru() else ship_name(u)
        return tr("fort_name", n=u.id + 1)

    def _log(self, s):
        self.log.append(s)
        self.log = self.log[-300:]

    # ------------------------------------------------------------ действия
    def send(self, action):
        if not self.can_act():
            return
        self.waiting = True
        self.session.send(action)

    # ------------------------------------------------------------ «Ход сражения»
    def _toggle_status(self):
        self.status_open = self.btns["status"].on
        self.status_scroll = 0

    def close_status(self):
        self.status_open = self.btns["status"].on = False

    def _status_event(self, e):
        """События при открытом экране «Ход сражения». True — событие поглощено."""
        r = self.board.rect
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.close_status()
            return True
        if e.type == pygame.MOUSEWHEEL:
            self.status_scroll = max(0, self.status_scroll - e.y * 40)
            return True
        if e.type == pygame.MOUSEBUTTONDOWN and r.collidepoint(e.pos):
            if e.button == 1 and getattr(self, "_status_close", None) and self._status_close.collidepoint(e.pos):
                self.close_status()
            elif e.button == 1:
                self.status_drag = (e.pos[1], self.status_scroll)
            elif e.button in (4, 5):
                self.status_scroll = max(0, self.status_scroll + (40 if e.button == 5 else -40))
            return True
        if e.type == pygame.MOUSEMOTION and self.status_drag:
            y0, s0 = self.status_drag
            self.status_scroll = max(0, s0 - (e.pos[1] - y0))
            return True
        if e.type == pygame.MOUSEBUTTONUP and self.status_drag:
            self.status_drag = None
            return True
        if e.type in (pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION) and r.collidepoint(getattr(e, "pos", (-1, -1))):
            return True
        return False

    def _ship_status(self, s):
        v = self.view
        if s.sunk:
            return tr("st_sunk"), (150, 60, 40)
        if s.crew is not None:
            return tr("st_crew", n=s.crew + 1), (150, 110, 30)
        if v.on_enemy_royal(s):
            return tr("st_royal"), (180, 30, 20)
        fid = v.map.port_of(s.x, s.y)
        if fid is not None and v.forts[fid].owner == s.side and not v.forts[fid].destroyed:
            if v.repairing_in_port(s):
                return tr("st_repairing", n=fid + 1), (40, 110, 60)
            return tr("st_in_port", n=fid + 1), (60, 90, 130)
        if s.hits:
            return tr("st_damaged"), (170, 80, 40)
        return tr("st_at_sea"), (70, 60, 50)

    def _draw_status(self, surf):
        from game.data import SHIP_TYPES
        v = self.view
        r = self.board.rect
        compact = self.compact
        sh = pygame.Surface(r.size, pygame.SRCALPHA)
        sh.fill((60, 50, 40, 120))
        surf.blit(sh, r)
        box = r.inflate(-20 if compact else -40, -16 if compact else -30)
        pygame.draw.rect(surf, (248, 243, 228), box, border_radius=10)
        pygame.draw.rect(surf, INK, box, 2, border_radius=10)
        text(surf, tr("battle_status"), (box.x + 18, box.y + 2), 34 if not compact else 28, kind="hand", bold=True)
        text(surf, tr("turn_n", n=v.turn_no), (box.x + 20, box.y + (44 if not compact else 36)), 14, (110, 100, 90))
        self._status_close = pygame.Rect(box.right - 120, box.y + 10, 104, 32)
        Button(self._status_close, tr("close"), size=15).draw(surf)
        top = box.y + (68 if not compact else 56)
        col_w = (box.w - 48) // 2
        row_h = 26 if not compact else 23
        order = {t.key: i for i, t in enumerate(SHIP_TYPES)}
        cols = []
        for side in (0, 1):
            afloat = sorted([s for s in v.ships if s.side == side and not s.sunk], key=lambda s: (order[s.type], s.hits))
            sunk = [s for s in v.ships if s.side == side and s.sunk]
            cols.append((side, afloat, sunk))
        head_h = 52 if not compact else 46
        content_h = head_h + max(len(a) + len(sk) for _, a, sk in cols) * row_h + 40
        view_h = box.bottom - top - 10
        self.status_scroll = min(self.status_scroll, max(0, content_h - view_h))
        clip = surf.get_clip()
        surf.set_clip(pygame.Rect(box.x + 4, top, box.w - 8, view_h))
        for ci, (side, afloat, sunk) in enumerate(cols):
            x = box.x + 16 + ci * (col_w + 16)
            y = top - self.status_scroll
            # заголовок стороны
            pygame.draw.rect(surf, art.SIDE_COL[side], (x, y + 4, 22, 16))
            pygame.draw.rect(surf, INK, (x, y + 4, 22, 16), 1)
            who = tr("you") if side == self.my_side else (tr("computer") if not self.session.net else tr("opponent"))
            text(surf, f"{side_name(side)} — {who}", (x + 30, y), 20 if not compact else 17, bold=True)
            forts = [f for f in v.forts if f.owner == side and not f.destroyed]
            hold = v.royal_hold.get(1 - side, 0)
            stat = tr("st_summary", a=len(afloat), s=len(sunk), f=len(forts))
            if hold:
                stat += " · " + tr("st_royal_threat", n=hold)
            text(surf, stat, (x + 2, y + (26 if not compact else 22)), 14 if not compact else 13, (90, 80, 70))
            y += head_h
            for s in afloat + [None] + sunk:
                if s is None:
                    if sunk:
                        pygame.draw.line(surf, INK, (x, y + 10), (x + col_w, y + 10), 2)
                        img = font(13, bold=True).render(tr("st_sunk_header"), True, (150, 60, 40))
                        lr = img.get_rect(center=(x + col_w // 2, y + 10))
                        pygame.draw.rect(surf, (248, 243, 228), lr.inflate(14, 2))
                        surf.blit(img, lr)
                        y += 24
                    continue
                self._status_row(surf, s, x, y, col_w, row_h)
                y += row_h
        surf.set_clip(clip)
        if content_h > view_h:
            # полоса прокрутки
            frac = view_h / content_h
            bh = max(30, int(view_h * frac))
            by = top + int((view_h - bh) * self.status_scroll / max(1, content_h - view_h))
            pygame.draw.rect(surf, (180, 170, 150), (box.right - 10, by, 5, bh), border_radius=3)

    def _status_row(self, surf, s, x, y, w, h):
        sunk = s.sunk
        spr = art.ship_sprite(s.type, s.side, int(h * 0.95))
        if sunk:
            spr = spr.copy()
            spr.set_alpha(90)
        surf.blit(spr, (x, y + 1))
        nx = x + int(h * 1.35)
        name = f"«{ship_name(s)}»" if self._ru() else ship_name(s)
        col = (150, 140, 130) if sunk else INK
        fs = 15 if h >= 26 else 14
        r = text(surf, name, (nx, y + 3), fs, col, bold=not sunk)
        if sunk:
            pygame.draw.line(surf, (150, 60, 40), (r.left, r.centery + 1), (r.right, r.centery + 1), 1)
        st, scol = self._ship_status(s)
        rx = x + w
        if not sunk:
            # пробоины
            hp = s.t.hp
            pr = 4
            px0 = rx - hp * (2 * pr + 2)
            for i in range(hp):
                p = (px0 + i * (2 * pr + 2) + pr, y + h // 2)
                pygame.draw.circle(surf, (200, 50, 40) if i < s.hits else (250, 248, 240), p, pr)
                pygame.draw.circle(surf, INK, p, pr, 1)
            rx = px0 - 8
        sf = font(12 if h < 26 else 13)
        img = sf.render(st, True, scol)
        sr = img.get_rect(midright=(rx, y + h // 2))
        surf.blit(img, sr)
        # класс корабля — в оставшееся место, при нехватке сокращается
        tx = nx + max(r.w + 8, int(w * 0.36))
        avail = sr.left - 10 - tx
        tf = font(12 if h < 26 else 13)
        tn = type_name(s.type)
        if avail > 30:
            while tn and tf.size(tn)[0] > avail:
                base = tn.rstrip("…")
                tn = base[:-1] + "…" if len(base) > 1 else ""
            if tn:
                surf.blit(tf.render(tn, True, (130, 120, 110)), (tx, y + 5))

    def _toggle_salvo(self):
        self.salvo = self.btns["salvo"].on
        if self.salvo:
            self.toast.add(tr("salvo_on"), 2.5)
        self.pending_fire = None

    def _sel_units(self):
        return [self.view.unit(r) for r in self.selected]

    def _repair_fort(self):
        v = self.view
        forts = [u for u in self._sel_units() if isinstance(u, Fort)]
        if not forts and self.focus_ref and self.focus_ref.startswith("f:"):
            forts = [v.unit(self.focus_ref)]
        if not forts:
            return
        f = forts[0]
        if f.repair and f.repair["side"] == self.my_side:
            self.send({"t": "stop_fort_repair", "fort": f.id})
            return
        cells = {tuple(c) for c in self.map.forts[f.id]["port"]}
        cand = [s for s in v.ships if s.side == self.my_side and not s.sunk and not s.docked and s.crew is None and s.pos in cells]
        sel = {u.id for u in self._sel_units() if isinstance(u, Ship)}
        cand.sort(key=lambda s: (s.id not in sel, s.t.shots))
        if len(cand) < FORT_REPAIR_CREW:
            self.toast.add(tr("err_need_crew", n=FORT_REPAIR_CREW), 3, (160, 40, 30))
            return
        self.send({"t": "repair_fort", "fort": f.id, "ships": [s.id for s in cand[:FORT_REPAIR_CREW]]})

    def _end_turn(self):
        self.pending_fire = None
        self.send({"t": "end_turn"})

    def _surrender(self):
        if self.view is None or self.view.winner is not None:
            return
        if self.surrender_armed > 0:
            self.surrender_armed = 0
            self.waiting = False
            self.session.send({"t": "surrender"})
        else:
            self.surrender_armed = 3.0
            self.toast.add(tr("surrender_q"), 3)

    def _menu(self):
        """«В меню»: партия не прерывается — в меню появится «Вернуться в игру»."""
        v = self.view
        if v is not None and v.winner is not None or self.disconnected:
            self._leave_now()          # партия окончена или связь потеряна — просто выходим
            return
        self.close_status()
        self.chat = None
        self.autosave()
        self.app.pause_to_menu(self)

    def _leave_now(self):
        self.autosave()
        self.session.close()
        self.app.go_menu()

    # ------------------------------------------------------------ сохранение
    def save_data(self):
        """(mode, state) для сохранения или None, если сейчас сохранить нельзя."""
        v = self.view
        if v is None:
            return None
        if not self.session.net:
            return "ai", self.session.game.state_dict()
        if not self.idle():
            return None
        return "net", v.state_dict()

    def autosave(self):
        """Партия с компьютером сохраняется сама при выходе в меню или закрытии игры."""
        import saves
        if self.session.net or self.view is None or self.view.winner is not None:
            return
        try:
            saves.save_game(saves.AUTOSAVE, "ai", self.map, self.session.game.state_dict(), self.my_side,
                            self.title, self.log)
        except OSError:
            pass

    def _save_dialog(self):
        if self.view is None:
            return
        if self.view.winner is not None:
            self.toast.add(tr("save_over"), 3, (160, 40, 30))
            return
        if self.save_data() is None:
            self.toast.add(tr("save_wait"), 3, (160, 40, 30))
            return
        self.app.push(SaveDialog(self.app, self))

    def _spinner_click(self):
        if not self.can_act():
            return
        if self.pending_fire:
            a = self.pending_fire
            self.pending_fire = None
            self.send(a)
            return
        if self.view.wind is None:
            # ветер один на весь флот: после вертушки может ходить любой корабль
            self.send({"t": "spin_wind", "movers": None})

    def _no_move_reason(self):
        """Почему выбранный корабль не может сейчас пойти (подсказка игроку)."""
        v = self.view
        sel = [u for u in self._sel_units() if isinstance(u, Ship)]
        if len(sel) != 1 or v.wind is None:
            return ""
        s = sel[0]
        if v.move_options(s.id):
            return ""
        if s.moved:
            return tr("why_moved")
        if s.docked or s.crew is not None:
            return tr("why_busy")
        if v.wind["strength"] == "storm":
            return tr("why_storm")
        if v.wind["strength"] == "calm" and not s.t.calm:
            return tr("why_calm")
        if s.shot and self.map.port_of(s.x, s.y) is not None:
            return tr("why_shot_port")
        return tr("why_blocked")

    def _validate_selection(self):
        v = self.view
        keep = []
        for r in self.selected:
            u = v.unit(r)
            if isinstance(u, Ship) and (u.sunk or u.docked):
                continue
            if isinstance(u, Fort) and (u.destroyed or u.owner != self.my_side):
                continue
            keep.append(r)
        self.selected = keep

    def _move_to(self, pos):
        """ПКМ: ход выбранного корабля в клетку под курсором."""
        v = self.view
        cell = self.board.screen_to_cell(pos)
        if cell is None or not self.can_act():
            return
        sel = [u for u in self._sel_units() if isinstance(u, Ship)]
        if len(sel) != 1:
            self.toast.add(tr("move_pick_ship"), 2.5)
            return
        if v.wind is None:
            self.toast.add(tr("err_spin_first"), 2.5, (160, 40, 30))
            return
        opts = v.move_options(sel[0].id)
        if cell in opts:
            self.pending_fire = None
            self.send({"t": "move", "ship": sel[0].id, "to": list(cell)})
        else:
            self.toast.add(self._no_move_reason() or tr("err_cant_move_there"), 3, (160, 40, 30))

    def _click_board(self, pos, shift, touch=False):
        """ЛКМ: выбрать свой корабль или форт, выбрать вражескую цель.
        На сенсорном экране касание подсвеченной клетки — ход (правой кнопки там нет)."""
        v = self.view
        cell = self.board.screen_to_cell(pos)
        if cell is None:
            return
        ship = self.board.ship_at(v, pos)
        fort = next((f for f in v.forts if (f.x, f.y) == cell), None)
        unit = ship or fort
        sel = self._sel_units()
        if self.can_act() and v.wind is not None and len(sel) == 1 and isinstance(sel[0], Ship) and not self.salvo:
            opts = v.move_options(sel[0].id)
            if cell in opts and unit is None:
                if touch:
                    self.send({"t": "move", "ship": sel[0].id, "to": list(cell)})
                else:
                    self.toast.add(tr("move_rmb_hint"), 2.5)
                return
        if unit is None:
            if not shift:
                self.selected = []
                self.pending_fire = None
            return
        ref = unit_ref(unit)
        self.focus_ref = ref
        mine = v.unit_side(unit) == self.my_side
        if mine:
            self.pending_fire = None
            if shift or self.salvo:
                if ref in self.selected:
                    self.selected.remove(ref)
                else:
                    self.selected.append(ref)
            else:
                self.selected = [] if self.selected == [ref] else [ref]
            return
        # 2) выстрел по врагу
        if self.can_act() and sel:
            shooters = [u for u in sel if v.shooter_ok(u)]
            if not shooters:
                self.toast.add(tr("err_cant_shoot"), 2.5, (160, 40, 30))
                return
            if not v.target_ok(self.my_side, unit):
                self.toast.add(tr("err_bad_target"), 2.5, (160, 40, 30))
                return
            bad = [u for u in shooters if not v.in_range(u, unit)]
            if bad:
                self.toast.add(tr("err_out_of_range"), 2.5, (160, 40, 30))
                return
            salvo = self.salvo or len(shooters) > 1
            self.pending_fire = {"t": "fire", "shooters": [unit_ref(u) for u in shooters], "target": ref, "salvo": salvo}
            self.toast.add(tr("fire_hint"), 2.5)

    # ------------------------------------------------------------ цикл
    def event(self, e):
        if e.type == pygame.VIDEORESIZE:
            return
        if self.status_open and self._status_event(e):
            return
        if self.chat is not None:
            if self.chat.event(e):
                return
        for b in self.btns.values():
            if b.event(e):
                return
        if self.board.handle_pan(e):
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.session.net and self.chat is None and e.pos[1] > self.board.rect.bottom and e.pos[0] < self.board.rect.w:
                self._open_chat()            # на телефоне: касание строки внизу — сообщение сопернику
                return
            for rect, cb in getattr(self, "_ov_btns", []):
                if rect.collidepoint(e.pos):
                    cb()
                    return
            if self.spinner.hit(e.pos):
                self._spinner_click()
                return
            if self.board.rect.collidepoint(e.pos) and self.view:
                # щелчок засчитывается при отпускании, если палец/мышь не тащили карту
                if not self.board.multitouch:
                    self.board.gesture_used = False
                self.press = {"pos": e.pos, "cam": (self.board.cx, self.board.cy), "drag": False,
                              "touch": bool(getattr(e, "touch", False))}
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            if self.board.rect.collidepoint(e.pos) and self.view:
                self._move_to(e.pos)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.press:
            p = self.press
            self.press = None
            if not p["drag"] and not self.board.gesture_used and self.view:
                shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT) or self.btns["multi"].on
                self._click_board(p["pos"], shift, touch=p["touch"] or self.app.mobile)
        elif e.type == pygame.MOUSEMOTION:
            self.hover = self.board.screen_to_cell(e.pos)
            p = self.press
            if p and not self.board.multitouch and not self.board.gesture_used:
                dx, dy = e.pos[0] - p["pos"][0], e.pos[1] - p["pos"][1]
                if p["drag"] or dx * dx + dy * dy > 14 * 14:
                    p["drag"] = True
                    self.board.cx = p["cam"][0] - dx / self.board.zoom
                    self.board.cy = p["cam"][1] - dy / self.board.zoom
                    self.board._clamp()
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_SPACE:
                self._spinner_click()
            elif e.key == pygame.K_ESCAPE:
                if self.chat:
                    self.chat = None
                self.btns["multi"].on = False
                self.selected = []
                self.pending_fire = None
                self.salvo = self.btns["salvo"].on = False
            elif e.key == pygame.K_f:
                self.board.fit()
            elif e.key == pygame.K_m and self.chat is None:
                st = self.app.settings
                st["sound_on"] = not st.get("sound_on", True)
                self.app.save_settings()
                self.toast.add(tr("sound_on") if st["sound_on"] else tr("sound_off"), 2)
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.session.net:
                self._open_chat()

    def _open_chat(self):
        r = self.board.rect
        self.chat = TextInput((r.x + 40, r.bottom - 50, r.w - 80, 34), "", 18, 200, tr("chat_hint"))
        self.chat.focus = True

        def send():
            if self.chat.value.strip():
                self.session.chat(self.chat.value.strip())
            self.chat = None
        self.chat.on_enter = send

    def update(self, dt):
        self._apply_style()
        self.t += dt
        self._poll()
        self.spinner.update(dt)
        self.toast.update(dt)
        self.board.key_pan(dt) if self.chat is None else None
        if self.surrender_armed > 0:
            self.surrender_armed -= dt
        if getattr(self, "_menu_armed", 0) > 0:
            self._menu_armed -= dt
        for a in list(self.anims[:1]):
            a.update(dt)
            if a.done:
                self.anims.pop(0)
        for ef in self.effects:
            ef.t += dt
        self.effects = [ef for ef in self.effects if ef.t < ef.T]
        if not self.anims:
            self._next_batch()
            self._step_events()
        # ИИ
        if self.view and not self.session.net and self.idle() and self.view.winner is None and self.view.current != self.my_side:
            self.ai_timer += dt
            if self.ai_timer > 0.08:
                self.ai_timer = 0
                self.session.ai_step()
        # подсказка вертушки
        self.spinner.armed = bool(self.can_act() and (self.pending_fire or (self.view and self.view.wind is None)))
        self._update_buttons()

    def _update_buttons(self):
        v = self.view
        act = self.can_act()
        sel = self._sel_units() if v else []
        ships = [u for u in sel if isinstance(u, Ship)]
        self.btns["salvo"].enabled = act
        self.btns["end"].enabled = act
        self.btns["surr"].enabled = bool(v and v.winner is None)
        f = None
        if v:
            fs = [u for u in sel if isinstance(u, Fort)]
            if fs:
                f = fs[0]
            elif self.focus_ref and self.focus_ref.startswith("f:"):
                f = v.unit(self.focus_ref)
        if f is not None and f.repair and f.repair["side"] == self.my_side:
            self.btns["fort"].label = lambda: tr("stop_repair")
            self.btns["fort"].enabled = act
        else:
            self.btns["fort"].label = lambda: tr("repair_fort")
            self.btns["fort"].enabled = bool(act and f is not None and ((f.owner == self.my_side and f.hits > 0) or f.destroyed))

    # ------------------------------------------------------------ рисование
    def draw(self, surf):
        self._ov_btns = []
        surf.fill(art.PAPER)
        b = self.board
        b.draw_background(surf)
        v = self.view
        if v is None:
            self._draw_panel(surf)
            if self.session.net:
                self._draw_waiting(surf)
            if self.disconnected:
                self._overlay(surf, tr("disconnected"))
            return
        sel = self._sel_units()
        # подсказки на поле
        if self.can_act():
            if len(sel) == 1:
                u = sel[0]
                b.tint_cells(surf, b.fire_zone(v, u), (210, 60, 50), 45)
                if isinstance(u, Ship) and v.wind is not None:   # куда идти — только после вертушки
                    opts = v.move_options(u.id)
                    b.tint_cells(surf, [c for c, k in opts.items() if k == "wind"], (250, 250, 250), 150, border=(90, 140, 90))
                    b.tint_cells(surf, [c for c, k in opts.items() if k == "port"], (120, 170, 220), 120, border=(60, 110, 170))
            targets = set()
            shooters = [u for u in sel if v.shooter_ok(u)]
            for u in shooters:
                for t in v.targets_for(u):
                    targets.add((t.x, t.y))
            b.tint_cells(surf, targets, (230, 70, 50), 70, border=(190, 40, 30))
        for a_, b_ in self.trails:
            b.dashed(surf, b.world_to_screen(*a_), b.world_to_screen(*b_), (180, 40, 40), 2, 8)
        if self.pending_fire:
            tgt = v.unit(self.pending_fire["target"])
            for r in self.pending_fire["shooters"]:
                u = v.unit(r)
                b.dashed(surf, b.cell_center(u.x, u.y), b.cell_center(tgt.x, tgt.y), (200, 30, 20), 3, 10)
        sel_ids = {int(r[2:]) for r in self.selected if r.startswith("s:")}
        sel_forts = {int(r[2:]) for r in self.selected if r.startswith("f:")}
        dim = set()
        if self.my_turn() and v.wind is not None:
            dim = {s.id for s in v.ships if s.side == self.my_side and (s.moved and s.shot)}
        b.draw_units(surf, v, self.t, self.overrides, selected=sel_ids, dim=dim, sel_forts=sel_forts)
        # королевские порты: счётчик захвата
        for side, rr in self.map.royal.items():
            n = v.royal_hold.get(1 - side, 0)
            if n:
                r = b.cell_rect(*rr["cell"])
                text(surf, f"{n}/3", (r.centerx, r.top - 12), 24, (180, 30, 20), "hand", True, center=True)
        for ef in self.effects:
            ef.draw(b, surf)
        if self.hover and b.rect.collidepoint(pygame.mouse.get_pos()):
            r = b.cell_rect(*self.hover)
            pygame.draw.rect(surf, (80, 70, 60), r, 1)
        b.draw_rulers(surf)
        for a in self.anims[:1]:
            a.draw(self, surf)
        # строка помощи
        H = surf.get_height()
        pygame.draw.rect(surf, (236, 228, 208), (0, H - 26, b.rect.w, 26))
        if self.compact:
            hint = self.log[-1] if self.log else tr("help_touch")
        else:
            hint = tr("help_keys")
            if self.hover:
                hint = f"{cell_label(*self.hover)}   ·   " + hint
        text(surf, hint, (8, H - 23), 14)
        if self.chat:
            self.chat.draw(surf)
        self._draw_panel(surf)
        self.toast.draw(surf, b.rect.centerx, b.rect.top + 150)
        if self.status_open:
            self._draw_status(surf)
        elif v.winner is not None and self.idle():
            self._draw_game_over(surf)
        if self.disconnected:
            self._overlay(surf, tr("disconnected"))

    def _ov_button(self, surf, center, label, cb, w=220):
        rect = pygame.Rect(0, 0, w, 44)
        rect.center = center
        Button(rect, label).draw(surf)
        self._ov_btns.append((rect, cb))

    def _overlay(self, surf, msg):
        r = self.board.rect
        sh = pygame.Surface(r.size, pygame.SRCALPHA)
        sh.fill((240, 232, 210, 190))
        surf.blit(sh, r)
        text(surf, msg, (r.centerx, r.centery - 40), 44, kind="hand", center=True)
        if self.reconnecting:
            text(surf, tr("reconnecting"), (r.centerx, r.centery + 10), 20, center=True)
        elif self.session.net and not self.session.is_host and self.view is not None and self.view.winner is None:
            self._ov_button(surf, (r.centerx - 120, r.centery + 40), tr("reconnect"), self._reconnect)
            self._ov_button(surf, (r.centerx + 120, r.centery + 40), tr("menu"), self._leave_now)
        else:
            self._ov_button(surf, (r.centerx, r.centery + 40), tr("menu"), self._leave_now)

    def _reconnect(self):
        import threading

        def run():
            try:
                self.session.reconnect()
                self.disconnected = False
            except OSError as ex:
                from net.client import describe_error
                c = self.session.client
                k, p = describe_error(ex, c.host, c.port)
                self.toast.add(tr(k, **p), 6, (160, 40, 30))
            self.reconnecting = False
        self.reconnecting = True
        threading.Thread(target=run, daemon=True).start()

    def _draw_waiting(self, surf):
        """Партия ещё не началась: подсказка, как сопернику подключиться."""
        from net.server import local_ip, PUBLIC_IP, DEFAULT_PORT
        r = self.board.rect
        box = pygame.Rect(0, 0, min(760, r.w - 40), min(440, r.h - 40))
        box.center = r.center
        pygame.draw.rect(surf, (250, 246, 234), box, border_radius=12)
        pygame.draw.rect(surf, INK, box, 2, border_radius=12)
        dots = "." * (1 + int(self.t * 2) % 3)
        text(surf, tr("wait_title") + dots, (box.centerx, box.y + 36), 40, kind="hand", bold=True, center=True)
        x, y, w = box.x + 30, box.y + 80, box.w - 60
        sess = self.session
        if sess.is_host:
            port = DEFAULT_PORT
            for line in wrap(tr("wait_lan"), 17, w):
                text(surf, line, (x, y), 17)
                y += 23
            text(surf, f"{local_ip()}", (box.centerx, y + 22), 46, (40, 70, 130), bold=True, center=True)
            y += 58
            pub = PUBLIC_IP[0]
            msg = tr("wait_net", ip=pub, port=port) if pub else tr("wait_net_unknown", port=port)
            for line in wrap(msg, 15, w):
                text(surf, line, (x, y), 15, (100, 90, 80))
                y += 20
        else:
            c = sess.client
            for line in wrap(tr("wait_room", name=sess.room_name, addr=f"{c.host}:{c.port}"), 17, w):
                text(surf, line, (x, y), 17)
                y += 23
        self._ov_button(surf, (box.centerx, box.bottom - 36), tr("cancel_game"), self._leave_now)

    def _draw_game_over(self, surf):
        v = self.view
        msg = tr("win_" + (v.win_reason or "fleet"), side=side_name(v.winner, True))
        sub = tr("you_win") if v.winner == self.my_side else tr("you_lose")
        r = self.board.rect
        box = pygame.Rect(0, 0, min(760, r.w - 40), 220)
        box.center = r.center
        pygame.draw.rect(surf, (248, 243, 228), box.inflate(16, 16), border_radius=10)
        pygame.draw.rect(surf, INK, box.inflate(16, 16), 2, border_radius=10)
        stripe = pygame.Rect(box.x, box.y, box.w, 12)
        pygame.draw.rect(surf, art.SIDE_COL[v.winner], stripe)
        text(surf, sub, (box.centerx, box.top + 50), 52, kind="hand", center=True, bold=True)
        text(surf, msg, (box.centerx, box.top + 110), 22, center=True)
        self._ov_button(surf, (box.centerx, box.bottom - 40), tr("menu"), self._leave_now, 200)

    def _draw_panel(self, surf):
        p = self.panel
        surf.blit(self.paper, p)
        pygame.draw.line(surf, INK, p.topleft, p.bottomleft, 2)
        v = self.view
        x = p.x + 14
        # заголовок хода
        if v is not None:
            col = art.SIDE_COL[v.current]
            pygame.draw.rect(surf, col, (x, 14, 22, 16))
            pygame.draw.rect(surf, INK, (x, 14, 22, 16), 1)
            who = tr("your_turn") if v.current == self.my_side else (tr("turn_of", side=side_name(v.current, True)))
            if v.winner is not None:
                who = tr("you_win") if v.winner == self.my_side else tr("you_lose")
            text(surf, who, (x + 32, 6 if not self.compact else 0), 30 if not self.compact else 26, kind="hand", bold=True)
            text(surf, tr("turn_n", n=v.turn_no) + ("   " + self.title if self.title else ""),
                 (x + 32, 40 if not self.compact else 28), 14 if not self.compact else 12, (110, 100, 90))
            pygame.draw.rect(surf, art.SIDE_COL[self.my_side], (p.right - 34, 14, 20, 14))
            pygame.draw.rect(surf, INK, (p.right - 34, 14, 20, 14), 1)
        self.spinner.draw(surf)
        cy = self.spinner.center[1] + self.spinner.R + (22 if not self.compact else 14)
        if self.spin_text:
            text(surf, self.spin_text, (p.centerx, cy), 26 if not self.compact else 22, kind="hand", bold=True, center=True)
        cy += 22 if not self.compact else 14
        if v is not None:
            if v.wind:
                w = f"{tr('wind')}: {tr(v.wind['strength'])} {tr('toward')} {dir_name(v.wind['dir'])}"
            else:
                w = f"{tr('wind')}: {tr('wind_none')}"
            text(surf, w, (x, cy), 15)
            hint = ""
            if self.can_act():
                if self.pending_fire:
                    hint = tr("fire_hint")
                elif v.wind is None:
                    hint = tr("spin_hint")
                elif self._no_move_reason():
                    hint = self._no_move_reason()
                elif self.salvo:
                    hint = tr("salvo_on")
            elif self.opp_left:
                hint = tr("opponent_left")
            fs = 15 if not self.compact else 13
            for i, line in enumerate(wrap(hint, fs, self.pw - 28)[:4 if not self.compact else 3]):
                text(surf, line, (x, cy + (22 if not self.compact else 18) + i * (fs + 3)), fs, (120, 60, 40))
        self._draw_card(surf, x, self.card_top + 10)
        for bt in self.btns.values():
            bt.draw(surf)
        # журнал
        if self.compact:
            return
        y0 = self.log_top
        text(surf, tr("log"), (x, y0), 16, bold=True)
        y = y0 + 22
        lines = []
        for s in self.log[-40:]:
            lines += wrap(s, 14, self.pw - 28)
        avail = (p.bottom - y - 6) // 17
        for line in lines[-avail:] if avail > 0 else []:
            text(surf, line, (x, y), 14, (70, 60, 50))
            y += 17

    def _draw_card(self, surf, x, y):
        v = self.view
        if v is None:
            return
        u = None
        if self.focus_ref:
            u = v.unit(self.focus_ref)
        elif self.selected:
            u = v.unit(self.selected[-1])
        if u is None:
            return
        if isinstance(u, Ship) and u.sunk:
            return
        c = self.compact
        W = self.pw - 28
        fs = 13 if c else 14
        ln = 17 if c else 19
        box = pygame.Rect(x - 4, y - 4, W + 8, self.card_h)
        pygame.draw.rect(surf, (250, 246, 234), box, border_radius=6)
        pygame.draw.rect(surf, (170, 160, 140), box, 1, border_radius=6)
        if isinstance(u, Ship):
            t = u.t
            spr = art.ship_sprite(u.type, u.side, 40 if c else 52)
            surf.blit(spr, (x + W - spr.get_width(), y))
            text(surf, f"«{ship_name(u)}»" if self._ru() else ship_name(u), (x, y), 17 if c else 20, bold=True)
            yy = y + (21 if c else 24)
            if c:
                text(surf, f"{type_name(u.type)} · {cell_label(u.x, u.y)}", (x, yy), fs)
            else:
                text(surf, f"{type_name(u.type)}", (x, yy), fs)
                yy += 18
                text(surf, f"{t.guns} {tr('guns')} · {cell_label(u.x, u.y)}", (x, yy), fs, (110, 100, 90))
            yy += ln + (1 if not c else 0)
            text(surf, f"{tr('holes')}: {u.hits}/{t.hp}   {tr('shots')}: {t.shots}   {tr('range')}: {t.range}", (x, yy), fs)
            yy += ln
            calm = t.calm if t.calm else "—"
            text(surf, f"{tr('speed')}: {t.fresh} / {calm} / {t.storm}", (x, yy), fs)
            yy += ln + (1 if not c else 0)
            st = []
            if u.docked:
                st.append(tr("docked", n=u.repair_left))
            if u.crew is not None:
                st.append(tr("crew"))
            if u.moved and u.side == v.current:
                st.append(tr("moved"))
            if u.shot and u.side == v.current:
                st.append(tr("shot_done"))
            if u.hits and u.side == self.my_side:
                if v.repairing_in_port(u):
                    st.append(tr("repairing_here"))
                else:
                    st.append(tr("repair_any_port"))
            for i, line in enumerate(wrap(", ".join(st), fs, W)[:1 if c else 2]):
                text(surf, line, (x, yy + i * 18), fs, (150, 60, 40))
        else:
            t = u.t
            text(surf, tr("fort1" if u.line == 1 else "fort2") + f"  №{u.id + 1}", (x, y), 17 if c else 20, bold=True)
            text(surf, f"{side_name(u.owner)} · {cell_label(u.x, u.y)}" + (f" · {tr('fort_ruined')}" if u.destroyed else ""),
                 (x, y + (22 if c else 26)), fs)
            text(surf, f"{tr('holes')}: {u.hits}/{t.hp}   {tr('shots')}: {t.shots}   {tr('range')}: {t.range}",
                 (x, y + (40 if c else 48)), fs)
            if u.repair:
                text(surf, tr("ev_fort_repair_progress", fort="", n=u.hits).strip(), (x, y + (58 if c else 70)), fs, (150, 60, 40))
            isz = 44 if c else 56
            ic = self.board.fort_icon(u.line, u.destroyed, isz)
            surf.blit(ic, (x + W - isz, y))


class SaveDialog:
    """Окно «Сохранить игру»: имя сохранения поверх замершего поля боя."""

    def __init__(self, app, game_scene):
        import time as _t
        self.app = app
        self.gs = game_scene
        v = game_scene.view
        stamp = _t.strftime("%d.%m %H:%M")
        default = tr("save_default", n=v.turn_no, t=stamp)
        self.inp = TextInput((0, 0, 460, 38), default, 20, 60)
        self.inp.set_focus(True)
        self.inp.on_enter = self._ok
        self.b_ok = Button((0, 0, 180, 42), lambda: tr("save_game"), self._ok, size=18)
        self.b_cancel = Button((0, 0, 180, 42), lambda: tr("cancel"), self._cancel, size=18)
        self.msg = ""
        self.layout(app.screen.get_size())

    def layout(self, size):
        W, H = size
        self.box = pygame.Rect(0, 0, 560, 240)
        self.box.center = (W // 2, H // 2 - (60 if H < 700 else 0))
        self.inp.rect.topleft = (self.box.x + 50, self.box.y + 92)
        self.b_ok.rect.topleft = (self.box.x + 90, self.box.bottom - 62)
        self.b_cancel.rect.topleft = (self.box.right - 270, self.box.bottom - 62)

    def on_resize(self, size):
        self.gs.on_resize(size)
        self.layout(size)

    def _ok(self):
        import saves
        name = self.inp.value.strip()
        if not name:
            return
        data = self.gs.save_data()
        if data is None:
            self.msg = tr("save_wait")
            return
        mode, state = data
        try:
            saves.save_game(name, mode, self.gs.map, state, self.gs.my_side, self.gs.title, self.gs.log)
        except OSError as ex:
            self.msg = str(ex)
            return
        self.inp.set_focus(False)
        self.app.pop()
        self.gs.toast.add(tr("saved_ok", name=name), 3, (40, 110, 50))

    def _cancel(self):
        self.inp.set_focus(False)
        self.app.pop()

    def event(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self._cancel()
            return
        for w in (self.inp, self.b_ok, self.b_cancel):
            if w.event(e):
                return

    def update(self, dt):
        self.gs.toast.update(dt)

    def draw(self, surf):
        self.gs.draw(surf)
        sh = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        sh.fill((40, 30, 20, 110))
        surf.blit(sh, (0, 0))
        pygame.draw.rect(surf, (250, 246, 234), self.box, border_radius=12)
        pygame.draw.rect(surf, INK, self.box, 2, border_radius=12)
        text(surf, tr("save_game"), (self.box.centerx, self.box.y + 34), 36, kind="hand", bold=True, center=True)
        text(surf, tr("save_name"), (self.inp.rect.x, self.inp.rect.y - 22), 15, bold=True)
        for w in (self.inp, self.b_ok, self.b_cancel):
            w.draw(surf)
        if self.msg:
            text(surf, self.msg, (self.box.centerx, self.inp.rect.bottom + 14), 14, (160, 40, 30), center=True)
