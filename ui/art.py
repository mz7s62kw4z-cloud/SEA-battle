"""Процедурная «акварельная» графика: карта, корабли, форты, флаги. Всё рисуется кодом — без картинок."""
import math
import random

import numpy as np
import pygame

from game.gamemap import SUB, LAND, HALF
from game.data import TYPES

PAPER = (244, 238, 222)
INK = (72, 58, 46)
GRID_SEA = (104, 152, 190)
SIDE_COL = {0: (232, 188, 52), 1: (86, 150, 78)}
SIDE_COL_DARK = {0: (170, 128, 20), 1: (44, 100, 44)}
NEUTRAL = (200, 200, 200)

# Цвета сторон: по умолчанию жёлтые и зелёные (как в книге); в игре с компьютером человек — красный, ИИ — синий
YELLOW, YELLOW_D = (232, 188, 52), (170, 128, 20)
GREEN, GREEN_D = (86, 150, 78), (44, 100, 44)
RED, RED_D = (204, 58, 46), (140, 30, 24)
BLUE, BLUE_D = (58, 108, 196), (30, 64, 140)


def set_side_colors(c0, d0, c1, d1):
    """Сменить цвета сторон (палубы, флаги, плашки). Кэш спрайтов кораблей сбрасывается."""
    if SIDE_COL == {0: c0, 1: c1}:
        return
    SIDE_COL.update({0: c0, 1: c1})
    SIDE_COL_DARK.update({0: d0, 1: d1})
    _sprite_cache.clear()


def default_side_colors():
    set_side_colors(YELLOW, YELLOW_D, GREEN, GREEN_D)



# ------------------------------------------------------------------ утилиты
def _upscale(arr, W, H):
    """Плавное увеличение 2D-массива 0..1 до W×H через pygame.smoothscale."""
    a = np.clip(arr * 255, 0, 255).astype(np.uint8)
    rgb = np.repeat(a.T[:, :, None], 3, axis=2)
    s = pygame.surfarray.make_surface(rgb)
    s = pygame.transform.smoothscale(s, (W, H))
    return pygame.surfarray.pixels_red(s).T.astype(np.float32) / 255.0


def _box_blur(a, r):
    if r <= 0:
        return a
    k = 2 * r + 1
    p = np.pad(a, r, mode="edge")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    out = (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)
    return out.astype(np.float32)


def _noise(rng, W, H, cells):
    """Низкочастотный шум («пятна» акварели)."""
    sw, sh = max(2, int(W / cells)), max(2, int(H / cells))
    return _upscale(rng.random((sh, sw)).astype(np.float32), W, H)


def _mix(a, b, t):
    t = t[..., None]
    return a * (1 - t) + b * t


