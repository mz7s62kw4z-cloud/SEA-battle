"""Случайный генератор карт: острова, побережья, рифы, по 6 портов с фортами и Королевский порт у каждой стороны."""
import random

import numpy as np

from .gamemap import GameMap, SUB, SEA

# Жёлтые (сторона 0) — на западе, зелёные (сторона 1) — на востоке.
# (доля ширины, доля высоты) для стороны 0; сторона 1 — зеркально
LAYOUT = {
    "royal": [(0.05, 0.50)],
    2: [(0.16, 0.16), (0.20, 0.50), (0.16, 0.84)],
    1: [(0.33, 0.27), (0.36, 0.57), (0.33, 0.82)],
}


def _blob(mask, cx, cy, radius, rng, lobes=5):
    """Метабол из нескольких кругов в подсеточных координатах (мягкие «акварельные» берега)."""
    H, W = mask.shape
    pts = [(cx, cy, radius)]
    for _ in range(lobes):
        a = rng.uniform(0, 6.283)
        d = rng.uniform(0.3, 0.9) * radius
        pts.append((cx + np.cos(a) * d, cy + np.sin(a) * d * rng.uniform(0.6, 1.2), radius * rng.uniform(0.35, 0.7)))
    R = int(radius * 2.2) + 2
    x0, x1 = max(0, int(cx - R)), min(W, int(cx + R))
    y0, y1 = max(0, int(cy - R)), min(H, int(cy + R))
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
    field = np.zeros_like(xx)
    for px, py, r in pts:
        field += (r * r) / ((xx - px) ** 2 + (yy - py) ** 2 + 0.5)
    # лёгкий шум, чтобы берег был «рукотворным»
    field *= 1 + (np.random.default_rng(rng.randrange(1 << 30)).random(field.shape) - 0.5) * 0.25
    mask[y0:y1, x0:x1] |= (field >= 1.6)


def generate(w=50, h=50, seed=None, reef_density=1 / 220, island_density=1 / 230):
    seed = random.randrange(1 << 30) if seed is None else seed
    for attempt in range(40):
        m = _try(w, h, seed + attempt * 7919, reef_density, island_density)
        if m is not None and not m.validate():
            m.name = f"random-{w}x{h}-{seed}"
            return m
    raise RuntimeError("не удалось сгенерировать карту")


