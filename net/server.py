"""Игровой сервер «Морской баталии».

Сервер — единственный источник истины: он хранит партию, проверяет ходы и крутит вертушку.
Протокол: TCP, по одной JSON-строке на сообщение (UTF-8, '\\n' в конце).

Запуск отдельного сервера для игры через интернет:
    python -m net.server --host 0.0.0.0 --port 5577
Для игры по локальной сети сервер запускается прямо из игры (кнопка «Создать игру»).
"""
import argparse
import asyncio
import json
import logging
import secrets
import socket
import threading
import time

try:
    from game.gamemap import GameMap
    from game.rules import Game, RuleError
except ImportError:  # запуск из каталога net/
    import os
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from game.gamemap import GameMap
    from game.rules import Game, RuleError

PROTOCOL_VERSION = 3
DEFAULT_PORT = 5577
LAN_BEACON_PORT = 5578
MAX_LINE = 4 * 1024 * 1024

log = logging.getLogger("naval.server")


class Room:
    def __init__(self, rid, name, gmap, seed, saved_state=None):
        self.saved_state = saved_state   # продолжение сохранённой партии
        self.id = rid
        self.name = name
        self.map = gmap
        self.map_dict = gmap.to_dict()
        self.seed = seed
        self.game = None
        self.players = [None, None]   # Conn
        self.tokens = [secrets.token_hex(8), secrets.token_hex(8)]
        self.names = ["", ""]
        self.created = time.time()

    def info(self):
        return {"id": self.id, "name": self.name, "w": self.map.w, "h": self.map.h,
                "resumed": self.saved_state is not None,
                "players": [n for n in self.names if n], "started": self.game is not None,
                "free": sum(1 for p in self.players if p is None)}


class Conn:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.name = "?"
        self.room = None
        self.side = None

    async def send(self, msg):
        try:
            self.writer.write((json.dumps(msg, ensure_ascii=False) + "\n").encode())
            await self.writer.drain()
        except (ConnectionError, RuntimeError):
            pass


class Server:
    def __init__(self, single_room=False):
        self.rooms = {}
        self.next_id = 1
        self.single_room = single_room   # режим LAN: только одна комната

    async def handle(self, reader, writer):
        c = Conn(reader, writer)
        peer = writer.get_extra_info("peername")
        log.info("connect %s", peer)
        try:
            while True:
                line = await reader.readline()
                if not line:
                    break
                if len(line) > MAX_LINE:
                    break
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    await c.send({"op": "error", "key": "err_protocol"})
                    continue
                await self.dispatch(c, msg)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            await self.leave(c)
            try:
                writer.close()
            except Exception:
                pass
            log.info("disconnect %s", peer)

    async def broadcast(self, room, msg):
        for p in room.players:
            if p is not None:
                await p.send(msg)

    async def dispatch(self, c, msg):
        op = msg.get("op")
        if op == "hello":
            c.name = str(msg.get("name", "?"))[:24] or "?"
            if msg.get("version") != PROTOCOL_VERSION:
                await c.send({"op": "error", "key": "err_version",
                              "params": {"mine": msg.get("version"), "server": PROTOCOL_VERSION}})
                return
            await c.send({"op": "welcome", "version": PROTOCOL_VERSION, "single_room": self.single_room,
                          "rooms": [r.info() for r in self.rooms.values()]})
        elif op == "list":
            await c.send({"op": "rooms", "rooms": [r.info() for r in self.rooms.values()]})
        elif op == "create":
            if self.single_room and self.rooms:
                await c.send({"op": "error", "key": "err_room_exists"})
                return
            try:
                gmap = GameMap.from_dict(msg["map"])
                errs = gmap.validate()
            except Exception:
                errs = [("err_bad_map", {})]
            if errs:
                await c.send({"op": "error", "key": errs[0][0], "params": errs[0][1]})
                return
            await self.leave(c)
            rid = self.next_id
            self.next_id += 1
            saved = msg.get("state") if isinstance(msg.get("state"), dict) else None
            room = Room(rid, str(msg.get("room_name") or c.name)[:40], gmap, msg.get("seed"), saved)
            self.rooms[rid] = room
            side = int(msg.get("side", 0)) if msg.get("side") in (0, 1) else 0
            await self.seat(room, c, side)
        elif op == "join":
            room = self.rooms.get(msg.get("room"))
            if room is None:
                await c.send({"op": "error", "key": "err_no_room"})
                return
            free = [i for i in (0, 1) if room.players[i] is None and not room.names[i]]
            if not free:
                await c.send({"op": "error", "key": "err_room_full"})
                return
            await self.leave(c)
            await self.seat(room, c, free[0])
        elif op == "rejoin":
            room = self.rooms.get(msg.get("room"))
            tok = msg.get("token")
            if room is None or tok not in room.tokens:
                await c.send({"op": "error", "key": "err_no_room"})
                return
            side = room.tokens.index(tok)
            if room.players[side] is not None:
                await c.send({"op": "error", "key": "err_room_full"})
                return
            await self.seat(room, c, side, rejoin=True)
        elif op == "action":
            room = c.room
            if room is None or room.game is None:
                await c.send({"op": "error", "key": "err_not_started"})
                return
            try:
                ev = room.game.apply(msg.get("action") or {}, c.side)
            except RuleError as e:
                await c.send({"op": "error", "key": e.key, "params": e.params})
                return
            except (KeyError, ValueError, TypeError, IndexError):
                await c.send({"op": "error", "key": "err_bad_action"})
                return
            await self.broadcast(room, {"op": "update", "by": c.side, "events": ev,
                                        "state": room.game.state_dict()})
        elif op == "chat":
            if c.room:
                await self.broadcast(c.room, {"op": "chat", "side": c.side, "name": c.name,
                                              "text": str(msg.get("text", ""))[:300]})
        elif op == "leave":
            # выход из начатой и неоконченной партии по кнопке «В меню» — это сдача
            room = c.room
            if room is not None and room.game is not None and room.game.winner is None:
                ev = room.game.apply({"t": "surrender"}, c.side)
                await self.broadcast(room, {"op": "update", "by": c.side, "events": ev,
                                            "state": room.game.state_dict()})
            await self.leave(c, explicit=True)
        elif op == "ping":
            await c.send({"op": "pong"})
        else:
            await c.send({"op": "error", "key": "err_protocol"})

    async def seat(self, room, c, side, rejoin=False):
        room.players[side] = c
        room.names[side] = c.name
        c.room, c.side = room, side
        await c.send({"op": "joined", "room": room.id, "room_name": room.name, "side": side,
                      "token": room.tokens[side], "map": room.map_dict})
        if room.game is None and all(room.players):
            if room.saved_state is not None:
                try:
                    room.game = Game.from_state(room.map, room.saved_state)
                    room.game.rng.seed(secrets.randbits(32))
                    room.game.names = list(room.names)
                except (KeyError, TypeError, ValueError, IndexError):
                    room.game = None
                    await self.broadcast(room, {"op": "error", "key": "err_bad_save"})
                    return
            else:
                room.game = Game(room.map, seed=room.seed if room.seed is not None else secrets.randbits(32),
                                 names=list(room.names))
            await self.broadcast(room, {"op": "start", "state": room.game.state_dict()})
        elif room.game is not None:
            room.game.names = list(room.names)
            await c.send({"op": "start", "state": room.game.state_dict()})
            other = room.players[1 - side]
            if other is not None and rejoin:
                await other.send({"op": "opponent_back"})
        else:
            await c.send({"op": "waiting"})

    async def leave(self, c, explicit=False):
        room = c.room
        if room is None:
            return
        c.room = None
        if room.players[c.side] is c:
            room.players[c.side] = None
        other = room.players[1 - c.side]
        if other is not None:
            await other.send({"op": "opponent_left", "explicit": explicit})
        if room.game is None:
            room.names[c.side] = ""
        if all(p is None for p in room.players):
            self.rooms.pop(room.id, None)


