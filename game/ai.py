"""Компьютерный противник. Эвристики: добивающие залпы, ремонт, гарнизоны фортов,
быстрые рейдеры на Королевский порт, остальные — к ближайшему врагу с учётом опасности клетки."""
from collections import deque

from .rules import Game, Ship, Fort, unit_ref, RuleError
from .data import DIRS, FORT_REPAIR_CREW
from .gamemap import LAND


class AI:
    def __init__(self, side):
        self.side = side
        self._turn = None
        self._phase = None
        self._fields = {}
        self._danger = {}
        self._failed = set()

    # ---------------------------------------------------------------- вспомогательное
    def _reset(self, g):
        self._turn = g.turn_no
        self._phase = "pre"
        self._fields = {}
        self._danger = {}
        self._failed = set()

    def _field(self, g, key, goals):
        """BFS-расстояние до набора клеток по воде (без учёта кораблей)."""
        if key in self._fields:
            return self._fields[key]
        m = g.map
        dist = {}
        q = deque()
        for c in goals:
            dist[c] = 0
            q.append(c)
        while q:
            x, y = q.popleft()
            d = dist[(x, y)]
            for dx, dy in DIRS:
                nx, ny = x + dx, y + dy
                if (nx, ny) in dist or not m.is_water(nx, ny) or (nx, ny) in m.reefs:
                    continue
                if m.diag_blocked(x, y, dx, dy):
                    continue
                fid = m.port_of(nx, ny)
                if fid is not None and g.forts[fid].owner != self.side and not g.forts[fid].destroyed:
                    continue
                if m.royal_side_at(nx, ny) == self.side:
                    continue
                dist[(nx, ny)] = d + 1
                q.append((nx, ny))
        self._fields[key] = dist
        return dist

    def _enemy_units(self, g):
        e = [s for s in g.ships if s.side != self.side and not s.sunk and not s.docked]
        e += [f for f in g.forts if f.owner != self.side and not f.destroyed]
        return e

    def danger(self, g, cell):
        if cell in self._danger:
            return self._danger[cell]
        x, y = cell
        tot = 0
        for u in self._enemy_units(g):
            ux, uy = u.pos
            dx, dy = x - ux, y - uy
            if not (dx == 0 or dy == 0 or abs(dx) == abs(dy)):
                continue
            if max(abs(dx), abs(dy)) > u.t.range:
                continue
            if isinstance(u, Ship) and g.on_enemy_royal(u):
                continue
            if g.map.los_clear(ux, uy, x, y):
                tot += u.t.shots
        self._danger[cell] = tot
        return tot

    def _shooters(self, g):
        us = [s for s in g.ships if s.side == self.side and g.shooter_ok(s)]
        us += [f for f in g.forts if g.shooter_ok(f)]
        return us

    # ---------------------------------------------------------------- стрельба
    def _kill_salvo(self, g):
        """Залп, способный сразу уничтожить цель (наибольшая ценность цели)."""
        shooters = self._shooters(g)
        if not shooters:
            return None
        best = None
        cand = {}
        for u in shooters:
            for t in g.targets_for(u):
                cand.setdefault(unit_ref(t), (t, []))[1].append(u)
        for ref, (t, us) in cand.items():
            need = t.t.hp - t.hits
            us = sorted(us, key=lambda u: -u.t.shots)
            pick, tot = [], 0
            for u in us:
                if tot >= need:
                    break
                pick.append(u)
                tot += u.t.shots
            if tot < need:
                continue
            if len(pick) == 1 and pick[0].t.shots > 1 and need > 1:
                pass  # залп из одного корабля — всё равно залп (все попадания разом)
            value = t.t.hp * (3 if isinstance(t, Fort) else 1) + (5 if isinstance(t, Ship) and g.on_enemy_royal(t) else 0)
            score = value - 0.3 * len(pick)
            if best is None or score > best[0]:
                best = (score, pick, t)
        if best:
            _, pick, t = best
            return {"t": "fire", "shooters": [unit_ref(u) for u in pick], "target": unit_ref(t),
                    "salvo": len(pick) > 1 or pick[0].t.shots > 1}
        return None

    def _single_shot(self, g):
        for u in sorted(self._shooters(g), key=lambda u: -u.t.shots):
            if isinstance(u, Ship) and g.repairing_in_port(u):
                continue   # не стреляет — иначе не починится
            ts = g.targets_for(u)
            if not ts:
                continue
            # приоритет: захватчики Королевского порта, затем самые повреждённые
            ts.sort(key=lambda t: (not (isinstance(t, Ship) and g.on_enemy_royal(t)),
                                   (t.t.hp - t.hits), isinstance(t, Fort)))
            return {"t": "fire", "shooters": [unit_ref(u)], "target": unit_ref(ts[0]), "salvo": False}
        return None

    # ---------------------------------------------------------------- ремонт
    def _repairs(self, g):
        for s in g.ships:
            if s.side != self.side or s.sunk or s.docked or s.crew is not None or s.hits == 0:
                continue
            # корабли чинятся сами, стоя в порту без хода и выстрела — см. _goal_for и _single_shot
        for f in g.forts:
            if f.repair or ("fort", f.id) in self._failed:
                continue
            mine = (f.owner == self.side and not f.destroyed and f.hits > 0)
            ruin = f.destroyed
            if not (mine or ruin):
                continue
            cells = {tuple(c) for c in g.map.forts[f.id]["port"]}
            occ = g.occupants_cells(cells)
            if ruin and any(s.side != self.side for s in occ):
                continue
            crew = [s for s in occ if s.side == self.side and s.crew is None and not s.docked]
            if len(crew) >= FORT_REPAIR_CREW:
                crew.sort(key=lambda s: (s.t.shots, -s.hits))
                self._failed.add(("fort", f.id))
                return {"t": "repair_fort", "fort": f.id, "ships": [s.id for s in crew[:FORT_REPAIR_CREW]]}
        return None

    # ---------------------------------------------------------------- движение
    def _roles(self, g):
        mine = [s for s in g.alive_ships(self.side) if not s.docked]
        garrison = set()
        for f in g.forts:
            if f.owner == self.side and not f.destroyed:
                cells = {tuple(c) for c in g.map.forts[f.id]["port"]}
                here = [s for s in mine if s.pos in cells]
                if here:
                    keep = (2 if f.line == 1 else 1) if g.turn_no < 100 else 0
                    here.sort(key=lambda s: (s.t.fresh, -s.t.shots))
                    garrison.update(s.id for s in here[:keep])
        free = [s for s in mine if s.id not in garrison]
        raiders = sorted([s for s in free if s.t.fresh >= 6], key=lambda s: (s.hits, -s.t.fresh))[:2 if g.turn_no < 120 else 6]
        rest = [s for s in free if s not in raiders]
        guards = sorted(rest, key=lambda s: (-s.t.shots * s.t.range, s.hits))[:2 if g.turn_no < 100 else 1]
        self._guards = {s.id for s in guards}
        return garrison, {s.id for s in raiders}

    def _firing_cells(self, g, tgt, rng):
        """Клетки, из которых можно стрелять по цели (по лучам, в пределах дальности, без суши между)."""
        out = []
        m = g.map
        for dx, dy in DIRS:
            x, y = tgt.x, tgt.y
            for k in range(1, rng + 1):
                if m.diag_blocked(x, y, dx, dy):
                    break
                x, y = x + dx, y + dy
                if not m.in_bounds(x, y) or m.terrain(x, y) == LAND:
                    break
                fid = m.port_of(x, y)
                if (x, y) in m.reefs or m.royal_side_at(x, y) == self.side:
                    continue
                if fid is not None and g.forts[fid].owner != self.side and not g.forts[fid].destroyed:
                    continue
                out.append((x, y))
        return out

    def _goal_for(self, g, s, garrison, raiders):
        enemy_royal = tuple(g.map.royal[1 - self.side]["cell"])
        if s.pos == enemy_royal:
            return None
        if g.repairing_in_port(s):
            return None    # стоит в порту и чинится
        if s.hits and (s.t.hp - s.hits) <= max(1, s.t.hp // 2):
            fid = g.nearest_own_port(self.side, s.x, s.y)   # чиниться можно в любом своём порту
            if fid is not None:
                return ("port%d" % fid, [tuple(c) for c in g.map.forts[fid]["port"]], "retreat")
        own_royal = tuple(g.map.royal[self.side]["cell"])
        intruders = [e for e in g.ships if e.side != self.side and not e.sunk and not e.docked
                     and max(abs(e.x - own_royal[0]), abs(e.y - own_royal[1])) <= 4]
        if intruders and max(abs(s.x - own_royal[0]), abs(s.y - own_royal[1])) <= 25:
            e = intruders[0]
            goals = [(e.x + dx, e.y + dy) for dx, dy in DIRS if g.map.is_water(e.x + dx, e.y + dy)] or [e.pos]
            return ("intr%d" % e.id, goals, "attack")
        if s.id in garrison:
            return None
        if s.id in getattr(self, "_guards", ()):
            goals = [(own_royal[0] + dx, own_royal[1] + dy) for dx in range(-2, 3) for dy in range(-2, 3)
                     if (dx or dy) and g.map.is_water(own_royal[0] + dx, own_royal[1] + dy)]
            return ("guard", goals, "attack")
        if s.id in raiders:
            return ("royal", [enemy_royal], "raid")
        # ближайший враг
        best, bd = None, 10 ** 9
        for u in self._enemy_units(g):
            d = max(abs(u.x - s.x), abs(u.y - s.y)) * (1.4 if isinstance(u, Fort) else 1.0)
            if d < bd:
                best, bd = u, d
        if best is None:
            return ("royal", [enemy_royal], "raid")
        goals = self._firing_cells(g, best, s.t.range)
        if not goals:
            goals = [(best.x + dx, best.y + dy) for dx, dy in DIRS if g.map.is_water(best.x + dx, best.y + dy)] or [best.pos]
        return ("%s/%d" % (unit_ref(best), s.t.range), goals, "attack")

    def _best_move(self, g):
        garrison, raiders = self._roles(g)
        best = None
        for s in g.ships:
            if s.side != self.side or ("mv", s.id) in self._failed:
                continue
            opts = g.move_options(s.id)
            if not opts:
                continue
            goal = self._goal_for(g, s, garrison, raiders)
            if goal is None:
                continue
            key, goals, mode = goal
            field = self._field(g, key, goals)
            cur = field.get(s.pos, 999)
            frag = 1.0 + 2.0 * s.hits / s.t.hp
            def score(c):
                d = field.get(c, 999)
                sc = -d * 1.0
                dg = self.danger(g, c)
                if mode == "retreat":
                    sc -= dg * 0.8 * frag
                elif mode == "raid":
                    sc -= dg * 0.35
                else:
                    sc -= dg * 0.25 * frag
                return sc
            here = score(s.pos)
            for c, kind in opts.items():
                sc = score(c)
                gain = sc - here
                if gain > 0.2 and (best is None or gain > best[0]):
                    best = (gain, s.id, c)
        if best:
            self._failed.add(("mv", best[1]))
            return {"t": "move", "ship": best[1], "to": list(best[2])}
        return None

    # ---------------------------------------------------------------- главный цикл
    def next_action(self, g: Game):
        if g.winner is not None or g.current != self.side:
            return None
        if self._turn != g.turn_no:
            self._reset(g)
        if self._phase == "pre":
            a = self._repairs(g) or self._kill_salvo(g)
            if a:
                return a
            self._phase = "move"
            if g.wind is None:
                return {"t": "spin_wind", "movers": None}
        if self._phase == "move":
            self._danger = {}
            a = self._best_move(g)
            if a:
                return a
            self._phase = "post"
        if self._phase == "post":
            a = self._repairs(g) or self._kill_salvo(g) or self._single_shot(g)
            if a:
                return a
            self._phase = "done"
        return {"t": "end_turn"}

    def play_turn(self, g: Game, limit=400):
        """Сыграть весь ход (для тестов и симуляций). Возвращает список событий."""
        out = []
        for _ in range(limit):
            if g.current != self.side or g.winner is not None:
                break
            a = self.next_action(g)
            if a is None:
                break
            try:
                out += g.apply(a, self.side)
            except RuleError:
                if a["t"] == "end_turn":
                    break
                continue
            if a["t"] == "end_turn":
                break
        return out