def _try(w, h, seed, reef_density, island_density):
    rng = random.Random(seed)
    mask = np.zeros((h * SUB, w * SUB), dtype=bool)
    gm = GameMap(w, h)
    protected = []      # клетки, которые должны остаться водой
    forced_land = []    # клетки, которые должны быть сушей

    def jit(v, amp):
        return v + rng.uniform(-amp, amp)

    for side in (0, 1):
        rear = -1 if side == 0 else 1
        # Королевский порт
        fx, fy = LAYOUT["royal"][0]
        fx, fy = jit(fx, 0.01), jit(fy, 0.06)
        rx = int(round(fx * (w - 1))) if side == 0 else int(round((1 - fx) * (w - 1)))
        ry = int(round(fy * (h - 1)))
        rx = max(2, min(w - 3, rx))
        lx = rx + rear
        _blob(mask, (lx + 0.5 + rear * 1.2) * SUB, (ry + 0.5) * SUB, rng.uniform(1.8, 2.6) * SUB, rng)
        gm.royal[side] = {"cell": (rx, ry), "land": (lx, ry)}
        protected += [(rx, ry), (rx - rear, ry), (rx - rear, ry - 1), (rx - rear, ry + 1)]
        forced_land.append((lx, ry))
        # форты
        for line in (2, 1):
            for (fx, fy) in LAYOUT[line]:
                fx, fy = jit(fx, 0.025), jit(fy, 0.04)
                # форт стоит в центре гавани 3×3: позади него — коса, связывающая с берегом,
                # вокруг — 6–8 клеток воды порта
                fcx = int(round(fx * (w - 1))) if side == 0 else int(round((1 - fx) * (w - 1)))
                fcy = int(round(fy * (h - 1)))
                fcx = max(3, min(w - 4, fcx))
                fcy = max(2, min(h - 3, fcy))
                land_n = []
                kind = rng.random()
                if kind < 0.7:                        # коса от берега к форту
                    land_n.append((fcx + rear, fcy))
                    if kind < 0.3:                    # иногда берег захватывает и угол гавани
                        land_n.append((fcx + rear, fcy + rng.choice((-1, 1))))
                    _blob(mask, (fcx + 0.5 + rear * 2.6) * SUB, (fcy + 0.5) * SUB + rng.uniform(-2, 2),
                          rng.uniform(1.5, 2.3) * SUB, rng)
                else:                                 # гавань у самого берега, форт на молу посреди неё
                    _blob(mask, (fcx + 0.5 + rear * 3.4) * SUB, (fcy + 0.5) * SUB + rng.uniform(-2, 2),
                          rng.uniform(1.9, 2.5) * SUB, rng)
                port = [(fcx + dx, fcy + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                        if (dx or dy) and (fcx + dx, fcy + dy) not in land_n]
                gm.forts.append({"id": len(gm.forts), "side": side, "line": line,
                                 "cell": (fcx, fcy), "port": port})
                ring = [(fcx + dx, fcy + dy) for dy in (-2, -1, 0, 1, 2) for dx in (-2, -1, 0, 1, 2)
                        if max(abs(dx), abs(dy)) == 2 and dx * rear <= 0]
                protected += port + ring
                forced_land += [(fcx, fcy)] + land_n

    # дополнительные острова
    prot_arr = np.zeros((h, w), dtype=bool)
    for x, y in protected:
        if 0 <= x < w and 0 <= y < h:
            prot_arr[y, x] = True
    n_isl = max(4, int(w * h * island_density))
    tries = 0
    placed = 0
    while placed < n_isl and tries < n_isl * 20:
        tries += 1
        cx, cy = rng.uniform(2, w - 2), rng.uniform(2, h - 2)
        r = rng.uniform(1.0, 4.2)
        x0, x1 = max(0, int(cx - r - 3)), min(w, int(cx + r + 3))
        y0, y1 = max(0, int(cy - r - 3)), min(h, int(cy + r + 3))
        if prot_arr[y0:y1, x0:x1].any():
            continue
        _blob(mask, cx * SUB, cy * SUB, r * SUB, rng, lobes=rng.randint(3, 8))
        placed += 1

    # гарантии: порты — чистая вода, форты и косы — суша
    forced = set(forced_land)
    protected = [c for c in protected if c not in forced]
    for x, y in protected:
        if 0 <= x < w and 0 <= y < h:
            mask[y * SUB:(y + 1) * SUB, x * SUB:(x + 1) * SUB] = False
    for x, y in forced_land:
        mask[y * SUB:(y + 1) * SUB, x * SUB:(x + 1) * SUB] = True

    gm.land = bytearray(mask.astype(np.uint8).tobytes())
    gm.invalidate()

    # рифы — редкие отдельные клетки
    n_reef = max(3, int(w * h * reef_density))
    prot = set(protected)
    for f in gm.forts:
        for (x, y) in f["port"]:
            for dx in range(-3, 4):
                for dy in range(-3, 4):
                    prot.add((x + dx, y + dy))
    for r in gm.royal.values():
        x, y = r["cell"]
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                prot.add((x + dx, y + dy))
    tries = 0
    while len(gm.reefs) < n_reef and tries < 5000:
        tries += 1
        x, y = rng.randrange(1, w - 1), rng.randrange(1, h - 1)
        if (x, y) in prot or gm.terrain(x, y) != SEA:
            continue
        if any((x + dx, y + dy) in gm.reefs for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2)):
            continue
        gm.reefs.add((x, y))
    return gm
