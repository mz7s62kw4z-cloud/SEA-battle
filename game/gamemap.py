"""Карта: клетки, суша (с подсеточной точностью для красивых берегов), рифы, форты, порты."""
import base64
import json
import zlib

from .data import SHIPS_PER_CELL, PORT_CAPACITY

SUB = 4  # разрешение маски суши внутри клетки (4×4)

SEA, HALF, LAND = 0, 1, 2


class GameMap:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.land = bytearray(w * SUB * h * SUB)
        self.reefs = set()
        self.forts = []      # dict(id, side, line, cell, port=[cells])
        self.royal = {}      # side -> dict(cell, land)
        self.name = ""
        self._terrain = None
        self._port_of = None

    # ---------- маска ----------
    def sub_get(self, sx, sy):
        if 0 <= sx < self.w * SUB and 0 <= sy < self.h * SUB:
            return self.land[sy * self.w * SUB + sx]
        return 0

    def sub_set(self, sx, sy, v):
        if 0 <= sx < self.w * SUB and 0 <= sy < self.h * SUB:
            self.land[sy * self.w * SUB + sx] = v
            self._terrain = None

    def fill_cell(self, x, y, v):
        for j in range(SUB):
            for i in range(SUB):
                self.sub_set(x * SUB + i, y * SUB + j, v)

    def invalidate(self):
        self._terrain = None
        self._port_of = None

    # ---------- клетки ----------
    def land_fraction(self, x, y):
        s = 0
        for j in range(SUB):
            row = (y * SUB + j) * self.w * SUB + x * SUB
            s += sum(self.land[row:row + SUB])
        return s / (SUB * SUB)

    def _build(self):
        t = bytearray(self.w * self.h)
        for y in range(self.h):
            for x in range(self.w):
                f = self.land_fraction(x, y)
                # «Если морем занята половина или большая часть клеточки — может стоять один корабль.
                #  Если меньше половины — клетка считается сушей» (стр. 6)
                t[y * self.w + x] = SEA if f == 0 else (HALF if f <= 0.5 else LAND)
        for f in self.forts:
            x, y = f["cell"]
            t[y * self.w + x] = LAND
        for r in self.royal.values():
            x, y = r["land"]
            t[y * self.w + x] = LAND
        self._terrain = t

    def terrain(self, x, y):
        if self._terrain is None:
            self._build()
        if not self.in_bounds(x, y):
            return LAND
        return self._terrain[y * self.w + x]

    def in_bounds(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h

    def is_reef(self, x, y):
        return (x, y) in self.reefs

    def is_water(self, x, y):
        return self.in_bounds(x, y) and self.terrain(x, y) != LAND

    def capacity(self, x, y):
        tt = self.terrain(x, y)
        if tt == LAND or (x, y) in self.reefs:
            return 0
        return SHIPS_PER_CELL if tt == SEA else 1

    def diag_blocked(self, x, y, dx, dy):
        """Нельзя «срезать» угол между двумя клетками суши по диагонали."""
        if dx and dy:
            return not self.is_water(x + dx, y) and not self.is_water(x, y + dy)
        return False

    def los_clear(self, x0, y0, x1, y1):
        """Линия огня по одному из 8 лучей; суша между стреляющим и целью перекрывает выстрел."""
        dx, dy = x1 - x0, y1 - y0
        n = max(abs(dx), abs(dy))
        if n == 0:
            return True
        if not (dx == 0 or dy == 0 or abs(dx) == abs(dy)):
            return False
        sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
        cx, cy = x0, y0
        for _ in range(n - 1):
            if self.diag_blocked(cx, cy, sx, sy):
                return False
            cx, cy = cx + sx, cy + sy
            if self.terrain(cx, cy) == LAND:
                return False
        return not self.diag_blocked(cx, cy, sx, sy)

    # ---------- порты ----------
    def port_of(self, x, y):
        """id форта, которому принадлежит клетка порта, или None."""
        if self._port_of is None:
            self._port_of = {}
            for f in self.forts:
                for c in f["port"]:
                    self._port_of[tuple(c)] = f["id"]
        return self._port_of.get((x, y))

    def royal_side_at(self, x, y):
        for side, r in self.royal.items():
            if tuple(r["cell"]) == (x, y):
                return side
        return None

    def fort(self, fid):
        return self.forts[fid]

    # ---------- проверка ----------
    def validate(self):
        """Список ошибок (пустой — карта пригодна для игры)."""
        errs = []
        for side in (0, 1):
            for line in (1, 2):
                n = sum(1 for f in self.forts if f["side"] == side and f["line"] == line)
                if n != 3:
                    errs.append(("err_forts", {"side": side, "line": line, "n": n}))
            if side not in self.royal:
                errs.append(("err_royal", {"side": side}))
        for f in self.forts:
            fx, fy = f["cell"]
            if not (6 <= len(f["port"]) <= 8) or any(max(abs(c[0] - fx), abs(c[1] - fy)) != 1 for c in f["port"]):
                errs.append(("err_port_cells", {"fort": f["id"], "n": len(f["port"])}))
            cap = sum(self.capacity(*c) for c in f["port"])
            if cap < PORT_CAPACITY:
                errs.append(("err_port_cap", {"fort": f["id"], "cap": cap}))
        if errs:
            return errs
        # связность: все порты и королевские гавани достижимы друг из друга по воде
        from collections import deque
        targets = [tuple(c) for f in self.forts for c in f["port"]] + [tuple(r["cell"]) for r in self.royal.values()]
        start = targets[0]
        seen = {start}
        q = deque([start])
        while q:
            x, y = q.popleft()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if (dx or dy) and (nx, ny) not in seen and self.is_water(nx, ny) \
                            and (nx, ny) not in self.reefs and not self.diag_blocked(x, y, dx, dy):
                        seen.add((nx, ny))
                        q.append((nx, ny))
        if any(t not in seen for t in targets):
            errs.append(("err_connect", {}))
        return errs

    # ---------- сериализация ----------
    def to_dict(self):
        return {
            "name": self.name, "w": self.w, "h": self.h, "sub": SUB,
            "land": base64.b64encode(zlib.compress(bytes(self.land), 9)).decode(),
            "reefs": sorted(list(r) for r in self.reefs),
            "forts": [dict(f, cell=list(f["cell"]), port=[list(c) for c in f["port"]]) for f in self.forts],
            "royal": {str(k): {"cell": list(v["cell"]), "land": list(v["land"])} for k, v in self.royal.items()},
        }

    @classmethod
    def from_dict(cls, d):
        m = cls(d["w"], d["h"])
        m.name = d.get("name", "")
        m.land = bytearray(zlib.decompress(base64.b64decode(d["land"])))
        m.reefs = {tuple(r) for r in d["reefs"]}
        m.forts = [dict(f, cell=tuple(f["cell"]), port=[tuple(c) for c in f["port"]]) for f in d["forts"]]
        m.royal = {int(k): {"cell": tuple(v["cell"]), "land": tuple(v["land"])} for k, v in d["royal"].items()}
        return m

    def save(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh))
