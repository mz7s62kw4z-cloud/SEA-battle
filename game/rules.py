"""Движок правил «Морской баталии». Чистая логика без графики: используется и клиентом, и сервером.

Все случайные события (вертушка) разыгрываются здесь, через self.rng, и записываются в события,
поэтому сервер может быть единственным источником истины, а клиенты — только проигрывать анимацию.
"""
import random

from .data import (DIRS, FRESH, CALM, STORM, TYPES, SHIP_TYPES, FORT_TYPES, START_LAYOUT, SHIP_NAMES,
                   PORT_CAPACITY, ROYAL_HOLD_TURNS, FORT_REPAIR_CREW, FORT_REPAIR_PER_TURN,
                   fresh_distance, spin_to_wind, spin_is_hit)
from .gamemap import GameMap, LAND


class RuleError(Exception):
    """Недопустимое действие. args[0] — ключ сообщения для перевода."""

    def __init__(self, key, **params):
        super().__init__(key)
        self.key = key
        self.params = params


class Ship:
    __slots__ = ("id", "side", "type", "name", "x", "y", "hits", "docked", "dock_port", "repair_left",
                 "repair_port", "crew", "moved", "shot", "sunk")

    def __init__(self, id, side, type, name, x, y):
        self.id, self.side, self.type, self.name, self.x, self.y = id, side, type, name, x, y
        self.hits = 0
        self.docked = False
        self.dock_port = None
        self.repair_left = 0
        self.repair_port = None
        self.crew = None
        self.moved = False
        self.shot = False
        self.sunk = False

    @property
    def t(self):
        return TYPES[self.type]

    @property
    def pos(self):
        return (self.x, self.y)

    def to_dict(self):
        return {k: getattr(self, k) for k in self.__slots__}

    @classmethod
    def from_dict(cls, d):
        s = cls(d["id"], d["side"], d["type"], d["name"], d["x"], d["y"])
        for k in cls.__slots__:
            setattr(s, k, d[k])
        return s


class Fort:
    __slots__ = ("id", "owner", "line", "x", "y", "hits", "destroyed", "shot", "repair")

    def __init__(self, id, owner, line, x, y):
        self.id, self.owner, self.line, self.x, self.y = id, owner, line, x, y
        self.hits = 0
        self.destroyed = False
        self.shot = False
        self.repair = None   # {"side": s, "ships": [ids]}

    @property
    def t(self):
        return FORT_TYPES[self.line]

    @property
    def pos(self):
        return (self.x, self.y)

    def to_dict(self):
        return {k: getattr(self, k) for k in self.__slots__}

    @classmethod
    def from_dict(cls, d):
        f = cls(d["id"], d["owner"], d["line"], d["x"], d["y"])
        for k in cls.__slots__:
            setattr(f, k, d[k])
        return f


def unit_ref(u):
    return ("s:%d" if isinstance(u, Ship) else "f:%d") % u.id


