"""Проверки правил по книге. Запуск: python -m pytest tests -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from game.data import TYPES, spin_to_wind, spin_is_hit, fresh_distance, FRESH, CALM, STORM
from game.mapgen import generate
from game.rules import Game, RuleError
from game.gamemap import GameMap


def fresh_game(seed=1):
    m = generate(40, 40, seed=seed)
    return Game(m, seed=seed, first=0)


def open_sea(g, n=3):
    """Найти квадрат n×n открытого моря далеко от портов."""
    m = g.map
    for y in range(8, m.h - 8):
        for x in range(12, m.w - 12):
            ok = all(m.capacity(x + i, y + j) == 2 and m.port_of(x + i, y + j) is None
                     and m.royal_side_at(x + i, y + j) is None
                     for i in range(-n, n + 1) for j in range(-n, n + 1))
            if ok:
                return x, y
    raise RuntimeError("no open sea")


def park(g, ship, x, y):
    ship.x, ship.y = x, y


def test_fleet_composition():
    g = fresh_game()
    for side in (0, 1):
        ships = g.alive_ships(side)
        assert len(ships) == 28
        for t in TYPES.values():
            assert sum(1 for s in ships if s.type == t.key) == t.count


def test_start_layout_4_4_4_5_5_6():
    g = fresh_game()
    for side in (0, 1):
        counts = sorted(g.port_ship_count(f["id"]) for f in g.map.forts if f["side"] == side)
        assert counts == [4, 4, 4, 5, 5, 6]


def test_spinner_thirds():
    res = {FRESH: 0, CALM: 0, STORM: 0}
    hits = 0
    for i in range(3600):
        a = i / 10
        res[spin_to_wind(a)[1]] += 1
        hits += spin_is_hit(a)
    assert res[FRESH] == res[CALM] == res[STORM] == 1200
    assert hits == 1200 + 2  # треть окружности (+ граничные точки)


def test_wind_direction_sectors():
    assert spin_to_wind(0)[0] == 0
    assert spin_to_wind(90)[0] == 2
    assert spin_to_wind(180)[0] == 4
    assert spin_to_wind(359)[0] == 0


def test_fresh_distance_book_examples():
    brig, frig, mon = TYPES["brig"], TYPES["frigate"], TYPES["monitor"]
    # бриг при северном ветре: С 5, СВ/СЗ 4, В/З 3, ЮВ/ЮЗ 2, Ю 1
    assert [fresh_distance(brig, d, 0) for d in range(8)] == [5, 4, 3, 2, 1, 2, 3, 4]
    assert [fresh_distance(frig, d, 0) for d in range(8)] == [6, 5, 4, 3, 2, 3, 4, 5]
    assert [fresh_distance(mon, d, 0) for d in range(8)] == [3, 2, 1, 0, 0, 0, 1, 2]


def test_move_with_fresh_wind_and_calm():
    g = fresh_game()
    x, y = open_sea(g)
    brig = next(s for s in g.ships if s.side == 0 and s.type == "brig")
    galleon = next(s for s in g.ships if s.side == 0 and s.type == "galleon")
    park(g, brig, x, y)
    park(g, galleon, x + 1, y + 1)
    g.wind = {"dir": 0, "strength": FRESH, "angle": 0}
    opts = g.move_options(brig.id)
    assert (x, y - 3) in opts
    assert (x, y + 2) not in opts and (x, y + 1) in opts   # против ветра — 1 клетка
    g.wind = {"dir": 0, "strength": CALM, "angle": 0}
    assert g.move_options(galleon.id) == {}                # галеон в штиль не ходит
    opts = g.move_options(brig.id)                         # бриг на вёслах — 1 клетка в любую сторону
    assert all(max(abs(cx - x), abs(cy - y)) == 1 for cx, cy in opts if opts[(cx, cy)] == "wind")


def test_cell_capacity_and_pass_through():
    g = fresh_game()
    x, y = open_sea(g)
    a, b, c, d = [s for s in g.ships if s.side == 0][:4]
    park(g, a, x, y)
    park(g, b, x, y - 1)
    park(g, c, x, y - 1)   # клетка (x, y-1) полна
    park(g, d, x, y - 2)
    g.wind = {"dir": 0, "strength": FRESH, "angle": 0}
    opts = g.move_options(a.id)
    assert (x, y - 1) not in opts and (x, y - 3) not in opts   # через полную клетку не пройти
    park(g, c, x + 3, y + 3)
    opts = g.move_options(a.id)
    assert (x, y - 2) in opts           # к одному кораблю можно встать
    assert (x, y - 3) in opts or g.map.capacity(x, y - 3) == 0  # через клетку с одним кораблём — можно


def test_salvo_all_or_nothing():
    g = fresh_game(3)
    x, y = open_sea(g)
    tgt = next(s for s in g.ships if s.side == 1 and s.type == "line100")
    brigs = [s for s in g.ships if s.side == 0 and s.type == "brig"][:3]
    park(g, tgt, x, y)
    for i, b in enumerate(brigs):
        park(g, b, x - 1 - i, y)
    for seed in range(20):
        tgt.hits = 0
        tgt.sunk = False
        for b in brigs:
            b.shot = False
        g.rng.seed(seed)
        ev = g.apply({"t": "fire", "shooters": [f"s:{b.id}" for b in brigs], "target": f"s:{tgt.id}", "salvo": True}, 0)
        shot = [e for e in ev if e["e"] == "shot"]
        assert len(shot) == 1
        assert tgt.hits in (0, 3)


def test_range_and_line_of_fire():
    g = fresh_game()
    x, y = open_sea(g)
    tender = next(s for s in g.ships if s.side == 0 and s.type == "tender")
    enemy = next(s for s in g.ships if s.side == 1)
    park(g, tender, x, y)
    park(g, enemy, x + 2, y)
    with pytest.raises(RuleError):
        g.apply({"t": "fire", "shooters": [f"s:{tender.id}"], "target": f"s:{enemy.id}"}, 0)
    park(g, enemy, x + 1, y + 2)     # не на луче
    assert not g.in_range(tender, enemy)
    park(g, enemy, x + 1, y + 1)
    assert g.in_range(tender, enemy)


def test_storm_wrecks_on_reef():
    g = fresh_game()
    x, y = open_sea(g)
    g.map.reefs.add((x + 1, y))
    s = next(s for s in g.ships if s.side == 0 and s.type == "line60")
    park(g, s, x, y)
    g.wind = None
    g.rng.seed(0)
    # подобрать зерно, при котором выпадает буря на восток
    for seed in range(5000):
        g.rng.seed(seed)
        a = g.rng.uniform(0, 360)
        if spin_to_wind(a) == (2, STORM):
            g.rng.seed(seed)
            break
    ev = g.apply({"t": "spin_wind"}, 0)
    assert s.sunk and any(e["e"] == "drift" and e["result"] == "reef" for e in ev)


def test_enemy_cannot_enter_port_with_fort():
    g = fresh_game()
    f = next(f for f in g.map.forts if f["side"] == 1)
    cell = tuple(f["port"][0])
    s = next(s for s in g.ships if s.side == 0)
    assert not g.can_enter(0, *cell, g.occupancy_map(), final=True)
    g.forts[f["id"]].destroyed = True
    occ = {}
    assert g.can_enter(0, *cell, occ, final=True)


def test_fort_repair_two_per_turn_and_capture():
    g = fresh_game()
    f = g.forts[next(f["id"] for f in g.map.forts if f["side"] == 1)]
    g._destroy_fort(f)
    cells = [tuple(c) for c in g.map.forts[f.id]["port"]]
    # убрать всех из порта, поставить трёх своих
    for s in g.ships:
        if s.pos in cells:
            s.x, s.y = 0, 0
            s.sunk = True
    crew = [s for s in g.ships if s.side == 0 and not s.sunk][:3]
    for i, s in enumerate(crew):
        park(g, s, *cells[i])
    g.apply({"t": "repair_fort", "fort": f.id, "ships": [s.id for s in crew]}, 0)
    hp = f.t.hp
    turns = 0
    while f.destroyed:
        g.apply({"t": "end_turn"}, 0)
        g.apply({"t": "end_turn"}, 1)
        turns += 1
        assert turns < 10
    assert f.owner == 0 and turns == -(-hp // 2)


def test_royal_capture_three_turns():
    g = fresh_game()
    rc = tuple(g.map.royal[1]["cell"])
    s = next(s for s in g.ships if s.side == 0)
    park(g, s, *rc)
    g.apply({"t": "end_turn"}, 0)
    for k in range(2):
        g.apply({"t": "end_turn"}, 1)
        assert g.winner is None
        g.apply({"t": "end_turn"}, 0)
    g.apply({"t": "end_turn"}, 1)
    assert g.winner == 0 and g.win_reason == "royal"


def test_ship_on_royal_cannot_shoot_and_own_cannot_enter():
    g = fresh_game()
    rc = tuple(g.map.royal[1]["cell"])
    s = next(s for s in g.ships if s.side == 0)
    park(g, s, *rc)
    assert not g.shooter_ok(s)
    assert not g.can_enter(1, *rc, {}, final=True)


def test_serialization_roundtrip():
    g = fresh_game()
    m2 = GameMap.from_dict(g.map.to_dict())
    g2 = Game.from_state(m2, g.state_dict())
    assert g2.state_dict() == g.state_dict()
    assert m2.validate() == []


def test_ai_game_terminates():
    from game.ai import AI
    g = fresh_game(5)
    ais = [AI(0), AI(1)]
    while g.winner is None and g.turn_no < 400:
        ais[g.current].play_turn(g)
    assert g.turn_no > 2


def test_harbours_fort_in_centre_6_to_8_cells():
    for seed in range(10):
        for size in (40, 60, 80):
            m = generate(size, size, seed=seed)
            for f in m.forts:
                fx, fy = f["cell"]
                assert 6 <= len(f["port"]) <= 8
                assert all(max(abs(x - fx), abs(y - fy)) == 1 for x, y in f["port"])
                assert all(m.capacity(x, y) == 2 for x, y in f["port"])
                # гавань прибрежная: рядом есть берег
                assert any(m.terrain(fx + dx, fy + dy) == 2 for dx in range(-2, 3) for dy in range(-2, 3) if dx or dy)


def test_start_one_ship_per_harbour_cell():
    g = fresh_game()
    occ = g.occupancy_map()
    for f in g.map.forts:
        assert all(occ.get(tuple(c), 0) <= 1 for c in f["port"])


def _port_ship(g, side=0):
    s = next(s for s in g.ships if s.side == side and g.own_port_at(side, s.x, s.y) is not None)
    s.repair_port = g.map.port_of(s.x, s.y)
    return s


def test_port_repair_one_hole_per_idle_turn():
    g = fresh_game()
    s = _port_ship(g)
    s.hits = 2
    g.apply({"t": "end_turn"}, 0)          # стоял, не ходил и не стрелял — минус одна пробоина
    assert s.hits == 1
    g.apply({"t": "end_turn"}, 1)
    assert s.hits == 1                     # чинится только в свой ход
    g.apply({"t": "end_turn"}, 0)
    assert s.hits == 0 and s.repair_port is None


def test_no_port_repair_after_move_or_shot():
    g = fresh_game()
    s = _port_ship(g)
    s.hits = 2
    s.moved = True
    g.apply({"t": "end_turn"}, 0)
    assert s.hits == 2
    g.apply({"t": "end_turn"}, 1)
    s.shot = True
    g.apply({"t": "end_turn"}, 0)
    assert s.hits == 2


def test_repair_in_any_own_port_but_not_at_sea():
    g = fresh_game()
    x, y = open_sea(g)
    s = next(s for s in g.ships if s.side == 0)
    park(g, s, x, y)
    s.hits = 1
    g.apply({"t": "end_turn"}, 0)
    assert s.hits == 1                     # в море не чинится
    s2 = _port_ship(g, 1)
    here = g.map.port_of(s2.x, s2.y)
    s2.repair_port = next(f.id for f in g.forts if f.owner == 1 and f.id != here)   # «ближайший» — другой порт
    s2.hits = 1
    g.apply({"t": "end_turn"}, 1)
    assert s2.hits == 0                    # чинится в любом своём порту
    # в порту противника (его форт разрушен) — не чинится: это не свой порт
    enemy_fort = next(f for f in g.forts if f.owner == 1)
    g._destroy_fort(enemy_fort)
    s4 = next(s for s in g.ships if s.side == 0 and not s.sunk and s is not s2)
    for c in g.map.forts[enemy_fort.id]["port"]:
        if not g.occupants(*c):
            park(g, s4, *c)
            break
    s4.hits = 1
    g.apply({"t": "end_turn"}, 0)
    assert s4.hits == 1

def _storm_seed(g, direction):
    for seed in range(20000):
        g.rng.seed(seed)
        if spin_to_wind(g.rng.uniform(0, 360)) == (direction, STORM):
            g.rng.seed(seed)
            return
    raise RuntimeError


def test_storm_shore_hit_one_hole():
    g = fresh_game()
    m = g.map
    # найти клетку открытой воды, у которой на востоке суша, и поставить туда корабль
    s = next(s for s in g.ships if s.side == 0 and s.type == "line60")
    for y in range(2, m.h - 2):
        for x in range(2, m.w - 3):
            if m.capacity(x, y) == 2 and m.port_of(x, y) is None and m.royal_side_at(x, y) is None \
                    and m.terrain(x + 1, y) == 2 and not g.occupants(x, y):
                park(g, s, x, y)
                break
        else:
            continue
        break
    _storm_seed(g, 2)
    ev = g.apply({"t": "spin_wind"}, 0)
    assert any(e["e"] == "shore_hit" and e["ship"] == s.id for e in ev)
    assert s.hits == 1 and not s.sunk


def test_storm_does_not_move_ships_in_harbour():
    g = fresh_game()
    s = _port_ship(g)
    pos = s.pos
    _storm_seed(g, 2)
    g.apply({"t": "spin_wind"}, 0)
    assert s.pos == pos and not s.moved and s.hits == 0


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    import saves
    import platform_info
    monkeypatch.setattr(platform_info, "data_dir", lambda: str(tmp_path))
    g = fresh_game(4)
    g.apply({"t": "end_turn"}, 0)
    p = saves.save_game("Проверка: ход/1", "ai", g.map, g.state_dict(), 0, "t", ["a", "b"])
    lst = saves.list_saves()
    assert len(lst) == 1 and lst[0][1]["name"] == "Проверка: ход/1" and lst[0][1]["turn"] == g.turn_no
    data = saves.load_game(p)
    m2 = GameMap.from_dict(data["map"])
    g2 = Game.from_state(m2, data["state"])
    assert g2.state_dict() == g.state_dict()
    saves.save_game(saves.AUTOSAVE, "ai", g.map, g.state_dict(), 0)
    assert saves.list_saves()[0][1]["auto"]
    saves.delete_save(p)
    assert len(saves.list_saves()) == 1
