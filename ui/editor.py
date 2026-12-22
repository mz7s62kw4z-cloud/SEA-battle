"""Редактор карт: кисть суши/моря, рифы, форты I и II линии, Королевские порты; генерация, проверка, сохранение."""
import math
import os

import pygame

from game.gamemap import GameMap, SUB, LAND, SEA
from game.mapgen import generate
from game.data import PORT_CAPACITY, DIRS
from . import art
from .board import Board, C
from .i18n import tr, side_name, cell_label
from .widgets import Button, TextInput, Slider, Toast, text, wrap, INK
from .scenes import Scene, FileDialog, MAPS_DIR, SetupScene

PANEL = 300


class EditorScene(Scene):
    def __init__(self, app, gmap=None):
        super().__init__(app)
        from .scenes import reset_side_style
        reset_side_style()
        self.map = gmap or generate(50, 50)
        self.board = Board(self.map, fast=True)
        self.tool = "land"
        self.side = 0
        self.brush = 3          # радиус кисти в подклетках
        self.painting = False
        self.dirty = False
        self.hover = None
        self.tools = {}
        for k in ("land", "sea", "reef", "fort1", "fort2", "royal", "erase"):
            self.tools[k] = Button((0, 0, 130, 34), (lambda k=k: tr("ed_" + k)), (lambda k=k: self._tool(k)), toggle=True, size=16)
        self.tools["land"].on = True
        self.b_s0 = Button((0, 0, 130, 34), lambda: tr("side0"), lambda: self._side(0), toggle=True, on=True, size=16)
        self.b_s1 = Button((0, 0, 130, 34), lambda: tr("side1"), lambda: self._side(1), toggle=True, size=16)
        self.size = Slider((0, 0, 200, 20), 40, 80, self.map.w, 2)
        self.b_new = Button((0, 0, 130, 34), lambda: tr("ed_new"), self._new, size=16)
        self.b_gen = Button((0, 0, 130, 34), lambda: tr("ed_gen"), self._gen, size=16)
        self.fname = TextInput((0, 0, 270, 32), self.map.name or "my_map", 16, 40)
        self.b_save = Button((0, 0, 130, 34), lambda: tr("ed_save"), self._save, size=16)
        self.b_load = Button((0, 0, 130, 34), lambda: tr("ed_load"), self._load, size=16)
        self.b_check = Button((0, 0, 130, 34), lambda: tr("ed_check"), self._check, size=16)
        self.b_play = Button((0, 0, 130, 34), lambda: tr("play_ai"), self._play, size=14)
        self.b_back = Button((0, 0, 270, 36), lambda: tr("menu"), app.go_menu, size=16)
        self.widgets = list(self.tools.values()) + [self.b_s0, self.b_s1, self.size, self.b_new, self.b_gen,
                                                    self.fname, self.b_save, self.b_load, self.b_check, self.b_play, self.b_back]
        self.layout(app.screen.get_size())
        self.board.fit()

    def layout(self, size):
        W, H = size
        compact = H < 700
        panel = PANEL if not compact else 300
        self.board.set_rect((0, 0, W - panel, H - 26))
        px = W - panel + 12
        self.px = px
        keys = ["land", "sea", "reef", "erase", "fort1", "fort2", "royal"]
        if compact:
            for i, k in enumerate(keys):
                self.tools[k].rect = pygame.Rect(px + (i % 3) * 92, 40 + (i // 3) * 36, 88, 32)
            y = 40 + 3 * 36 + 22
            bh, gap = 32, 36
        else:
            y = 50
            for i, k in enumerate(keys):
                self.tools[k].rect = pygame.Rect(px + (i % 2) * 140, y + (i // 2) * 40, 130, 34)
            y += 4 * 40 + 30
            bh, gap = 34, 40
        for b in (self.b_s0, self.b_s1, self.b_new, self.b_gen, self.b_save, self.b_load, self.b_check, self.b_play):
            b.rect.size = (130, bh)
        self.b_s0.rect.topleft = (px, y)
        self.b_s1.rect.topleft = (px + 140, y)
        y += gap + (44 if not compact else 22)
        self.size.rect.topleft = (px + 20, y)
        y += 30 if not compact else 22
        self.b_new.rect.topleft = (px, y)
        self.b_gen.rect.topleft = (px + 140, y)
        y += gap + (30 if not compact else 22)
        self.fname.rect = pygame.Rect(px, y, 270, 32 if not compact else 30)
        y += gap
        self.b_save.rect.topleft = (px, y)
        self.b_load.rect.topleft = (px + 140, y)
        y += gap + 2
        self.b_check.rect.topleft = (px, y)
        self.b_play.rect.topleft = (px + 140, y)
        self.msg_y = y + gap + 4
        self.b_back.rect = pygame.Rect(px, H - (50 if not compact else 42), 270, 36 if not compact else 32)
        self.compact = compact
        self.paper = None

    def _tool(self, k):
        self.tool = k
        for kk, b in self.tools.items():
            b.on = kk == k

    def _side(self, s):
        self.side = s
        self.b_s0.on, self.b_s1.on = s == 0, s == 1

    def _set_map(self, m):
        self.map = m
        self.board = Board(m, fast=True)
        self.layout(self.app.screen.get_size())
        self.board.fit()
        self.size.value = m.w
        self.fname.value = (m.name or "my_map").replace("/", "_")

    def _new(self):
        self._set_map(GameMap(self.size.value, self.size.value))

    def _gen(self):
        self._set_map(generate(self.size.value, self.size.value))

    def _save(self):
        name = self.fname.value.strip() or "my_map"
        name = "".join(ch for ch in name if ch.isalnum() or ch in " _-.").strip() or "my_map"
        if not name.endswith(".json"):
            name += ".json"
        os.makedirs(MAPS_DIR, exist_ok=True)
        self.map.name = name[:-5]
        path = os.path.join(MAPS_DIR, name)
        self.map.save(path)
        self.toast.add(tr("ed_saved", f=name), 3)

    def _load(self):
        def picked(p):
            try:
                self._set_map(GameMap.load(p))
            except Exception as ex:
                self.toast.add(str(ex), 4)
        self.app.push(FileDialog(self.app, picked))

    def _errors(self):
        out = []
        for k, p in self.map.validate():
            p = dict(p)
            if "side" in p:
                p["side"] = side_name(p["side"], True)
            if "fort" in p:
                p["fort"] = p["fort"] + 1
            out.append(tr(k, **p))
        return out

    def _check(self):
        self._refresh()
        errs = self._errors()
        if errs:
            for e in errs[:3]:
                self.toast.add(e, 5, (160, 40, 30))
        else:
            self.toast.add(tr("ed_ok"), 3, (40, 110, 40))

    def _play(self):
        self._refresh()
        if self._errors():
            self._check()
            return
        from session import LocalSession
        from .game_scene import GameScene
        m = GameMap.from_dict(self.map.to_dict())
        sess = LocalSession(m, human_side=self.side)
        self.app.push(GameScene(self.app, sess, m, self.side, sess.poll()[0]["state"], tr("editor")))

    def _refresh(self):
        self.map.invalidate()
        if self.dirty:
            self.board.rebuild(fast=True)
            self.dirty = False

    # ---------------------------------------------------------------- инструменты
    def _paint(self, pos):
        wx, wy = self.board.screen_to_world(pos)
        sx, sy = wx / C * SUB, wy / C * SUB
        r = self.brush
        v = 1 if self.tool == "land" else 0
        protected = set()
        for f in self.map.forts:
            protected |= {tuple(c) for c in f["port"]}
        for r_ in self.map.royal.values():
            protected.add(tuple(r_["cell"]))
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r + 0.5:
                    ix, iy = int(sx + dx), int(sy + dy)
                    cell = (ix // SUB, iy // SUB)
                    if v and cell in protected:
                        continue
                    self.map.sub_set(ix, iy, v)
        self.dirty = True
        # быстрый предпросмотр прямо в мировом слое
        col = (178, 192, 128) if v else (205, 228, 236)
        pygame.draw.circle(self.board.world, col, (wx, wy), r * C / SUB)
        self.board._cache_key = None

    def _water_neighbors(self, x, y, used):
        cand = []
        for dist in (1, 2):
            for dy in range(-dist, dist + 1):
                for dx in range(-dist, dist + 1):
                    if max(abs(dx), abs(dy)) != dist:
                        continue
                    c = (x + dx, y + dy)
                    if self.map.in_bounds(*c) and self.map.capacity(*c) > 0 and c not in used:
                        cand.append((dist, abs(dx) + abs(dy), c))
        cand.sort()
        return [c for _, _, c in cand]

    def _click_cell(self, cell):
        m = self.map
        m.invalidate()
        x, y = cell
        if self.tool == "reef":
            if (x, y) in m.reefs:
                m.reefs.discard((x, y))
            elif m.terrain(x, y) == SEA and m.port_of(x, y) is None:
                m.reefs.add((x, y))
            self.dirty = True
        elif self.tool in ("fort1", "fort2"):
            # форт — в центре гавани; гавань — 6–8 соседних клеток воды
            self._remove_at(cell)
            used = set()
            for f in m.forts:
                used |= {tuple(c) for c in f["port"]} | {tuple(f["cell"])}
            for r in m.royal.values():
                used |= {tuple(r["cell"]), tuple(r["land"])}
            if (x, y) in used:
                self.toast.add(tr("ed_fort_need"), 3, (160, 40, 30))
                return
            port = [(x + dx, y + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                    if (dx or dy) and m.in_bounds(x + dx, y + dy) and (x + dx, y + dy) not in used
                    and (x + dx, y + dy) not in m.reefs and m.capacity(x + dx, y + dy) > 0]
            if len(port) < 6:
                self.toast.add(tr("ed_no_port"), 3, (160, 40, 30))
                return
            m.forts.append({"id": len(m.forts), "side": self.side, "line": 1 if self.tool == "fort1" else 2,
                            "cell": (x, y), "port": port})
            m.fill_cell(x, y, 1)
            self.dirty = True
        elif self.tool == "royal":
            if m.terrain(x, y) == LAND or m.port_of(x, y) is not None or (x, y) in m.reefs:
                self.toast.add(tr("ed_royal_need"), 3, (160, 40, 30))
                return
            land = None
            for dx, dy in DIRS[::2] + DIRS[1::2]:
                if m.in_bounds(x + dx, y + dy) and m.terrain(x + dx, y + dy) == LAND:
                    land = (x + dx, y + dy)
                    break
            if land is None:
                self.toast.add(tr("ed_royal_need"), 3, (160, 40, 30))
                return
            m.royal[self.side] = {"cell": (x, y), "land": land}
            self.dirty = True
        elif self.tool == "erase":
            self._remove_at(cell)
        m.invalidate()

    def _remove_at(self, cell):
        m = self.map
        before = len(m.forts)
        removed = [f for f in m.forts if tuple(f["cell"]) == cell or cell in [tuple(c) for c in f["port"]]]
        for f in removed:
            fx, fy = f["cell"]
            m.invalidate()
            lone = all(m.land_fraction(fx + dx, fy + dy) == 0 for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
            if lone:
                m.fill_cell(fx, fy, 0)   # форт стоял посреди воды — убрать и его скалу
        m.forts = [f for f in m.forts if f not in removed]
        for i, f in enumerate(m.forts):
            f["id"] = i
        for s, r in list(m.royal.items()):
            if tuple(r["cell"]) == cell or tuple(r["land"]) == cell:
                del m.royal[s]
        m.reefs.discard(cell)
        m.invalidate()
        self.dirty = True

    # ---------------------------------------------------------------- цикл
    def event(self, e):
        if super().event(e):
            return True
        if self.board.handle_pan(e):
            return True
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.board.rect.collidepoint(e.pos):
            if self.tool in ("land", "sea"):
                self.painting = True
                self._paint(e.pos)
            else:
                c = self.board.screen_to_cell(e.pos)
                if c:
                    self._click_cell(c)
                    self._refresh()
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.painting:
            self.painting = False
            self._refresh()
        elif e.type == pygame.MOUSEMOTION:
            self.hover = self.board.screen_to_cell(e.pos)
            if self.painting and self.board.multitouch:
                self.painting = False          # начался жест двумя пальцами
                self._refresh()
            elif self.painting:
                self._paint(e.pos)
        elif e.type == pygame.KEYDOWN and not self.fname.focus:
            if e.key == pygame.K_LEFTBRACKET:
                self.brush = max(1, self.brush - 1)
            elif e.key == pygame.K_RIGHTBRACKET:
                self.brush = min(12, self.brush + 1)
            elif e.key == pygame.K_ESCAPE:
                self.app.go_menu()
        return False

    def update(self, dt):
        super().update(dt)
        from .scenes import reset_side_style
        reset_side_style()          # после пробной партии с компьютером вернуть жёлтых и зелёных
        if not self.fname.focus:
            self.board.key_pan(dt)

    def draw(self, surf):
        self.draw_bg(surf)
        b = self.board
        b.draw_background(surf)
        clip = surf.get_clip()
        surf.set_clip(b.rect)
        cs = C * b.zoom
        for f in self.map.forts:
            b.tint_cells(surf, f["port"], art.SIDE_COL[f["side"]], 70)
            r = b.cell_rect(*f["cell"])
            ic = b.fort_icon(f["line"], False, max(6, int(cs * (1.3 if f["line"] == 1 else 1.05))))
            surf.blit(ic, ic.get_rect(center=r.center))
            art.draw_flag(surf, r.centerx, r.centery, cs * 0.9, f["side"])
            text(surf, ("I" if f["line"] == 1 else "II"), (r.centerx, r.bottom + 6), max(10, int(cs * 0.5)), INK, bold=True, center=True)
        for side, rr in self.map.royal.items():
            r = b.cell_rect(*rr["land"])
            ic = b.royal_icon(max(6, int(cs * 1.3)))
            surf.blit(ic, ic.get_rect(center=r.center))
            art.draw_flag(surf, r.centerx, r.centery - cs * 0.05, cs * 0.95, side, crown=True)
            pygame.draw.rect(surf, art.SIDE_COL_DARK[side], b.cell_rect(*rr["cell"]), 3)
        if self.hover:
            if self.tool in ("land", "sea"):
                pygame.draw.circle(surf, INK, pygame.mouse.get_pos(), self.brush * cs / SUB, 1)
            else:
                pygame.draw.rect(surf, INK, b.cell_rect(*self.hover), 2)
        surf.set_clip(clip)
        b.draw_rulers(surf)
        H = surf.get_height()
        pygame.draw.rect(surf, (236, 228, 208), (0, H - 26, b.rect.w, 26))
        hint = tr("ed_help") if not self.compact else tr("ed_help_touch")
        if self.hover and not self.compact:
            hint = f"{cell_label(*self.hover)}   ·   " + hint
        text(surf, hint, (8, H - 23), 14)
        # панель
        px = self.px
        pygame.draw.line(surf, INK, (px - 12, 0), (px - 12, H), 2)
        c = self.compact
        text(surf, tr("editor"), (px, 6 if not c else 0), 32 if not c else 28, kind="hand", bold=True)
        text(surf, tr("ed_side"), (self.b_s0.rect.x, self.b_s0.rect.y - (22 if not c else 19)), 15 if not c else 14, bold=True)
        text(surf, f"{tr('size')}: {self.size.value}×{self.size.value}", (px, self.size.rect.y - (30 if not c else 22)), 15 if not c else 14, bold=True)
        text(surf, tr("ed_name"), (px, self.fname.rect.y - (22 if not c else 19)), 15 if not c else 14, bold=True)
        if self.compact:
            text(surf, f"{tr('ed_brush')}: {self.brush}", (px + 188, self.tools["royal"].rect.y + 6), 14)
        else:
            text(surf, f"{tr('ed_brush')}: {self.brush}  [ ]", (px + 140, self.tools["royal"].rect.y + 8), 15)
        for w in self.widgets:
            w.draw(surf)
        y = self.msg_y
        cnt = {(s, l): 0 for s in (0, 1) for l in (1, 2)}
        for f in self.map.forts:
            cnt[(f["side"], f["line"])] += 1
        for s in (0, 1):
            line = f"{side_name(s)}: I {cnt[(s, 1)]}/3 · II {cnt[(s, 2)]}/3 · {tr('ed_royal')} {'+' if s in self.map.royal else '—'}"
            text(surf, line, (px, y), 14, art.SIDE_COL_DARK[s], bold=True)
            y += 20
        self.toast.draw(surf, b.rect.centerx, 20)