class Game:
    def __init__(self, gmap: GameMap, seed=None, first=None, names=None, british_side=None):
        self.british_side = british_side   # сторона, чьи корабли носят британские имена (флот ИИ)
        self.map = gmap
        self.rng = random.Random(seed)
        self.ships = []
        self.forts = [Fort(f["id"], f["side"], f["line"], *f["cell"]) for f in gmap.forts]
        self.current = 0
        self.turn_no = 0
        self.wind = None          # {"dir", "strength", "angle"}
        self.movers = None        # множество id кораблей, объявленных к ходу
        self.royal_hold = {0: 0, 1: 0}
        self.winner = None
        self.win_reason = None
        self.names = names or ["", ""]
        if gmap.forts:
            self._setup(first)

    # ------------------------------------------------------------------ расстановка
    def _setup(self, first):
        """«Начало игры» (стр. 20): карточки кораблей тасуются и раскладываются по портам."""
        names = list(SHIP_NAMES)
        self.rng.shuffle(names)
        ni = 0
        brit = None
        if self.british_side is not None:
            from .data import BRITISH_NAMES, BRITISH_NAMES_RU
            brng = random.Random(self.rng.getrandbits(32))
            brit = {k: brng.sample(v, len(v)) for k, v in BRITISH_NAMES.items()}
        for side in (0, 1):
            deck = [t.key for t in SHIP_TYPES for _ in range(t.count)]
            self.rng.shuffle(deck)
            slots = []
            for line in (1, 2):
                forts = [f for f in self.map.forts if f["side"] == side and f["line"] == line]
                for f, n in zip(forts, START_LAYOUT[line]):
                    slots.append((f, n))
            k = 0
            for f, n in slots:
                cells = [tuple(c) for c in f["port"]]
                for i in range(n):
                    x, y = cells[i % len(cells)] if len(cells) >= n else cells[(i // 2) % len(cells)]
                    if brit is not None and side == self.british_side:
                        en = brit[deck[k]].pop()
                        nm = (BRITISH_NAMES_RU.get(en, en), "HMS " + en)
                    else:
                        nm = names[ni % len(names)]
                        ni += 1
                    self.ships.append(Ship(len(self.ships), side, deck[k], list(nm), x, y))
                    k += 1
        self.current = self.rng.randint(0, 1) if first is None else first
        self.turn_no = 1

    # ------------------------------------------------------------------ сериализация
    def state_dict(self):
        return {
            "ships": [s.to_dict() for s in self.ships],
            "forts": [f.to_dict() for f in self.forts],
            "current": self.current, "turn_no": self.turn_no,
            "wind": self.wind, "movers": sorted(self.movers) if self.movers is not None else None,
            "royal_hold": {str(k): v for k, v in self.royal_hold.items()},
            "winner": self.winner, "win_reason": self.win_reason, "names": self.names,
        }

    def load_state(self, d):
        self.ships = [Ship.from_dict(s) for s in d["ships"]]
        self.forts = [Fort.from_dict(f) for f in d["forts"]]
        self.current, self.turn_no = d["current"], d["turn_no"]
        self.wind = d["wind"]
        self.movers = set(d["movers"]) if d["movers"] is not None else None
        self.royal_hold = {int(k): v for k, v in d["royal_hold"].items()}
        self.winner, self.win_reason = d["winner"], d["win_reason"]
        self.names = d.get("names", ["", ""])

    @classmethod
    def from_state(cls, gmap, d):
        g = cls.__new__(cls)
        g.map = gmap
        g.rng = random.Random()
        g.load_state(d)
        return g

    # ------------------------------------------------------------------ запросы
    def alive_ships(self, side=None):
        return [s for s in self.ships if not s.sunk and (side is None or s.side == side)]

    def occupants(self, x, y):
        return [s for s in self.ships if not s.sunk and not s.docked and s.x == x and s.y == y]

    def occupancy_map(self):
        occ = {}
        for s in self.ships:
            if not s.sunk and not s.docked:
                occ[(s.x, s.y)] = occ.get((s.x, s.y), 0) + 1
        return occ

    def fort_alive(self, fid):
        return not self.forts[fid].destroyed

    def port_ship_count(self, fid, occ_list=None):
        cells = {tuple(c) for c in self.map.forts[fid]["port"]}
        return sum(1 for s in self.ships if not s.sunk and not s.docked and (s.x, s.y) in cells)

    def own_port_at(self, side, x, y):
        """id своего действующего порта в клетке или None."""
        fid = self.map.port_of(x, y)
        if fid is not None and self.forts[fid].owner == side and not self.forts[fid].destroyed:
            return fid
        return None

    def sheltered(self, s):
        """Корабль в гавани (порт с целым фортом или королевская клетка) — буря его не сносит."""
        fid = self.map.port_of(s.x, s.y)
        if fid is not None and not self.forts[fid].destroyed:
            return True
        return self.map.royal_side_at(s.x, s.y) is not None

    def on_enemy_royal(self, s):
        r = self.map.royal_side_at(s.x, s.y)
        return r is not None and r != s.side

    def can_enter(self, side, x, y, occ, final):
        """Может ли корабль стороны side зайти (final=True) или пройти через клетку."""
        m = self.map
        if not m.in_bounds(x, y) or m.terrain(x, y) == LAND or (x, y) in m.reefs:
            return False
        r = m.royal_side_at(x, y)
        if r == side:                       # «Свои корабли не могут вставать на клетку Королевского порта»
            return False
        fid = m.port_of(x, y)
        if fid is not None:
            f = self.forts[fid]
            if not f.destroyed and f.owner != side:  # «если артиллерия форта не разбита — входить в порт нельзя»
                return False
        n = occ.get((x, y), 0)
        if final:
            if n >= m.capacity(x, y):
                return False
            if fid is not None and not self.forts[fid].destroyed and self.port_ship_count(fid) >= PORT_CAPACITY:
                return False
            return True
        return n < 2                        # через клетку с одним кораблём проходить можно

    def nearest_own_port(self, side, x, y):
        best, bd = None, 10 ** 9
        for f in self.forts:
            if f.owner == side and not f.destroyed:
                for c in self.map.forts[f.id]["port"]:
                    d = max(abs(c[0] - x), abs(c[1] - y))
                    if d < bd:
                        best, bd = f.id, d
        return best

    def ship_can_move(self, s):
        if s.sunk or s.docked or s.crew is not None or s.moved or s.side != self.current:
            return False
        if s.shot and self.map.port_of(s.x, s.y) is not None:
            return False  # выстрелив в порту, корабль уходит с клетки только в следующий ход
        return True

    def move_options(self, sid):
        """{(x, y): 'wind'|'port'} — куда корабль может пойти прямо сейчас."""
        s = self.ships[sid]
        res = {}
        if not self.ship_can_move(s) or self.winner is not None:
            return res
        occ = self.occupancy_map()
        occ[s.pos] -= 1
        # перестановка внутри своего порта — без вертушки
        fid = self.own_port_at(s.side, s.x, s.y)
        if fid is not None:
            for c in self.map.forts[fid]["port"]:
                c = tuple(c)
                if c != s.pos and occ.get(c, 0) < self.map.capacity(*c):
                    res[c] = "port"
        if self.wind is None or self.wind["strength"] == STORM:
            return res
        if self.movers is not None and s.id not in self.movers:
            return res
        t = s.t
        for d, (dx, dy) in enumerate(DIRS):
            if self.wind["strength"] == FRESH:
                n = fresh_distance(t, d, self.wind["dir"])
            else:
                n = t.calm
            x, y = s.x, s.y
            for _ in range(n):
                if self.map.diag_blocked(x, y, dx, dy):
                    break
                x, y = x + dx, y + dy
                if not self.can_enter(s.side, x, y, occ, final=False):
                    break
                if self.can_enter(s.side, x, y, occ, final=True):
                    res.setdefault((x, y), "wind")
        return res

    def shooter_ok(self, u):
        if isinstance(u, Ship):
            return (not u.sunk and not u.docked and u.crew is None and not u.shot and u.side == self.current
                    and not self.on_enemy_royal(u))
        return u.owner == self.current and not u.destroyed and not u.shot

    def target_ok(self, side, tgt):
        if isinstance(tgt, Ship):
            return not tgt.sunk and not tgt.docked and tgt.side != side
        return not tgt.destroyed and tgt.owner != side

    def unit_side(self, u):
        return u.side if isinstance(u, Ship) else u.owner

    def in_range(self, u, tgt):
        x0, y0 = u.pos
        x1, y1 = tgt.pos
        dx, dy = x1 - x0, y1 - y0
        if not (dx == 0 or dy == 0 or abs(dx) == abs(dy)):
            return False
        if max(abs(dx), abs(dy)) > u.t.range:
            return False
        return self.map.los_clear(x0, y0, x1, y1)

    def targets_for(self, u):
        side = self.unit_side(u)
        out = []
        for s in self.ships:
            if self.target_ok(side, s) and self.in_range(u, s):
                out.append(s)
        for f in self.forts:
            if self.target_ok(side, f) and self.in_range(u, f):
                out.append(f)
        return out

    def unit(self, ref):
        k, i = ref.split(":")
        return self.ships[int(i)] if k == "s" else self.forts[int(i)]

    # ------------------------------------------------------------------ действия
    def apply(self, action, side):
        """Применить действие игрока side. Возвращает список событий. Бросает RuleError."""
        if self.winner is not None:
            raise RuleError("err_game_over")
        t = action.get("t")
        if t == "surrender":
            return self._win(1 - side, "surrender")
        if side != self.current:
            raise RuleError("err_not_your_turn")
        h = getattr(self, "_a_" + str(t), None)
        if h is None:
            raise RuleError("err_bad_action")
        ev = h(action)
        ev += self._check_end()
        return ev

    def _a_spin_wind(self, a):
        if self.wind is not None:
            raise RuleError("err_wind_spun")
        movers = a.get("movers")
        if movers is not None:
            movers = {int(i) for i in movers}
            for i in movers:
                if not (0 <= i < len(self.ships)) or self.ships[i].side != self.current:
                    raise RuleError("err_bad_ship")
        angle = self.rng.uniform(0, 360)
        d, strength = spin_to_wind(angle)
        self.wind = {"dir": d, "strength": strength, "angle": angle}
        self.movers = movers
        ev = [{"e": "wind", "angle": angle, "dir": d, "strength": strength, "side": self.current}]
        if strength == STORM:
            ev += self._storm(d)
        return ev

    def _storm(self, d):
        """«Буря» сносит весь флот ходящего игрока (кроме стоящих в гаванях) по направлению стрелки."""
        dx, dy = DIRS[d]
        fleet = [s for s in self.ships if s.side == self.current and not s.sunk and not s.docked
                 and s.crew is None and not self.sheltered(s)]
        fleet.sort(key=lambda s: -(s.x * dx + s.y * dy))   # сначала передние по ветру
        ev = []
        for s in fleet:
            occ = self.occupancy_map()
            occ[s.pos] -= 1
            path = [s.pos]
            x, y = s.x, s.y
            result = "drift"
            for _ in range(s.t.storm):
                if self.map.diag_blocked(x, y, dx, dy):
                    result = "shore"
                    break
                nx, ny = x + dx, y + dy
                if not self.map.in_bounds(nx, ny):
                    result = "edge"       # край карты — просто остановился
                    break
                if self.map.terrain(nx, ny) == LAND:
                    result = "shore"      # буря ударила о берег: одна пробоина, дальше стоит на якоре
                    break
                if (nx, ny) in self.map.reefs:
                    x, y = nx, ny
                    path.append((x, y))
                    result = "reef"       # разбился о рифы
                    break
                if not self.can_enter(s.side, nx, ny, occ, final=True):
                    result = "blocked"    # остановился перед занятой клеткой
                    break
                x, y = nx, ny
                path.append((x, y))
            s.x, s.y = x, y
            s.moved = True
            ev.append({"e": "drift", "ship": s.id, "path": [list(p) for p in path], "result": result})
            if result == "reef":
                ev += self._sink(s, "reef")
            elif result == "shore":
                ev.append({"e": "shore_hit", "ship": s.id})
                ev += self._damage(s, 1)
        return ev

    def _a_move(self, a):
        sid = int(a["ship"])
        if not (0 <= sid < len(self.ships)):
            raise RuleError("err_bad_ship")
        s = self.ships[sid]
        if s.side != self.current:
            raise RuleError("err_bad_ship")
        to = tuple(a["to"])
        opts = self.move_options(sid)
        if to not in opts:
            if self.wind is None and self.own_port_at(s.side, s.x, s.y) is None:
                raise RuleError("err_spin_first")
            raise RuleError("err_cant_move_there")
        frm = s.pos
        s.x, s.y = to
        s.moved = True
        return [{"e": "move", "ship": sid, "from": list(frm), "to": list(to), "kind": opts[to]}] + self._royal_update()

    def _a_fire(self, a):
        shooters = [self.unit(r) for r in a["shooters"]]
        tgt = self.unit(a["target"])
        salvo = bool(a.get("salvo")) or len(shooters) > 1
        if not shooters:
            raise RuleError("err_no_shooters")
        if len({unit_ref(u) for u in shooters}) != len(shooters):
            raise RuleError("err_no_shooters")
        for u in shooters:
            if not self.shooter_ok(u):
                raise RuleError("err_cant_shoot")
            if not self.target_ok(self.current, tgt):
                raise RuleError("err_bad_target")
            if not self.in_range(u, tgt):
                raise RuleError("err_out_of_range")
        ev = []
        if salvo:
            total = sum(u.t.shots for u in shooters)
            angle = self.rng.uniform(0, 360)
            hit = spin_is_hit(angle)
            for u in shooters:
                u.shot = True
            ev.append({"e": "shot", "shooters": [unit_ref(u) for u in shooters], "target": unit_ref(tgt),
                       "angle": angle, "hit": hit, "holes": total if hit else 0, "salvo": True})
            if hit:
                ev += self._damage(tgt, total)
        else:
            u = shooters[0]
            u.shot = True
            for _ in range(u.t.shots):
                angle = self.rng.uniform(0, 360)
                hit = spin_is_hit(angle)
                ev.append({"e": "shot", "shooters": [unit_ref(u)], "target": unit_ref(tgt),
                           "angle": angle, "hit": hit, "holes": 1 if hit else 0, "salvo": False})
                if hit:
                    ev += self._damage(tgt, 1)
                    if (isinstance(tgt, Ship) and tgt.sunk) or (isinstance(tgt, Fort) and tgt.destroyed):
                        break
        return ev

    def _damage(self, tgt, n):
        tgt.hits += n
        if isinstance(tgt, Ship):
            if tgt.hits >= tgt.t.hp:
                return self._sink(tgt, "shot")
            if tgt.repair_port is None:
                tgt.repair_port = self.nearest_own_port(tgt.side, tgt.x, tgt.y)
            return []
        if tgt.hits >= tgt.t.hp:
            return self._destroy_fort(tgt)
        return []

    def _sink(self, s, why):
        s.sunk = True
        ev = [{"e": "sunk", "ship": s.id, "why": why}]
        if s.crew is not None:
            ev += self._cancel_fort_repair(self.forts[s.crew])
        ev += self._royal_update()
        return ev

    def _destroy_fort(self, f):
        f.destroyed = True
        f.hits = f.t.hp
        ev = [{"e": "fort_destroyed", "fort": f.id, "owner": f.owner}]
        if f.repair:
            ev += self._cancel_fort_repair(f)
        for s in self.ships:
            if not s.sunk and s.docked and s.dock_port == f.id:   # чинившиеся в доке гибнут вместе с фортом
                ev += self._sink(s, "fort")
            if s.repair_port == f.id:
                s.repair_port = None
        return ev

    def _cancel_fort_repair(self, f):
        if not f.repair:
            return []
        for i in f.repair["ships"]:
            self.ships[i].crew = None
        f.repair = None
        return [{"e": "fort_repair_cancel", "fort": f.id}]

    def _a_repair_fort(self, a):
        f = self.forts[int(a["fort"])]
        ships = [self.ships[int(i)] for i in a["ships"]]
        if f.repair:
            raise RuleError("err_fort_busy")
        if len({s.id for s in ships}) != FORT_REPAIR_CREW:
            raise RuleError("err_need_crew", n=FORT_REPAIR_CREW)
        cells = {tuple(c) for c in self.map.forts[f.id]["port"]}
        for s in ships:
            if s.side != self.current or s.sunk or s.docked or s.crew is not None or s.pos not in cells:
                raise RuleError("err_crew_in_port")
        if f.destroyed:
            if any(s.side != self.current for s in self.occupants_cells(cells)):
                raise RuleError("err_enemy_in_port")
        else:
            if f.owner != self.current:
                raise RuleError("err_bad_target")
            if f.hits == 0:
                raise RuleError("err_not_damaged")
        f.repair = {"side": self.current, "ships": [s.id for s in ships]}
        for s in ships:
            s.crew = f.id
        return [{"e": "fort_repair_start", "fort": f.id, "side": self.current}]

    def _a_stop_fort_repair(self, a):
        f = self.forts[int(a["fort"])]
        if not f.repair or f.repair["side"] != self.current:
            raise RuleError("err_bad_action")
        return self._cancel_fort_repair(f)

    def occupants_cells(self, cells):
        return [s for s in self.ships if not s.sunk and not s.docked and s.pos in cells]

    def _a_end_turn(self, a):
        return self._port_repairs() + self._begin_turn(1 - self.current)

    def repair_port_of(self, s):
        """Ближайший свой порт (подсказка, куда идти чиниться; чиниться можно в любом своём порту)."""
        rp = s.repair_port
        if rp is None or self.forts[rp].destroyed or self.forts[rp].owner != s.side:
            rp = s.repair_port = self.nearest_own_port(s.side, s.x, s.y)
        return rp

    def repairing_in_port(self, s):
        """Стоит ли повреждённый корабль в любом своём порту с целым фортом
        (чинится, если за ход не ходил и не стрелял)."""
        if s.sunk or s.docked or s.crew is not None or s.hits == 0:
            return False
        return self.own_port_at(s.side, s.x, s.y) is not None

    def _port_repairs(self):
        """Конец хода: повреждённый корабль в своём порту, который не ходил и не стрелял, —
        минус одна пробоина."""
        ev = []
        for s in self.ships:
            if s.side != self.current or s.moved or s.shot or not self.repairing_in_port(s):
                continue
            s.hits -= 1
            if s.hits == 0:
                s.repair_port = None
            ev.append({"e": "port_repair", "ship": s.id, "left": s.hits})
        return ev

    # ------------------------------------------------------------------ ход
    def _begin_turn(self, side):
        self.current = side
        self.turn_no += 1
        self.wind = None
        self.movers = None
        ev = [{"e": "turn", "side": side, "turn": self.turn_no}]
        for s in self.ships:
            if s.side == side:
                s.moved = s.shot = False
        for f in self.forts:
            if f.owner == side:
                f.shot = False
        # ремонт кораблей в доках
        for s in self.ships:
            if s.side != side or s.sunk or not s.docked:
                continue
            if s.repair_left > 0:
                s.repair_left -= 1
                continue
            cells = [tuple(c) for c in self.map.forts[s.dock_port]["port"]]
            occ = self.occupancy_map()
            if self.port_ship_count(s.dock_port) >= PORT_CAPACITY:
                continue
            for c in cells:
                if occ.get(c, 0) < self.map.capacity(*c):
                    s.x, s.y = c
                    s.docked, s.dock_port, s.hits, s.repair_port = False, None, 0, None
                    ev.append({"e": "repaired", "ship": s.id})
                    break
        # ремонт фортов
        for f in self.forts:
            if not f.repair or f.repair["side"] != side:
                continue
            cells = {tuple(c) for c in self.map.forts[f.id]["port"]}
            crew = [self.ships[i] for i in f.repair["ships"]]
            if any(c.sunk or c.pos not in cells for c in crew):
                ev += self._cancel_fort_repair(f)
                continue
            if f.destroyed and any(s.side != side for s in self.occupants_cells(cells)):
                ev.append({"e": "fort_repair_paused", "fort": f.id})
                continue
            f.hits = max(0, f.hits - FORT_REPAIR_PER_TURN)
            if f.hits == 0:
                was_destroyed = f.destroyed
                f.destroyed = False
                f.owner = side
                ev.append({"e": "fort_repaired", "fort": f.id, "side": side, "captured": was_destroyed})
                ev += self._cancel_fort_repair(f)
            else:
                ev.append({"e": "fort_repair_progress", "fort": f.id, "left": f.hits})
        # захват Королевского порта
        enemy = 1 - side
        rc = tuple(self.map.royal[enemy]["cell"])
        if any(s.side == side for s in self.occupants(*rc)):
            self.royal_hold[side] += 1
            ev.append({"e": "royal_hold", "side": side, "n": self.royal_hold[side]})
            if self.royal_hold[side] >= ROYAL_HOLD_TURNS:
                ev += self._win(side, "royal")
        return ev

    def _royal_update(self):
        ev = []
        for side in (0, 1):
            rc = tuple(self.map.royal[1 - side]["cell"])
            here = any(s.side == side for s in self.occupants(*rc))
            if not here and self.royal_hold[side]:
                self.royal_hold[side] = 0
                ev.append({"e": "royal_saved", "side": 1 - side})
        return ev

    def _check_end(self):
        if self.winner is not None:
            return []
        for side in (0, 1):
            if not self.alive_ships(side):
                return self._win(1 - side, "fleet")
        return []

    def _win(self, side, reason):
        if self.winner is not None:
            return []
        self.winner, self.win_reason = side, reason
        return [{"e": "win", "side": side, "reason": reason}]
