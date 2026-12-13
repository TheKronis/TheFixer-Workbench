# Multiplayer - the network part.
#
# One player hosts: a small server inside their game. Everyone else connects
# to the host's address; the host passes messages on. Messages are lines of
# JSON: plain data, never code.
#
# The network code lives in a real Python module made once per game process
# (sys.modules["_wb_mp_net"]), not in the game's store: Ren'Py wipes the store
# when the game reloads (Shift+R), and a connection must survive that. The
# game side (mp_game.rpy) only reads the module's queue, from the game's own
# thread.

init -100 python in mp:

    import sys, types
    import store            # the game's own variables, as store.<name>

    NET_VERSION = 5

    NET_SRC = r'''
from __future__ import unicode_literals
import socket, threading, json, time, Queue

PROTO = 1
MAX_PLAYERS = 8
MAX_LINE = 4 * 1024 * 1024          # a message (an avatar picture is the biggest)
BROADCAST = ("state", "avatar", "chat")
TARGETED = ("gift", "money", "wave", "gift_ok", "gift_fail")

class _S(object):
    pass

S = _S()
S.role = None          # None, "connecting", "client", "host"
S.my_id = None
S.name = ""
S.game = None          # {"version": ..., "mods": [...]} of this game
S.host_game = None     # the host's, for clients
S.inbox = Queue.Queue()
S.conns = {}           # id -> Conn  (the host: every client; a client: {0: host})
S.players = {}         # id -> {"id", "name", "game", "state"}
S.avatars = {}         # id -> {"hash", "data"}  (base64 PNG)
S.server = None
S.next_id = 1
S.lock = threading.RLock()
S.session = 0          # bumps on every host/join/leave, so old threads stop
S.ui = {}              # the game side's own data that must survive reloads
S.password = ""        # the host's join password ("" = none)

def _event(ev):
    S.inbox.put(ev)

def _daemon(fn, *args):
    th = threading.Thread(target=fn, args=args)
    th.daemon = True
    th.start()
    return th

def _clean_name(n):
    n = n if isinstance(n, unicode) else ""
    n = "".join(ch for ch in n if ch >= " " and ch not in "\x7f")
    n = n.strip()[:24]
    return n or "Player"

class Conn(object):
    def __init__(self, sock, cid, session):
        self.sock = sock
        self.id = cid
        self.session = session
        self.out = Queue.Queue()
        self.last = time.time()
        self.born = time.time()
        self.alive = True
        self.pending = True        # until the hello (on the host)
        self.name = None
        sock.settimeout(None)
        _daemon(self._reader)
        _daemon(self._writer)

    def send(self, msg):
        if self.alive:
            self.out.put(json.dumps(msg, separators=(",", ":")) + "\n")

    def _writer(self):
        while self.alive:
            try:
                data = self.out.get(timeout=1.0)
            except Queue.Empty:
                continue
            if data is None:
                break
            try:
                self.sock.sendall(data.encode("utf-8"))
            except Exception:
                self.close()
                break

    def _reader(self):
        buf = b""
        while self.alive:
            try:
                chunk = self.sock.recv(65536)
            except Exception:
                chunk = b""
            if not chunk:
                break
            buf += chunk
            if len(buf) > MAX_LINE and b"\n" not in buf:
                break                              # too big: drop the connection
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                if not line.strip():
                    continue
                try:
                    msg = json.loads(line.decode("utf-8"))
                except Exception:
                    continue
                if not isinstance(msg, dict) or not isinstance(msg.get("t"), unicode):
                    continue
                self.last = time.time()
                try:
                    _received(self, msg)
                except Exception:
                    pass
        self.close()

    def close(self, quiet=False):
        if not self.alive:
            return
        self.alive = False
        self.out.put(None)
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass
        if not quiet:
            _lost(self)

def _received(conn, msg):
    t = msg["t"]
    if t == "ping":
        conn.send({"t": "pong"})
        return
    if t == "pong" or conn.session != S.session:
        return
    if S.role == "host":
        _host_handle(conn, msg)
    else:
        _client_handle(msg)

def _remember(msg):
    pid = msg.get("from")
    with S.lock:
        if msg["t"] == "state" and pid in S.players and isinstance(msg.get("state"), dict):
            S.players[pid]["state"] = msg["state"]
        elif msg["t"] == "avatar" and isinstance(msg.get("data"), unicode):
            S.avatars[pid] = {"hash": msg.get("hash"), "data": msg["data"]}

def _broadcast(msg, exclude=None):
    with S.lock:
        conns = [c for c in S.conns.values() if c.id != exclude and not c.pending]
    for c in conns:
        c.send(msg)

def _valid(msg):
    t = msg["t"]
    if t == "chat":
        return isinstance(msg.get("text"), unicode) and 0 < len(msg["text"]) <= 300
    if t == "avatar":
        return isinstance(msg.get("data"), unicode) and len(msg["data"]) <= 3 * 1024 * 1024
    return True

# -- host ----------------------------------------------------------------------

def host(port, name, game, password=""):
    leave()
    S.password = password or ""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("", port))           # raises if the port is taken
    srv.listen(8)
    with S.lock:
        S.session += 1
        S.server = srv
        S.role = "host"
        S.my_id = 0
        S.name = _clean_name(name)
        S.game = game
        S.players = {0: {"id": 0, "name": S.name, "game": game, "state": None}}
        S.avatars = {}
        S.conns = {}
        S.next_id = 1
    session = S.session
    _daemon(_accept_loop, srv, session)
    _daemon(_heartbeat, session)
    _event({"t": "hosting", "port": port})

def _accept_loop(srv, session):
    while S.session == session:
        try:
            sock, addr = srv.accept()
        except Exception:
            break
        with S.lock:
            if S.session != session:
                sock.close()
                break
            cid = S.next_id
            S.next_id += 1
            S.conns[cid] = Conn(sock, cid, session)

def _host_handle(conn, msg):
    t = msg["t"]
    cid = conn.id
    if conn.pending:
        if t != "hello":
            conn.close(quiet=True)
            return
        reason = None
        if msg.get("proto") != PROTO:
            reason = "different Multiplayer version"
        elif S.password and msg.get("password") != S.password:
            reason = "wrong password"
        elif len(S.players) >= MAX_PLAYERS:
            reason = "the game is full (%d players)" % MAX_PLAYERS
        if reason:
            conn.send({"t": "refused", "reason": reason})
            time.sleep(0.2)
            conn.close(quiet=True)
            return
        with S.lock:
            conn.pending = False
            conn.name = _clean_name(msg.get("name"))
            info = {"id": cid, "name": conn.name, "game": msg.get("game"), "state": None}
            S.players[cid] = info
            snapshot = [dict(p) for p in S.players.values()]
            avatars = list(S.avatars.items())
        conn.send({"t": "welcome", "id": cid, "players": snapshot, "host_game": S.game})
        for pid, a in avatars:
            conn.send({"t": "avatar", "from": pid, "hash": a["hash"], "data": a["data"]})
        _broadcast({"t": "join", "from": cid, "info": info}, exclude=cid)
        _event({"t": "join", "from": cid, "info": info})
        return
    msg["from"] = cid
    if t in BROADCAST:
        if not _valid(msg):
            return
        _remember(msg)
        _broadcast(msg, exclude=cid)
        _event(msg)
    elif t in TARGETED:
        to = msg.get("to")
        if to == 0:
            _event(msg)
            return
        with S.lock:
            c = S.conns.get(to)
        if c is not None and not c.pending:
            c.send(msg)
        elif t in ("gift", "money"):
            conn.send({"t": "gift_fail", "from": to, "to": cid, "ref": msg.get("ref"), "reason": "not online"})
    elif t == "bye":
        conn.close()

# -- client --------------------------------------------------------------------

def join(addr, port, name, game, password=""):
    leave()
    with S.lock:
        S.session += 1
        S.role = "connecting"
        S.name = _clean_name(name)
        S.game = game
    session = S.session
    def run():
        try:
            sock = socket.create_connection((addr, port), timeout=8)
        except Exception as e:
            if S.session == session:
                S.role = None
                _event({"t": "error", "text": "Could not connect to %s:%s (%s)" % (addr, port, e)})
            return
        if S.session != session:
            sock.close()
            return
        c = Conn(sock, 0, session)
        c.pending = False
        with S.lock:
            S.conns = {0: c}
            S.role = "client"
        c.send({"t": "hello", "proto": PROTO, "name": S.name, "game": game, "password": password or ""})
        _heartbeat(session)
    _daemon(run)

def _client_handle(msg):
    t = msg["t"]
    if t == "welcome":
        with S.lock:
            S.my_id = msg.get("id")
            S.host_game = msg.get("host_game")
            S.players = dict((p["id"], p) for p in msg.get("players", []) if isinstance(p, dict) and "id" in p)
        _event(msg)
    elif t == "refused":
        _event({"t": "error", "text": "The host refused: %s" % msg.get("reason")})
        leave(quiet=True)
    elif t == "join":
        info = msg.get("info")
        if isinstance(info, dict):
            with S.lock:
                S.players[msg.get("from")] = info
            _event(msg)
    elif t == "left":
        with S.lock:
            S.players.pop(msg.get("from"), None)
            S.avatars.pop(msg.get("from"), None)
        _event(msg)
    elif t in BROADCAST:
        if _valid(msg):
            _remember(msg)
            _event(msg)
    elif t in TARGETED:
        _event(msg)
    elif t == "host_closed":
        _event({"t": "disconnected", "text": "The host closed the game."})
        leave(quiet=True)

# -- both ----------------------------------------------------------------------

def _heartbeat(session):
    while S.session == session:
        time.sleep(5)
        now = time.time()
        with S.lock:
            conns = list(S.conns.values())
        for c in conns:
            if c.pending and now - c.born > 10:
                c.close(quiet=True)
            elif now - c.last > 25:
                c.close()
            else:
                c.send({"t": "ping"})

def _lost(conn):
    if conn.session != S.session:
        return
    if S.role == "host":
        with S.lock:
            S.conns.pop(conn.id, None)
            was = S.players.pop(conn.id, None)
            S.avatars.pop(conn.id, None)
        if was is not None and not conn.pending:
            _broadcast({"t": "left", "from": conn.id})
            _event({"t": "left", "from": conn.id, "name": was.get("name")})
    elif S.role in ("client", "connecting"):
        S.session += 1
        S.role = None
        S.conns = {}
        S.players = {}
        S.avatars = {}
        _event({"t": "disconnected", "text": "Lost the connection to the host."})

def send(msg):
    """From the game: True if it went out."""
    t = msg.get("t")
    if S.role == "host":
        msg["from"] = 0
        if t in BROADCAST:
            _remember(msg)
            _broadcast(msg)
            return True
        if t in TARGETED:
            with S.lock:
                c = S.conns.get(msg.get("to"))
            if c is not None and not c.pending:
                c.send(msg)
                return True
            return False
        return False
    if S.role == "client":
        with S.lock:
            c = S.conns.get(0)
            if t == "state" and S.my_id in S.players:
                S.players[S.my_id]["state"] = msg.get("state")
        if c is not None:
            c.send(msg)
            return True
    return False

def leave(quiet=False):
    with S.lock:
        role = S.role
        S.session += 1
        conns = list(S.conns.values())
        srv = S.server
        S.role = None
        S.server = None
        S.conns = {}
        S.players = {}
        S.avatars = {}
        S.my_id = None
    for c in conns:
        try:
            c.sock.sendall((json.dumps({"t": "host_closed" if role == "host" else "bye"}) + "\n").encode("utf-8"))
        except Exception:
            pass
        c.close(quiet=True)
    if srv is not None:
        try:
            srv.close()
        except Exception:
            pass
    if role and not quiet:
        _event({"t": "offline"})

def online():
    return S.role in ("host", "client")
'''

    def _load_net():
        m = sys.modules.get("_wb_mp_net")
        if m is not None and getattr(m, "NET_VERSION", None) == NET_VERSION:
            return m
        if m is not None:
            try:
                m.leave(quiet=True)
            except Exception:
                pass
        m = types.ModuleType(b"_wb_mp_net")
        code = compile(NET_SRC.encode("utf-8"), b"mp_net (Multiplayer)", b"exec")
        exec(code, m.__dict__)
        m.NET_VERSION = NET_VERSION
        sys.modules["_wb_mp_net"] = m
        return m

    net = _load_net()