# ------------------------------------------------------------------ карта
def render_map(gmap, C=32, fast=False, seed=7):
    """Статичный слой карты (без флагов, кораблей и разрушений)."""
    W, H = gmap.w * C, gmap.h * C
    rng = np.random.default_rng(seed)
    sub = np.frombuffer(bytes(gmap.land), dtype=np.uint8).reshape(gmap.h * SUB, gmap.w * SUB).astype(np.float32)
    L = _upscale(_box_blur(sub, 1) if not fast else sub, W, H)

    if fast:
        land = L > 0.5
        img = np.empty((H, W, 3), np.float32)
        img[:] = (205, 228, 236)
        img[land] = (178, 192, 128)
        edge = np.abs(L - 0.5) < 0.08
        img[edge] = INK
    else:
        n1 = _noise(rng, W, H, C * 3)
        n2 = _noise(rng, W, H, C * 1.2)
        n3 = _noise(rng, W, H, C * 5)
        grain = rng.integers(-5, 6, (H, W)).astype(np.float32)
        Lp = L + (n2 - 0.5) * 0.22
        land = Lp > 0.5
        # бумага
        paper = np.empty((H, W, 3), np.float32)
        paper[:] = PAPER
        paper *= (1 + (n3 - 0.5) * 0.06)[..., None]
        # море
        sea_a = np.array((188, 219, 230), np.float32)
        sea_b = np.array((216, 235, 238), np.float32)
        sea = _mix(sea_a, sea_b, np.clip(n1 * 1.4 - 0.2, 0, 1))
        coast = _upscale(_box_blur(sub, 6), W, H)
        sea = _mix(sea, np.array((150, 196, 218), np.float32), np.clip(coast * 1.2, 0, 0.45))  # «затёки» у берега
        alpha = np.clip(0.78 + (n3 - 0.5) * 0.4, 0.55, 0.95)[..., None]
        img = paper * (1 - alpha) + sea * alpha
        # суша
        inland = _upscale(_box_blur(sub, 5), W, H)
        green = np.array((150, 178, 108), np.float32)
        ochre = np.array((206, 186, 126), np.float32)
        brown = np.array((156, 116, 82), np.float32)
        sand = np.array((228, 210, 164), np.float32)
        lc = _mix(green, ochre, np.clip(n1 * 1.3 - 0.15, 0, 1))
        mount = np.clip((inland - 0.8) * 3 + (n2 - 0.5) * 0.8, 0, 0.85)
        lc = _mix(lc, brown, mount)
        beach = np.clip(1 - (Lp - 0.5) / 0.08, 0, 1)
        lc = _mix(lc, sand, beach * 0.7)
        rim = np.clip(1 - (Lp - 0.5) / 0.05, 0, 1)
        lc *= (1 - rim * 0.18)[..., None]
        img = np.where(land[..., None], lc, img)
        ink = np.clip(1 - np.abs(Lp - 0.5) / 0.03, 0, 1) * 0.85
        img = _mix(img, np.array(INK, np.float32), ink)
        img += grain[..., None]

    # порты — более тёмная вода
    port = np.zeros((gmap.h, gmap.w), np.float32)
    for f in gmap.forts:
        for x, y in f["port"]:
            port[y, x] = 1
    if port.any():
        pm = np.kron(port, np.ones((C, C), np.float32))
        if not fast:
            pm = pm * np.clip(0.75 + (n1 - 0.5) * 0.6, 0.5, 1)
        pm = np.where(land, 0, pm) * 0.42
        img = _mix(img, np.array((112, 160, 200), np.float32), pm)

    surf = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).transpose(1, 0, 2))

    # сетка
    grid = pygame.Surface((W, H), pygame.SRCALPHA)
    for x in range(gmap.w + 1):
        pygame.draw.line(grid, (*GRID_SEA, 120), (x * C, 0), (x * C, H), 1)
    for y in range(gmap.h + 1):
        pygame.draw.line(grid, (*GRID_SEA, 120), (0, y * C), (W, y * C), 1)
    if not fast:
        # на суше сетка почти не видна
        a = pygame.surfarray.pixels_alpha(grid)
        a[land.T] = (a[land.T] * 0.25).astype(np.uint8)
        del a
    surf.blit(grid, (0, 0))

    prng = random.Random(seed)
    # рифы
    for (x, y) in gmap.reefs:
        r = pygame.Rect(x * C + 1, y * C + 1, max(2, C - 2), max(2, C - 2))
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        s.fill((200, 62, 50, 205))
        for _ in range(6):
            pygame.draw.circle(s, (170, 40, 34, 70), (prng.randrange(r.w), prng.randrange(r.h)), prng.randrange(1, max(2, C // 3)))
        surf.blit(s, r)
        pygame.draw.rect(surf, (140, 40, 30), r, 1)

    if not fast:
        # штриховка гор
        sub_mask = sub
        for _ in range(int(gmap.w * gmap.h * 1.2)):
            sx, sy = prng.random() * gmap.w, prng.random() * gmap.h
            ix, iy = int(sx * SUB), int(sy * SUB)
            if sub_mask[min(iy, sub_mask.shape[0] - 1), min(ix, sub_mask.shape[1] - 1)] < 1:
                continue
            # только глубоко внутри суши
            ok = True
            for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
                jx, jy = ix + dx, iy + dy
                if not (0 <= jx < sub_mask.shape[1] and 0 <= jy < sub_mask.shape[0]) or sub_mask[jy, jx] < 1:
                    ok = False
            if not ok:
                continue
            px, py = sx * C, sy * C
            h = prng.uniform(0.25, 0.5) * C
            col = (110, 82, 58)
            pygame.draw.aaline(surf, col, (px - h * 0.6, py + h * 0.3), (px, py - h * 0.5))
            pygame.draw.aaline(surf, col, (px, py - h * 0.5), (px + h * 0.6, py + h * 0.3))
            for k in range(3):
                t = (k + 1) / 4
                pygame.draw.aaline(surf, (130, 100, 70), (px + h * 0.6 * t, py - h * 0.5 + h * 0.8 * t),
                                   (px + h * 0.6 * t - h * 0.15, py - h * 0.5 + h * 0.8 * t + h * 0.25))
        # домики у фортов и Королевских портов
        for f in gmap.forts:
            _houses(surf, gmap, f["cell"], C, prng, 3)
        for r in gmap.royal.values():
            _houses(surf, gmap, r["land"], C, prng, 4)
    # гавани: граница отмечена бакенами, форт стоит на каменном основании
    for f in gmap.forts:
        cells = {tuple(c) for c in f["port"]}
        fx, fy = f["cell"]
        pygame.draw.rect(surf, (168, 158, 142), (fx * C + 2, fy * C + 2, C - 4, C - 4), border_radius=max(2, C // 6))
        pygame.draw.rect(surf, INK, (fx * C + 2, fy * C + 2, C - 4, C - 4), 1, border_radius=max(2, C // 6))
        for (x, y) in cells:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n in cells or n == (fx, fy) or gmap.terrain(*n) == LAND:
                    continue
                # бакены вдоль внешней кромки гавани
                ex = x * C + (C if dx == 1 else 0)
                ey = y * C + (C if dy == 1 else 0)
                for k in range(3):
                    u = (k + 0.5) / 3
                    bx = ex if dx else x * C + u * C
                    by = ey if dy else y * C + u * C
                    r = max(1.5, C * 0.07)
                    pygame.draw.circle(surf, (200, 60, 46) if k % 2 == 0 else (250, 248, 240), (bx, by), r)
                    pygame.draw.circle(surf, INK, (bx, by), r, 1)
    # Королевский причал: двойная золотая рамка на воде
    for side, r in gmap.royal.items():
        x, y = r["cell"]
        rr = pygame.Rect(x * C + 2, y * C + 2, C - 4, C - 4)
        pygame.draw.rect(surf, (214, 170, 50), rr, max(2, C // 12), border_radius=4)
        pygame.draw.rect(surf, SIDE_COL_DARK[side], rr.inflate(-C // 4, -C // 4), 1, border_radius=3)
    return surf


def _houses(surf, gmap, cell, C, prng, n):
    cx, cy = cell
    spots = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if (dx or dy) and gmap.terrain(cx + dx, cy + dy) == LAND and gmap.in_bounds(cx + dx, cy + dy):
                spots.append((cx + dx, cy + dy))
    prng.shuffle(spots)
    for (x, y) in spots[:n]:
        for _ in range(prng.randint(1, 3)):
            hx = x * C + prng.uniform(0.15, 0.7) * C
            hy = y * C + prng.uniform(0.3, 0.75) * C
            w, h = C * 0.26, C * 0.2
            pygame.draw.rect(surf, (245, 240, 230), (hx, hy, w, h))
            pygame.draw.rect(surf, INK, (hx, hy, w, h), 1)
            pygame.draw.polygon(surf, (196, 64, 46), [(hx - 2, hy), (hx + w / 2, hy - h * 0.8), (hx + w + 2, hy)])
            pygame.draw.polygon(surf, INK, [(hx - 2, hy), (hx + w / 2, hy - h * 0.8), (hx + w + 2, hy)], 1)


# ------------------------------------------------------------------ корабли
_SCALE = {"line100": 1.0, "line60": 0.95, "frigate": 0.9, "galleon": 0.9, "brig": 0.8, "corvette": 0.85,
          "sfrigate": 0.92, "ironclad": 0.85, "steamer": 0.82, "galley": 0.82, "tender": 0.7, "monitor": 0.78}
_sprite_cache = {}


def ship_sprite(tkey, side, size):
    """Корабль «в профиль», как в книге. size — высота спрайта в пикселях."""
    key = (tkey, side, int(size))
    if key in _sprite_cache:
        return _sprite_cache[key]
    K = 3
    S = int(size) * K
    W = int(S * 1.25)
    s = pygame.Surface((W, S), pygame.SRCALPHA)
    t = TYPES[tkey]
    sc = _SCALE[tkey]
    hull_l = W * 0.82 * sc
    x0 = (W - hull_l) / 2
    wl = S * 0.80               # ватерлиния
    hull_h = S * (0.12 if tkey in ("monitor", "galley") else 0.17) * (0.8 + 0.2 * sc)
    deck_y = wl - hull_h
    lw = max(1, K)
    # корпус
    stern_up = hull_h * (1.2 if tkey == "galleon" else 0.35)
    hull = [(x0, deck_y - stern_up), (x0 + hull_l * 0.12, deck_y - stern_up), (x0 + hull_l * 0.15, deck_y),
            (x0 + hull_l * 0.95, deck_y), (x0 + hull_l * 1.05, deck_y - hull_h * 0.4),
            (x0 + hull_l * 0.9, wl), (x0 + hull_l * 0.08, wl)]
    hull_col = (40, 40, 44) if tkey in ("ironclad", "monitor") else (92, 58, 38)
    pygame.draw.polygon(s, hull_col, hull)
    # палуба цветом флотилии
    pygame.draw.rect(s, SIDE_COL[side], (x0 + hull_l * 0.15, deck_y - lw * 1.5, hull_l * 0.8, lw * 3.2))
    # деки с пушечными портами (белые полосы с чёрными квадратиками)
    decks = {"line100": 3, "line60": 2, "frigate": 1, "galleon": 1, "sfrigate": 1, "corvette": 1, "brig": 1,
             "ironclad": 1, "steamer": 0, "tender": 0, "galley": 0, "monitor": 0}[tkey]
    for d in range(decks):
        yy = deck_y + hull_h * (0.18 + d * 0.27)
        pygame.draw.rect(s, (240, 236, 224), (x0 + hull_l * 0.18, yy, hull_l * 0.72, hull_h * 0.16))
        n = 9 if hull_l > 0 else 0
        for i in range(n):
            px = x0 + hull_l * (0.21 + i * 0.075)
            pygame.draw.rect(s, (20, 20, 20), (px, yy + hull_h * 0.03, hull_l * 0.03, hull_h * 0.1))
    pygame.draw.polygon(s, INK, hull, lw)
    # мачты и паруса
    mast_top = S * 0.08
    if t.masts:
        xs = {1: [0.5], 2: [0.36, 0.66], 3: [0.28, 0.52, 0.76]}[t.masts]
        for i, fx in enumerate(xs):
            mx = x0 + hull_l * fx
            h_m = (deck_y - mast_top) * (0.86 if i != len(xs) // 2 else 1.0)
            top = deck_y - h_m
            pygame.draw.line(s, (120, 90, 60), (mx, deck_y), (mx, top), lw)
            if tkey in ("galley", "tender") or (tkey == "galleon" and i == 0):
                # косой (латинский) парус
                pts = [(mx, top + h_m * 0.05), (mx + hull_l * 0.25, deck_y - h_m * 0.15), (mx - hull_l * 0.08, deck_y - h_m * 0.1)]
                pygame.draw.polygon(s, (250, 248, 240), pts)
                pygame.draw.polygon(s, INK, pts, lw)
            else:
                tiers = 3 if h_m > S * 0.45 else 2
                sw = hull_l * (0.22 if t.masts == 3 else 0.28)
                for k in range(tiers):
                    yt = top + h_m * (0.06 + k * 0.28)
                    hh = h_m * 0.25
                    ww = sw * (0.65 + 0.35 * (k + 1) / tiers)
                    pts = [(mx - ww * 0.42, yt), (mx + ww * 0.42, yt), (mx + ww * 0.5, yt + hh), (mx - ww * 0.5, yt + hh)]
                    pygame.draw.polygon(s, (250, 248, 240), pts)
                    pygame.draw.line(s, (200, 214, 226), (mx - ww * 0.3, yt + hh * 0.6), (mx + ww * 0.3, yt + hh * 0.6), lw)
                    pygame.draw.polygon(s, INK, pts, lw)
            if i == len(xs) // 2:
                # флаг на грот-мачте
                # крупный флаг флотилии на грот-мачте (виден и при малом масштабе)
                fl = [(mx, top - S * 0.02), (mx + S * 0.30, top + S * 0.02), (mx + S * 0.24, top + S * 0.075),
                      (mx + S * 0.30, top + S * 0.13), (mx, top + S * 0.15)]
                pygame.draw.polygon(s, SIDE_COL[side], fl)
                pygame.draw.polygon(s, INK, fl, lw)
        # бушприт и кливер
        bx = x0 + hull_l * 1.0
        pygame.draw.line(s, (120, 90, 60), (bx, deck_y - hull_h * 0.3), (bx + hull_l * 0.14, deck_y - hull_h * 0.9), lw)
        if tkey not in ("galley",):
            mx = x0 + hull_l * xs[-1]
            jib = [(mx + 2, deck_y - (deck_y - mast_top) * 0.75), (bx + hull_l * 0.13, deck_y - hull_h * 0.85), (mx + 2, deck_y - hull_h * 0.6)]
            pygame.draw.polygon(s, (250, 248, 240), jib)
            pygame.draw.polygon(s, INK, jib, lw)
    if t.steam:
        fx = x0 + hull_l * (0.55 if t.masts != 3 else 0.62)
        fw, fh = hull_l * 0.06, S * (0.22 if tkey != "monitor" else 0.12)
        pygame.draw.rect(s, (30, 30, 30), (fx - fw / 2, deck_y - fh, fw, fh))
        pygame.draw.circle(s, (120, 120, 120, 120), (fx + fw, deck_y - fh - fw), fw)
    if tkey == "steamer":
        cx, cy = x0 + hull_l * 0.5, deck_y + hull_h * 0.15
        r = hull_h * 1.0
        pygame.draw.circle(s, (70, 50, 36), (cx, cy), r)
        pygame.draw.circle(s, INK, (cx, cy), r, lw)
        for a in range(0, 180, 30):
            ra = math.radians(a)
            pygame.draw.line(s, INK, (cx - math.cos(ra) * r, cy - math.sin(ra) * r), (cx + math.cos(ra) * r, cy + math.sin(ra) * r), lw)
    if tkey == "monitor":
        tx, tw, th = x0 + hull_l * 0.45, hull_l * 0.2, S * 0.1
        pygame.draw.rect(s, (55, 55, 60), (tx, deck_y - th, tw, th), border_radius=int(th * 0.4))
        pygame.draw.rect(s, INK, (tx, deck_y - th, tw, th), lw, border_radius=int(th * 0.4))
        pygame.draw.line(s, (20, 20, 20), (tx + tw, deck_y - th * 0.5), (tx + tw + hull_l * 0.12, deck_y - th * 0.5), lw * 2)
        mx = x0 + hull_l * 0.2
        pygame.draw.line(s, (120, 90, 60), (mx, deck_y), (mx, deck_y - S * 0.40), lw)
        fl = [(mx, deck_y - S * 0.40), (mx + S * 0.28, deck_y - S * 0.36), (mx + S * 0.22, deck_y - S * 0.32),
              (mx + S * 0.28, deck_y - S * 0.28), (mx, deck_y - S * 0.26)]
        pygame.draw.polygon(s, SIDE_COL[side], fl)
        pygame.draw.polygon(s, INK, fl, lw)
    if t.oars and tkey == "galley":
        for i in range(8):
            ox = x0 + hull_l * (0.2 + i * 0.09)
            pygame.draw.line(s, (110, 80, 50), (ox, deck_y + hull_h * 0.4), (ox - hull_l * 0.05, wl + hull_h * 0.6), lw)
    # волна у ватерлинии
    pygame.draw.arc(s, (90, 130, 170), (x0 - hull_l * 0.05, wl - hull_h * 0.2, hull_l * 1.1, hull_h * 0.8), math.pi * 1.05, math.pi * 1.95, lw)
    if side == 1:
        s = pygame.transform.flip(s, True, False)
    out = pygame.transform.smoothscale(s, (W // K, S // K))
    _sprite_cache[key] = out
    return out


# ------------------------------------------------------------------ форты и флаги
def fort_icon(C, line, destroyed=False):
    """Форт I линии — звёздчатая крепость с донжоном; форт II линии — круглый редут с башней."""
    K = 3
    S = C * K
    s = pygame.Surface((S, S), pygame.SRCALPHA)
    cx, cy = S / 2, S * 0.56
    lw = max(1, S // 48)
    rng = random.Random(line * 7 + 1)
    if line == 1:
        R = S * 0.47
        pts = []
        for i in range(10):                       # пятилучевая звезда бастионов
            a = -math.pi / 2 + math.pi / 5 * i
            rr = R if i % 2 == 0 else R * 0.58
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.82))
        wall, court = (56, 52, 50), (196, 176, 128)
    else:
        R = S * 0.36
        pts = []
        for i in range(24):                       # круглая стена с зубцами
            a = math.pi * 2 * i / 24
            rr = R * (1.0 if i % 2 == 0 else 0.9)
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.85))
        wall, court = (150, 140, 124), (214, 200, 160)
    if destroyed:
        pts = [(x + rng.uniform(-S * 0.04, S * 0.04), y + rng.uniform(-S * 0.03, S * 0.05)) for x, y in pts]
        pygame.draw.polygon(s, (118, 108, 98), pts)
        pygame.draw.polygon(s, INK, pts, lw)
        for _ in range(9):
            pygame.draw.circle(s, (80, 74, 70), (cx + rng.uniform(-R, R) * 0.6, cy + rng.uniform(-R, R) * 0.4), rng.uniform(S * 0.02, S * 0.06))
        for _ in range(4):
            pygame.draw.circle(s, (60, 60, 60, 140), (cx + rng.uniform(-R, R) * 0.4, cy - rng.uniform(R * 0.3, R)), rng.uniform(S * 0.06, S * 0.12))
        return pygame.transform.smoothscale(s, (C, C))
    pygame.draw.polygon(s, wall, pts)
    inner = [(cx + (x - cx) * 0.68, cy + (y - cy) * 0.68) for x, y in pts]
    pygame.draw.polygon(s, court, inner)
    pygame.draw.polygon(s, INK, pts, lw)
    pygame.draw.polygon(s, INK, inner, max(1, lw // 2))
    if line == 1:
        # квадратный донжон с красной пирамидальной крышей
        tw = R * 0.5
        body = pygame.Rect(cx - tw / 2, cy - tw * 0.7, tw, tw * 0.9)
        pygame.draw.rect(s, (226, 218, 200), body)
        pygame.draw.rect(s, INK, body, lw)
        roof = [(body.left - tw * 0.1, body.top), (cx, body.top - tw * 0.7), (body.right + tw * 0.1, body.top)]
        pygame.draw.polygon(s, (190, 60, 44), roof)
        pygame.draw.polygon(s, INK, roof, lw)
        pygame.draw.rect(s, (40, 36, 34), (cx - tw * 0.12, body.bottom - tw * 0.35, tw * 0.24, tw * 0.35))
        for i in range(5):                        # пушки на бастионах
            a = -math.pi / 2 + math.pi * 2 / 5 * i
            px, py = cx + math.cos(a) * R * 0.78, cy + math.sin(a) * R * 0.78 * 0.82
            pygame.draw.circle(s, (20, 20, 20), (px, py), S * 0.025)
    else:
        # круглая башня с синей конусной крышей
        tr_ = R * 0.38
        pygame.draw.rect(s, (236, 230, 214), (cx - tr_, cy - tr_ * 1.6, tr_ * 2, tr_ * 1.8))
        pygame.draw.ellipse(s, (236, 230, 214), (cx - tr_, cy - tr_ * 0.2 - tr_ * 0.4, tr_ * 2, tr_ * 0.8))
        pygame.draw.lines(s, INK, False, [(cx - tr_, cy - tr_ * 1.6), (cx - tr_, cy + tr_ * 0.2)], lw)
        pygame.draw.lines(s, INK, False, [(cx + tr_, cy - tr_ * 1.6), (cx + tr_, cy + tr_ * 0.2)], lw)
        cone = [(cx - tr_ * 1.2, cy - tr_ * 1.6), (cx, cy - tr_ * 3.1), (cx + tr_ * 1.2, cy - tr_ * 1.6)]
        pygame.draw.polygon(s, (70, 110, 170), cone)
        pygame.draw.polygon(s, INK, cone, lw)
        pygame.draw.rect(s, (40, 36, 34), (cx - tr_ * 0.25, cy - tr_ * 0.9, tr_ * 0.5, tr_ * 0.6))
    return pygame.transform.smoothscale(s, (C, C))


def royal_icon(C):
    """Королевский дворец: белые стены, синие крыши, две башни с золотыми куполами."""
    K = 3
    S = C * K
    s = pygame.Surface((S, S), pygame.SRCALPHA)
    lw = max(1, S // 48)
    gold, white, blue = (232, 190, 60), (248, 244, 234), (70, 104, 168)
    base = pygame.Rect(S * 0.12, S * 0.5, S * 0.76, S * 0.36)
    pygame.draw.rect(s, (170, 160, 140), base.inflate(S * 0.06, S * 0.04).move(0, S * 0.03))   # цоколь
    pygame.draw.rect(s, white, base)
    pygame.draw.rect(s, INK, base, lw)
    roof = [(base.left - S * 0.03, base.top), (base.left + S * 0.1, base.top - S * 0.12),
            (base.right - S * 0.1, base.top - S * 0.12), (base.right + S * 0.03, base.top)]
    pygame.draw.polygon(s, blue, roof)
    pygame.draw.polygon(s, INK, roof, lw)
    for fx in (0.13, 0.87):                      # башни с куполами
        tx = S * fx
        t = pygame.Rect(tx - S * 0.08, S * 0.3, S * 0.16, S * 0.56)
        pygame.draw.rect(s, white, t)
        pygame.draw.rect(s, INK, t, lw)
        pygame.draw.ellipse(s, gold, (tx - S * 0.1, S * 0.17, S * 0.2, S * 0.2))
        pygame.draw.ellipse(s, INK, (tx - S * 0.1, S * 0.17, S * 0.2, S * 0.2), lw)
        pygame.draw.line(s, INK, (tx, S * 0.17), (tx, S * 0.09), lw)
        pygame.draw.circle(s, gold, (tx, S * 0.08), S * 0.025)
    # центральный купол и ворота
    pygame.draw.ellipse(s, gold, (S * 0.38, S * 0.3, S * 0.24, S * 0.18))
    pygame.draw.ellipse(s, INK, (S * 0.38, S * 0.3, S * 0.24, S * 0.18), lw)
    gate = pygame.Rect(S * 0.44, S * 0.66, S * 0.12, S * 0.2)
    pygame.draw.rect(s, (90, 60, 40), gate, border_top_left_radius=int(S * 0.06), border_top_right_radius=int(S * 0.06))
    for wx in (0.27, 0.36, 0.64, 0.73):
        pygame.draw.rect(s, (110, 150, 200), (S * wx - S * 0.025, S * 0.6, S * 0.05, S * 0.08))
    return pygame.transform.smoothscale(s, (C, C))


def draw_flag(surf, x, y, C, side, t=0.0, crown=False):
    """Флагшток с развевающимся флагом. (x, y) — основание."""
    h = C * 1.05
    pygame.draw.line(surf, (60, 50, 40), (x, y), (x, y - h), max(1, int(C / 16)))
    col = SIDE_COL.get(side, NEUTRAL)
    fw, fh = C * 0.55, C * 0.34
    pts_top, pts_bot = [], []
    for i in range(7):
        u = i / 6
        wave = math.sin(t * 4 + u * 5) * fh * 0.12 * u
        pts_top.append((x + u * fw, y - h + wave))
        pts_bot.append((x + u * fw * 0.95, y - h + fh + wave))
    poly = pts_top + pts_bot[::-1]
    # ласточкин хвост как на книжных флагах
    tip = ((pts_top[-1][0] + pts_bot[-1][0]) / 2 - fw * 0.15, (pts_top[-1][1] + pts_bot[-1][1]) / 2)
    poly = pts_top + [tip] + pts_bot[::-1]
    pygame.draw.polygon(surf, col, poly)
    pygame.draw.polygon(surf, INK, poly, 1)
    if crown:
        cx, cy = x + fw * 0.38, y - h + fh * 0.5
        k = fh * 0.32
        cp = [(cx - k, cy + k * 0.6), (cx - k, cy - k * 0.4), (cx - k * 0.5, cy), (cx, cy - k * 0.7),
              (cx + k * 0.5, cy), (cx + k, cy - k * 0.4), (cx + k, cy + k * 0.6)]
        pygame.draw.polygon(surf, (250, 245, 230), cp)
        pygame.draw.polygon(surf, INK, cp, 1)


def paper_surface(W, H, seed=3):
    """Фон «бумага» для меню и панелей."""
    rng = np.random.default_rng(seed)
    n = _noise(rng, W, H, 90)
    img = np.empty((H, W, 3), np.float32)
    img[:] = PAPER
    img *= (1 + (n - 0.5) * 0.08)[..., None]
    img += rng.integers(-4, 5, (H, W))[..., None]
    return pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).transpose(1, 0, 2))


def wash(W, H, color, seed=5, strength=0.25):
    """Акварельное пятно-подложка (SRCALPHA) для кнопок и плашек."""
    rng = np.random.default_rng(seed)
    n = _noise(rng, W, H, max(8, min(W, H) / 2))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ex = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy))
    edge = np.clip(ex / 4.0, 0, 1)
    a = np.clip((0.75 + (n - 0.5) * strength * 2) * edge, 0, 1) * 255
    rgb = np.empty((H, W, 3), np.float32)
    rgb[:] = color
    rgb *= (1 - (n - 0.5) * 0.15)[..., None]
    rim = (edge < 1) & (edge > 0)
    rgb[rim] *= 0.85
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.surfarray.blit_array(s, np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2))
    al = pygame.surfarray.pixels_alpha(s)
    al[:] = a.T.astype(np.uint8)
    del al
    return s
