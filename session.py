"""Сессия партии: локальная (против ИИ) или сетевая. Для интерфейса обе выглядят одинаково:
send(action) — отправить действие; poll() — получить сообщения
{"op": "update", "events": [...], "state": {...}}, {"op": "error", ...} и т.п."""
import copy

from game.ai import AI
from game.rules import Game, RuleError


class LocalSession:
    def __init__(self, gmap, human_side=0, seed=None, names=("", ""), state=None):
        self.map = gmap
        if state is not None:            # продолжение сохранённой партии
            self.game = Game.from_state(gmap, state)
            self.game.rng.seed(seed)
        else:
            self.game = Game(gmap, seed=seed, names=list(names), british_side=1 - human_side)
        self.my_side = human_side
        self.ai = AI(1 - human_side)
        self.out = [{"op": "start", "state": self.game.state_dict()}]
        self.net = False

    def send(self, action):
        try:
            ev = self.game.apply(action, self.my_side)
        except RuleError as e:
            self.out.append({"op": "error", "key": e.key, "params": e.params})
            return
        self.out.append({"op": "update", "by": self.my_side, "events": ev, "state": self.game.state_dict()})

    def ai_step(self):
        """Сделать одно действие ИИ (вызывается интерфейсом, когда анимации закончились)."""
        g = self.game
        if g.winner is not None or g.current == self.my_side:
            return False
        for _ in range(50):
            a = self.ai.next_action(g)
            if a is None:
                return False
            try:
                ev = g.apply(a, self.ai.side)
            except RuleError:
                if a["t"] == "end_turn":
                    return False
                continue
            self.out.append({"op": "update", "by": self.ai.side, "events": ev, "state": g.state_dict()})
            return True
        g.apply({"t": "end_turn"}, self.ai.side)
        return True

    def poll(self):
        o, self.out = self.out, []
        return o

    def close(self):
        pass


class NetSession:
    def __init__(self, client, gmap, my_side, server=None, room=None, token=None, room_name=""):
        self.client = client
        self.map = gmap
        self.my_side = my_side
        self.server = server   # встроенный сервер (если игра создана на этом компьютере)
        self.net = True
        self.pending = []
        self.room = room
        self.token = token
        self.room_name = room_name

    @property
    def is_host(self):
        return self.server is not None

    def reconnect(self):
        """Переподключиться к той же партии (сервер помнит место игрока по токену)."""
        from net.client import NetClient
        old = self.client
        c = NetClient()
        c.connect(old.host, old.port, old.name)
        c.send({"op": "rejoin", "room": self.room, "token": self.token})
        try:
            old.close()
        except Exception:
            pass
        self.client = c

    def send(self, action):
        self.client.send({"op": "action", "action": action})

    def ai_step(self):
        return False

    def poll(self):
        p, self.pending = self.pending, []
        return p + self.client.poll()

    def chat(self, text):
        self.client.send({"op": "chat", "text": text})

    def close(self):
        try:
            self.client.send({"op": "leave"})
        except Exception:
            pass
        self.client.close()
        if self.server:
            self.server.stop()