async def serve(host="0.0.0.0", port=DEFAULT_PORT, single_room=False, ready=None, stop=None):
    srv = Server(single_room)
    server = await asyncio.start_server(srv.handle, host, port, limit=MAX_LINE)
    log.info("listening on %s:%s", host, port)
    if ready is not None:
        ready.set()
    async with server:
        if stop is None:
            await server.serve_forever()
        else:
            while not stop.is_set():
                await asyncio.sleep(0.2)


class EmbeddedServer:
    """Сервер в фоновом потоке + UDP-маяк для поиска игры в локальной сети."""

    def __init__(self, port=DEFAULT_PORT, name="Naval Battle"):
        self.port = port
        self.name = name
        self.stop_ev = threading.Event()
        self.ready = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.beacon = threading.Thread(target=self._beacon, daemon=True)

    def start(self):
        self.thread.start()
        self.ready.wait(3)
        if self.error:
            raise OSError(self.error)
        self.beacon.start()

    def _run(self):
        try:
            asyncio.run(serve("0.0.0.0", self.port, single_room=True, ready=self.ready, stop=self.stop_ev))
        except OSError as e:
            self.error = str(e)
            self.ready.set()

    def _beacon(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        msg = json.dumps({"naval_battle": PROTOCOL_VERSION, "port": self.port, "name": self.name}).encode()
        while not self.stop_ev.is_set():
            try:
                sock.sendto(msg, ("<broadcast>", LAN_BEACON_PORT))
            except OSError:
                pass
            self.stop_ev.wait(1.0)
        sock.close()

    def stop(self, wait=True):
        self.stop_ev.set()
        if wait and self.thread.is_alive():
            self.thread.join(3)        # дождаться освобождения порта (можно сразу создать новую игру)


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


PUBLIC_IP = [None]   # внешний адрес (узнаётся в фоне, если есть интернет)


def fetch_public_ip_async():
    """Узнать внешний IP компьютера (для игры через интернет) — в фоне, без ожидания."""
    if PUBLIC_IP[0] is not None:
        return

    def run():
        import urllib.request
        for url in ("https://api.ipify.org", "https://ifconfig.me/ip", "https://icanhazip.com"):
            try:
                with urllib.request.urlopen(url, timeout=4) as r:
                    ip = r.read().decode().strip()
                if ip and len(ip) < 46 and all(ch.isalnum() or ch in ".:" for ch in ip):
                    PUBLIC_IP[0] = ip
                    return
            except Exception:
                continue
        PUBLIC_IP[0] = ""
    PUBLIC_IP[0] = None
    threading.Thread(target=run, daemon=True).start()


def main():
    ap = argparse.ArgumentParser(description="Naval Battle game server")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING,
                        format="%(asctime)s %(message)s")
    print(f"Naval Battle server on {a.host}:{a.port}  (local IP {local_ip()})")
    try:
        asyncio.run(serve(a.host, a.port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
