"""Сохранение и загрузка партий (JSON-файлы в папке пользователя)."""
import json
import os
import re
import time

import platform_info as plat

SAVE_VERSION = 1
AUTOSAVE = "_autosave"


def saves_dir():
    d = os.path.join(plat.data_dir(), "naval_battle_saves")
    os.makedirs(d, exist_ok=True)
    return d


def _safe(name):
    name = re.sub(r"[^\w \-.]", "_", name, flags=re.UNICODE).strip(" .")
    return (name or "game")[:60]


def save_game(name, mode, gmap, state, my_side, title="", log=None):
    """mode: 'ai' — против компьютера; 'net' — сетевая (загружает хозяин игры)."""
    data = {
        "save_version": SAVE_VERSION,
        "name": name,
        "mode": mode,
        "saved_at": time.time(),
        "my_side": my_side,
        "title": title,
        "turn": state.get("turn_no"),
        "map": gmap.to_dict(),
        "state": state,
        "log": (log or [])[-60:],
    }
    fname = AUTOSAVE if name == AUTOSAVE else _safe(name)
    path = os.path.join(saves_dir(), fname + ".json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def load_game(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("save_version") != SAVE_VERSION:
        raise ValueError("save version")
    return data


def list_saves():
    """[(path, summary dict)] — новые сверху; автосохранение первым."""
    out = []
    d = saves_dir()
    for fn in os.listdir(d):
        if not fn.endswith(".json"):
            continue
        p = os.path.join(d, fn)
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            st = data["state"]
            alive = [sum(1 for s in st["ships"] if s["side"] == side and not s["sunk"]) for side in (0, 1)]
            out.append((p, {
                "name": data.get("name", fn[:-5]), "mode": data.get("mode"), "saved_at": data.get("saved_at", 0),
                "turn": data.get("turn"), "w": data["map"]["w"], "h": data["map"]["h"],
                "my_side": data.get("my_side", 0), "alive": alive, "auto": fn[:-5] == AUTOSAVE,
                "winner": st.get("winner"),
            }))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    out.sort(key=lambda x: (not x[1]["auto"], -x[1]["saved_at"]))
    return out


def delete_save(path):
    try:
        os.remove(path)
    except OSError:
        pass
