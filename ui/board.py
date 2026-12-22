"""Игровое поле: камера (сдвиг/масштаб), отрисовка карты, кораблей, фортов и подсказок, выбор мышью."""
import math

import pygame

from game.data import DIRS
from . import art
from .widgets import font, INK
from .i18n import col_label

C = 32  # пикселей на клетку в «мировом» слое (на телефоне — 24)
LOGICAL = [1280, 800]  # логический размер экрана (для пересчёта координат пальцев)


class Board:
    def __init__(self, gmap, fast=False):
        self.map = gmap
        self.world = art.render_map(gmap, C, fast=fast)
        self.rect = pygame.Rect(0, 0, 800, 600)
        self.zoom = 1.0
        self.cx, self.cy = gmap.w * C / 2, gmap.h * C / 2
        self._cache_key = None
        self._cache = None
        self._fort_icons = {}
        self.pan_drag = None
        self.pan_buttons = (2, 3)  # кнопки мыши для перетаскивания карты (в бою — только средняя)
        self.fingers = {}          # id пальца -> (x, y) в логических координатах
        self.gesture = None        # (центр, расстояние) при жесте двумя пальцами
        self.gesture_used = False  # жест был — касание не считается щелчком

    def rebuild(self, fast=False):
        self.world = art.render_map(self.map, C, fast=fast)
        self._cache_key = None

    # ---------------------------------------------------------------- камера
    def set_rect(self, r):
        self.rect = pygame.Rect(r)
        self._cache_key = None

    def fit(self):
        self.zoom = max(0.3, min(2.0, min(self.rect.w / (self.map.w * C), self.rect.h / (self.map.h * C))))
        self.cx, self.cy = self.map.w * C / 2, self.map.h * C / 2
        self._clamp()

    def focus(self, cell, zoom=None):
        if zoom:
            self.zoom = zoom
        self.cx, self.cy = (cell[0] + 0.5) * C, (cell[1] + 0.5) * C
        self._clamp()

    def _clamp(self):
        W, H = self.map.w * C, self.map.h * C
        vw, vh = self.rect.w / self.zoom, self.rect.h / self.zoom
        m = C * 2
        if vw >= W + 2 * m:
            self.cx = W / 2
        else:
            self.cx = min(max(self.cx, vw / 2 - m), W - vw / 2 + m)
        if vh >= H + 2 * m:
            self.cy = H / 2
        else:
            self.cy = min(max(self.cy, vh / 2 - m), H - vh / 2 + m)

    def zoom_at(self, pos, factor):
        wx, wy = self.screen_to_world(pos)
        self.zoom = max(0.3, min(2.5, self.zoom * factor))
        # точка под курсором остаётся на месте
        self.cx = wx - (pos[0] - self.rect.centerx) / self.zoom
        self.cy = wy - (pos[1] - self.rect.centery) / self.zoom
        self._clamp()

    def world_to_screen(self, wx, wy):
        return (self.rect.centerx + (wx - self.cx) * self.zoom, self.rect.centery + (wy - self.cy) * self.zoom)

    def screen_to_world(self, pos):
        return (self.cx + (pos[0] - self.rect.centerx) / self.zoom, self.cy + (pos[1] - self.rect.centery) / self.zoom)

    def screen_to_cell(self, pos):
        if not self.rect.collidepoint(pos):
            return None
        wx, wy = self.screen_to_world(pos)
        x, y = int(wx // C), int(wy // C)
        if self.map.in_bounds(x, y):
            return (x, y)
        return None

    def cell_rect(self, x, y):
        sx, sy = self.world_to_screen(x * C, y * C)
        s = C * self.zoom
        return pygame.Rect(round(sx), round(sy), math.ceil(s), math.ceil(s))

    def cell_center(self, x, y):
        return self.world_to_screen((x + 0.5) * C, (y + 0.5) * C)

    def ensure_visible(self, cell, margin=2):
        """Если клетка вне экрана — перевести камеру на неё."""
        r = self.cell_rect(*cell)
        inner = self.rect.inflate(-margin * 2 * C * self.zoom, -margin * 2 * C * self.zoom)
        if not inner.colliderect(r):
            self.focus(cell)

    def _finger_pos(self, e):
        return (e.x * LOGICAL[0], e.y * LOGICAL[1])

    def handle_touch(self, e):
        """Два пальца: сдвиг карты и масштаб щипком. True, если событие поглощено жестом."""
        if e.type == pygame.FINGERDOWN:
            self.fingers[e.finger_id] = self._finger_pos(e)
            if len(self.fingers) >= 2:
                self.gesture_used = True
                self.pan_drag = None
                self.gesture = self._gesture_state()
            return len(self.fingers) >= 2
        if e.type == pygame.FINGERUP:
            self.fingers.pop(e.finger_id, None)
            if len(self.fingers) < 2:
                self.gesture = None
            return False
        if e.type == pygame.FINGERMOTION:
            if e.finger_id in self.fingers:
                self.fingers[e.finger_id] = self._finger_pos(e)
            if len(self.fingers) >= 2 and self.gesture:
                (cx0, cy0), d0 = self.gesture
                (cx1, cy1), d1 = self._gesture_state()
                if d0 > 5 and d1 > 5:
                    self.zoom_at((cx1, cy1), d1 / d0)
                self.cx -= (cx1 - cx0) / self.zoom
                self.cy -= (cy1 - cy0) / self.zoom
                self._clamp()
                self.gesture = ((cx1, cy1), d1)
                return True
        return False

    def _gesture_state(self):
        pts = list(self.fingers.values())[:2]
        (x0, y0), (x1, y1) = pts
        return ((x0 + x1) / 2, (y0 + y1) / 2), math.hypot(x1 - x0, y1 - y0)

    @property
    def multitouch(self):
        return len(self.fingers) >= 2

    def handle_pan(self, e):
        """ПКМ/СКМ — перетаскивание, колесо — масштаб, стрелки — сдвиг, два пальца — жест.
        True, если событие обработано."""
        if e.type in (pygame.FINGERDOWN, pygame.FINGERUP, pygame.FINGERMOTION):
            return self.handle_touch(e)
        if e.type == pygame.MOUSEBUTTONDOWN and e.button in self.pan_buttons and self.rect.collidepoint(e.pos):
            self.pan_drag = (e.pos, self.cx, self.cy)
            return True
        if e.type == pygame.MOUSEBUTTONUP and e.button in self.pan_buttons:
            self.pan_drag = None
            return True
        if e.type == pygame.MOUSEMOTION and self.pan_drag:
            (px, py), cx, cy = self.pan_drag
            self.cx = cx - (e.pos[0] - px) / self.zoom
            self.cy = cy - (e.pos[1] - py) / self.zoom
            self._clamp()
            return True
        if e.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            self.zoom_at(pygame.mouse.get_pos(), 1.15 ** e.y)
            return True
        return False

    def key_pan(self, dt):
        k = pygame.key.get_pressed()
        v = 700 * dt / self.zoom
        dx = (k[pygame.K_RIGHT] or k[pygame.K_d]) - (k[pygame.K_LEFT] or k[pygame.K_a])
        dy = (k[pygame.K_DOWN] or k[pygame.K_s]) - (k[pygame.K_UP] or k[pygame.K_w])
        if dx or dy:
            self.cx += dx * v
            self.cy += dy * v
            self._clamp()

    # ---------------------------------------------------------------- отрисовка
    def draw_background(self, surf):
        key = (round(self.cx, 1), round(self.cy, 1), round(self.zoom, 4), self.rect.size, id(self.world))
        if key != self._cache_key:
            W, H = self.world.get_size()
            vw, vh = self.rect.w / self.zoom, self.rect.h / self.zoom
            x0, y0 = self.cx - vw / 2, self.cy - vh / 2
            src = pygame.Rect(math.floor(x0), math.floor(y0), math.ceil(vw) + 2, math.ceil(vh) + 2).clip(pygame.Rect(0, 0, W, H))
            bg = pygame.Surface(self.rect.size)
            bg.fill(art.PAPER)
            if src.w > 0 and src.h > 0:
                part = self.world.subsurface(src)
                dw, dh = max(1, round(src.w * self.zoom)), max(1, round(src.h * self.zoom))
                if abs(self.zoom - 1) < 1e-3:
                    img = part
                else:
                    img = pygame.transform.smoothscale(part, (dw, dh)) if self.zoom < 1.6 else pygame.transform.scale(part, (dw, dh))
                bg.blit(img, ((src.x - x0) * self.zoom, (src.y - y0) * self.zoom))
            self._cache = bg
            self._cache_key = key
        surf.blit(self._cache, self.rect)

    def fort_icon(self, line, destroyed, size):
        k = (line, destroyed, size)
        if k not in self._fort_icons:
            self._fort_icons[k] = pygame.transform.smoothscale(art.fort_icon(C * 2, line, destroyed), (size, size))
        return self._fort_icons[k]

    def royal_icon(self, size):
        k = ("royal", size)
        if k not in self._fort_icons:
            self._fort_icons[k] = pygame.transform.smoothscale(art.royal_icon(C * 2), (size, size))
        return self._fort_icons[k]

    def ship_slots(self, game, hidden=()):
        """[(ship, screen_center, sprite_height)] — раскладка кораблей по клеткам."""
        cells = {}
        for s in game.ships:
            if s.sunk or s.docked or s.id in hidden:
                continue
            cells.setdefault((s.x, s.y), []).append(s)
        out = []
        cs = C * self.zoom
        for (x, y), lst in cells.items():
            cx, cy = self.cell_center(x, y)
            if len(lst) == 1:
                out.append((lst[0], (cx, cy), cs * 0.92))
            else:
                lst.sort(key=lambda s: s.id)
                for i, s in enumerate(lst[:2]):
                    out.append((s, (cx + (-0.22 if i == 0 else 0.22) * cs, cy + (-0.12 if i == 0 else 0.14) * cs), cs * 0.62))
        return out

    def ship_at(self, game, pos):
        best, bd = None, 1e9
        for s, (cx, cy), h in self.ship_slots(game):
            d = math.hypot(pos[0] - cx, pos[1] - cy)
            if d < h * 0.55 and d < bd:
                best, bd = s, d
        return best

    def draw_ship(self, surf, s, center, h, alpha=255, tilt=0):
        spr = art.ship_sprite(s.type, s.side, max(8, int(h)))
        if tilt:
            spr = pygame.transform.rotate(spr, tilt)
        if alpha < 255:
            spr = spr.copy()
            spr.set_alpha(alpha)
        r = spr.get_rect(center=(center[0], center[1] - h * 0.06))
        surf.blit(spr, r)
        return r

    def draw_units(self, surf, game, t, overrides=None, hidden=(), selected=(), dim=(), show_hp=True, sel_forts=()):
        overrides = overrides or {}
        clip = surf.get_clip()
        surf.set_clip(self.rect)
        cs = C * self.zoom
        # форты (основания)
        for f in game.forts:
            r = self.cell_rect(f.x, f.y)
            if r.colliderect(self.rect):
                ic = self.fort_icon(f.line, f.destroyed, max(6, int(cs * (1.3 if f.line == 1 else 1.05))))
                surf.blit(ic, ic.get_rect(center=r.center))
        for side, rr in self.map.royal.items():
            r = self.cell_rect(*rr["land"])
            ic = self.royal_icon(max(6, int(cs * 1.3)))
            surf.blit(ic, ic.get_rect(center=(r.centerx, r.centery + cs * 0.05)))
        # корабли
        slots = self.ship_slots(game, hidden=set(hidden) | set(overrides))
        for s, c, h in slots:
            if s.id in selected:
                pygame.draw.ellipse(surf, (250, 210, 60), pygame.Rect(0, 0, h * 1.25, h * 0.5).move(c[0] - h * 0.62, c[1] + h * 0.05), 3)
            self.draw_ship(surf, s, c, h, alpha=130 if s.id in dim else 255)
            if show_hp and s.hits:
                self._pips(surf, c[0], c[1] + h * 0.42, s.hits, s.t.hp, h)
            if s.crew is not None:
                pygame.draw.circle(surf, (240, 200, 60), (c[0] + h * 0.45, c[1] - h * 0.3), max(3, h * 0.1))
        # флаги и отметки фортов — поверх кораблей
        for f in game.forts:
            r = self.cell_rect(f.x, f.y)
            if not r.colliderect(self.rect):
                continue
            if not f.destroyed:
                art.draw_flag(surf, r.centerx, r.centery - cs * 0.05, cs * 0.9, f.owner, t + f.id)
            if f.hits and not f.destroyed and show_hp:
                self._pips(surf, r.centerx, r.bottom + 2, f.hits, f.t.hp, cs)
            nd = sum(1 for s in game.ships if s.docked and not s.sunk and s.dock_port == f.id)
            if nd:
                rr = pygame.Rect(0, 0, max(14, cs * 0.5), max(12, cs * 0.38))
                rr.center = (r.left + cs * 0.05, r.top + cs * 0.15)
                pygame.draw.rect(surf, (250, 246, 234), rr, border_radius=4)
                pygame.draw.rect(surf, INK, rr, 1, border_radius=4)
                img = font(max(9, int(rr.h * 0.8)), bold=True).render(f"+{nd}", True, (40, 90, 150))
                surf.blit(img, img.get_rect(center=rr.center))
            if f.repair:
                pygame.draw.circle(surf, (240, 200, 60), (r.right - cs * 0.15, r.top + cs * 0.2), max(3, cs * 0.14))
                pygame.draw.circle(surf, INK, (r.right - cs * 0.15, r.top + cs * 0.2), max(3, cs * 0.14), 1)
            if f.id in sel_forts:
                pygame.draw.rect(surf, (250, 210, 60), r.inflate(6, 6), 3, border_radius=6)
        for side, rr in self.map.royal.items():
            x, y = rr["land"]
            r = self.cell_rect(x, y)
            art.draw_flag(surf, r.centerx, r.centery - cs * 0.05, cs * 0.95, side, t * 0.8 + side, crown=True)
        for sid, (wx, wy, extra) in overrides.items():
            s = game.ships[sid]
            c = self.world_to_screen(wx, wy)
            self.draw_ship(surf, s, c, cs * 0.92 * extra.get("scale", 1), alpha=extra.get("alpha", 255), tilt=extra.get("tilt", 0))
        surf.set_clip(clip)

    def _pips(self, surf, cx, y, hits, hp, size):
        r = max(2, int(size * 0.06))
        gap = r * 2 + 1
        x0 = cx - (hp - 1) * gap / 2
        for i in range(hp):
            p = (int(x0 + i * gap), int(y))
            if i < hits:
                pygame.draw.circle(surf, (200, 50, 40), p, r)
            else:
                pygame.draw.circle(surf, (250, 248, 240), p, r)
            pygame.draw.circle(surf, INK, p, r, 1)

    def tint_cells(self, surf, cells, color, alpha=90, border=None):
        clip = surf.get_clip()
        surf.set_clip(self.rect)
        cs = math.ceil(C * self.zoom)
        tile = pygame.Surface((cs, cs), pygame.SRCALPHA)
        tile.fill((*color, alpha))
        for (x, y) in cells:
            r = self.cell_rect(x, y)
            if r.colliderect(self.rect):
                surf.blit(tile, r)
                if border:
                    pygame.draw.rect(surf, border, r, 2)
        surf.set_clip(clip)

    def fire_zone(self, game, u):
        """Клетки зоны обстрела (как на рисунке стр. 13)."""
        out = []
        m = self.map
        for dx, dy in DIRS:
            x, y = u.x, u.y
            for _ in range(u.t.range):
                if m.diag_blocked(x, y, dx, dy):
                    break
                x, y = x + dx, y + dy
                if not m.in_bounds(x, y):
                    break
                from game.gamemap import LAND
                if m.terrain(x, y) == LAND:
                    if (x, y) not in [(f.x, f.y) for f in game.forts]:
                        break
                    out.append((x, y))
                    break
                out.append((x, y))
        return out

    def dashed(self, surf, a, b, color=(180, 40, 40), width=2, dash=8):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 1:
            return
        n = int(L / dash)
        for i in range(0, n, 2):
            p = (a[0] + dx * i / n, a[1] + dy * i / n)
            q = (a[0] + dx * min(n, i + 1) / n, a[1] + dy * min(n, i + 1) / n)
            pygame.draw.line(surf, color, p, q, width)

    def draw_rulers(self, surf):
        cs = C * self.zoom
        if cs < 14:
            return
        f = font(max(10, min(15, int(cs * 0.4))))
        band = pygame.Surface((self.rect.w, 16), pygame.SRCALPHA)
        band.fill((250, 245, 232, 190))
        surf.blit(band, self.rect.topleft)
        band2 = pygame.Surface((26, self.rect.h), pygame.SRCALPHA)
        band2.fill((250, 245, 232, 190))
        surf.blit(band2, self.rect.topleft)
        step = 1 if cs >= 24 else 2
        for x in range(0, self.map.w, step):
            sx = self.cell_center(x, 0)[0]
            if self.rect.left + 26 < sx < self.rect.right:
                img = f.render(col_label(x), True, INK)
                surf.blit(img, img.get_rect(center=(sx, self.rect.top + 8)))
        for y in range(0, self.map.h, step):
            sy = self.cell_center(0, y)[1]
            if self.rect.top + 16 < sy < self.rect.bottom:
                img = f.render(str(y + 1), True, INK)
                surf.blit(img, img.get_rect(center=(self.rect.left + 13, sy)))
