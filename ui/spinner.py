"""Вертушка: 8 секторов × 3 цвета (свежий ветер / штиль / буря), две зелёные дуги «попадание»."""
import math

import pygame

from game.data import HIT_ARC_DEG
from . import art
from .widgets import font, INK

BLUE = (96, 140, 196)
WHITE = (246, 244, 236)
RED = (204, 72, 60)
GREEN = (96, 160, 92)


def _pt(cx, cy, r, deg):
    a = math.radians(deg - 90)
    return (cx + math.cos(a) * r, cy + math.sin(a) * r)


class Spinner:
    def __init__(self, center, radius):
        self.center = center
        self.R = radius
        self.angle = 30.0
        self.anim = None
        self.armed = False       # ждёт щелчка
        self.result = ""
        self._dial = None
        self.t = 0.0

    def set_geometry(self, center, radius):
        if (center, radius) != (self.center, self.R):
            self.center, self.R = center, radius
            self._dial = None

    def _build(self):
        from .i18n import tr
        R = self.R
        K = 3
        S = (2 * R + 40) * K
        s = pygame.Surface((S, S), pygame.SRCALPHA)
        cx = cy = S / 2
        r_out = R * K
        r_rim = r_out * 0.93          # полоса с зелёными дугами «попадание» — самый край
        r_lab = r_out * 0.78          # кольцо с названиями направлений
        r_in = r_lab                  # цветные доли
        # основание — деревянный брусок
        base = pygame.Rect(0, 0, r_out * 2.12, r_out * 2.12)
        base.center = (cx, cy)
        pygame.draw.rect(s, (52, 48, 46), base, border_radius=int(14 * K))
        # обод: зелёные дуги «попадание»
        pygame.draw.circle(s, (238, 226, 196), (cx, cy), r_out)
        for c in (0, 180):
            pts = [(cx, cy)] + [_pt(cx, cy, r_out, c + d) for d in range(-HIT_ARC_DEG // 2, HIT_ARC_DEG // 2 + 1, 2)]
            pygame.draw.polygon(s, GREEN, pts)
        pygame.draw.circle(s, (238, 226, 196), (cx, cy), r_rim)
        pygame.draw.circle(s, (120, 105, 90), (cx, cy), r_rim, max(1, K // 2))
        # 24 цветных доли: в каждом направлении — синяя (ветер), белая (штиль), красная (буря)
        cols = (BLUE, (236, 232, 220), RED)
        for i in range(24):
            a0 = -22.5 + i * 15
            pts = [(cx, cy)] + [_pt(cx, cy, r_in, a0 + d) for d in range(0, 16, 1)]
            col = cols[i % 3]
            if (i // 3) % 2:                       # соседние направления чуть различаются по тону
                col = tuple(int(c * 0.86) for c in col)
            pygame.draw.polygon(s, col, pts)
        # тонкие границы между цветами
        for i in range(24):
            if i % 3:
                pygame.draw.line(s, (120, 110, 100), (cx, cy), _pt(cx, cy, r_in, -22.5 + i * 15), max(1, K // 2))
        # жирные границы направлений (через весь круг, до обода)
        for i in range(8):
            a = -22.5 + i * 45
            pygame.draw.line(s, (24, 20, 18), (cx, cy), _pt(cx, cy, r_out, a), int(K * 3.6))
            # засечка на основании
            pygame.draw.line(s, (230, 220, 200), _pt(cx, cy, r_out * 1.01, a), _pt(cx, cy, r_out * 1.06, a), int(K * 1.5))
        pygame.draw.circle(s, INK, (cx, cy), r_in, K)
        pygame.draw.circle(s, INK, (cx, cy), r_out, K * 2)
        # подписи направлений — по краю вертушки, в кольце над своим сектором
        d = tr("dir")
        f = font(max(8, int(R * 0.12)) * K, "serif", True)
        for i in range(8):
            p = _pt(cx, cy, (r_lab + r_rim) / 2, i * 45)
            img = f.render(d[i], True, (30, 26, 24))
            s.blit(img, img.get_rect(center=p))
        # центр
        pygame.draw.circle(s, (236, 232, 220), (cx, cy), r_in * 0.2)
        pygame.draw.circle(s, INK, (cx, cy), r_in * 0.2, K)
        # легенда в углах основания (если вертушка крупная)
        if R >= 90:
            lf = font(max(8, int(R * 0.085)) * K, "serif")
            items = [(BLUE, tr("fresh"), base.topleft, 1, 1), ((236, 232, 220), tr("calm"), base.topright, -1, 1),
                     (RED, tr("storm"), base.bottomleft, 1, -1), (GREEN, tr("hit_short"), base.bottomright, -1, -1)]
            for col, lab, (bx, by), sx, sy in items:
                q = K * 7
                x0 = bx + sx * K * 6 - (q if sx < 0 else 0)
                y0 = by + sy * K * 6 - (q if sy < 0 else 0)
                pygame.draw.rect(s, col, (x0, y0, q, q))
                pygame.draw.rect(s, (230, 220, 200), (x0, y0, q, q), K // 2 + 1)
                img = lf.render(lab.split()[0], True, (236, 226, 206))
                ty = y0 + q + K * 2 if sy > 0 else y0 - img.get_height() - K * 2
                tx = x0 if sx > 0 else x0 + q - img.get_width()
                s.blit(img, (tx, ty))
        self._dial = pygame.transform.smoothscale(s, (S // K, S // K))

    def relabel(self):
        self._dial = None

    def spin_to(self, target, duration=1.6, on_done=None, turns=3):
        start = self.angle
        delta = (target - start) % 360
        end = start + 360 * turns + delta
        self.anim = [start, end, 0.0, duration, on_done]
        self.armed = False

    @property
    def busy(self):
        return self.anim is not None

    def update(self, dt):
        self.t += dt
        if self.anim:
            a = self.anim
            a[2] += dt
            u = min(1.0, a[2] / a[3])
            e = 1 - (1 - u) ** 3
            self.angle = (a[0] + (a[1] - a[0]) * e) % 360
            if u >= 1:
                cb = a[4]
                self.angle = a[1] % 360
                self.anim = None
                if cb:
                    cb()

    def hit(self, pos):
        return math.hypot(pos[0] - self.center[0], pos[1] - self.center[1]) <= self.R * 1.05

    def draw(self, surf):
        if self._dial is None:
            self._build()
        cx, cy = self.center
        surf.blit(self._dial, self._dial.get_rect(center=self.center))
        if self.armed:
            k = 0.5 + 0.5 * math.sin(self.t * 5)
            pygame.draw.circle(surf, (240, 200, 60), self.center, int(self.R * 1.08), max(2, int(3 + 3 * k)))
        # стрелка: деревянная, указатель — острый конец
        R = self.R * 0.9
        a = self.angle
        tip = _pt(cx, cy, R, a)
        tail = _pt(cx, cy, R * 0.55, a + 180)
        w = self.R * 0.09
        nx, ny = _pt(0, 0, w, a + 90)
        body = [(tail[0] + nx, tail[1] + ny), (tail[0] - nx, tail[1] - ny),
                (_pt(cx, cy, R * 0.75, a)[0] - nx, _pt(cx, cy, R * 0.75, a)[1] - ny), tip,
                (_pt(cx, cy, R * 0.75, a)[0] + nx, _pt(cx, cy, R * 0.75, a)[1] + ny)]
        shadow = [(x + 3, y + 4) for x, y in body]
        pygame.draw.polygon(surf, (0, 0, 0, 60), shadow)
        pygame.draw.polygon(surf, (196, 150, 96), body)
        pygame.draw.polygon(surf, (110, 76, 44), body, 2)
        pygame.draw.circle(surf, (210, 210, 214), (cx, cy), int(self.R * 0.1))
        pygame.draw.circle(surf, INK, (cx, cy), int(self.R * 0.1), 2)
        pygame.draw.circle(surf, INK, (cx, cy), int(self.R * 0.03))
