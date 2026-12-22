"""Сетевой клиент (фоновый поток) и поиск игр в локальной сети."""
import json
import queue
import socket
import threading
import time

from .server import LAN_BEACON_PORT, PROTOCOL_VERSION


def parse_address(text, default_port):
    """«1.2.3.4», «1.2.3.4:5577», «server.ru», «server.ru:6000» → (host, port). None — если пусто или неверно."""
    a = (text or "").strip().replace(" ", "")
    for pref in ("http://", "https://", "tcp://"):
        if a.lower().startswith(pref):
            a = a[len(pref):]
    a = a.rstrip("/")
    if not a:
        return None
    host, sep, port = a.rpartition(":")
    if not sep:
        return a, default_port
    if not port.isdigit() or not host or not (0 < int(port) < 65536):
        return None
    return host, int(port)


def describe_error(ex, host, port):
    """Понятное объяснение ошибки подключения: (ключ перевода, параметры)."""
    addr = f"{host}:{port}"
    if isinstance(ex, socket.gaierror):
        return "conn_err_name", {"addr": host}
    if isinstance(ex, ConnectionRefusedError):
        return "conn_err_refused", {"addr": addr}
    if isinstance(ex, (socket.timeout, TimeoutError)):
        return "conn_err_timeout", {"addr": addr}
    return "conn_err_other", {"addr": addr, "e": str(ex)}


class NetClient:
    KEEPALIVE = 20   # сек. — чтобы роутеры не обрывали тихое соединение

    def __init__(self):
        self.sock = None
        self.inbox = queue.Queue()
        self.lock = threading.Lock()
        self.alive = False
        self.host = None
        self.port = None
        self.name = ""
        self.connect_result = None   # для connect_async: None — ещё идёт, True — успех, (key, params) — ошибка

    def connect(self, host, port, name, timeout=6):
        self.host, self.port, self.name = host, int(port), name
        self.sock = socket.create_connection((host, int(port)), timeout=timeout)
        self.sock.settimeout(None)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.alive = True
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._keepalive, daemon=True).start()
        self.send({"op": "hello", "name": name, "version": PROTOCOL_VERSION})

    def connect_async(self, host, port, name, timeout=6):
        """Подключение в фоне, чтобы окно не «замирало». Результат — в self.connect_result."""
        def run():
            try:
                self.connect(host, port, name, timeout)
                self.connect_result = True
            except OSError as ex:
                self.connect_result = describe_error(ex, host, port)
        self.connect_result = None
        threading.Thread(target=run, daemon=True).start()

    def _keepalive(self):
        while self.alive:
            time.sleep(self.KEEPALIVE)
            if self.alive:
                self.send({"op": "ping"})

    def _reader(self):
        buf = b""
        try:
            while self.alive:
                data = self.sock.recv(65536)
                if not data:
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        try:
                            self.inbox.put(json.loads(line))
                        except json.JSONDecodeError:
                            pass
        except OSError:
            pass
        self.alive = False
        self.inbox.put({"op": "disconnected"})

    def send(self, msg):
        if not self.sock:
            return
        data = (json.dumps(msg, ensure_ascii=False) + "\n").encode()
        with self.lock:
            try:
                self.sock.sendall(data)
            except OSError:
                self.alive = False
                self.inbox.put({"op": "disconnected"})

    def poll(self):
        out = []
        while True:
            try:
                m = self.inbox.get_nowait()
            except queue.Empty:
                return out
            if m.get("op") != "pong":
                out.append(m)

    def close(self):
        self.alive = False
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()
            self.sock = None


class LanScanner:
    """Слушает UDP-маяки серверов в локальной сети."""

    def __init__(self):
        self.found = {}   # (ip, port) -> (name, last_seen)
        self.stop_ev = threading.Event()
        self.error = None
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except (AttributeError, OSError):
                pass
            s.bind(("", LAN_BEACON_PORT))
            s.settimeout(0.5)
        except OSError as e:
            self.error = str(e)
            return
        while not self.stop_ev.is_set():
            try:
                data, addr = s.recvfrom(4096)
                d = json.loads(data)
                if d.get("naval_battle"):
                    self.found[(addr[0], int(d.get("port", 5577)))] = (str(d.get("name", ""))[:40], time.time())
            except (socket.timeout, ValueError, OSError):
                pass
        s.close()

    def games(self):
        now = time.time()
        return [(ip, port, name) for (ip, port), (name, t) in sorted(self.found.items()) if now - t < 4]

    def stop(self):
        self.stop_ev.set()
