#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · autotile.py — mosaico automático para i3
#  Cada ventana nueva parte a la actual por su lado más largo (ancha -> la
#  nueva va al lado; alta -> la nueva va debajo), como en bspwm o Hyprland.
#  Así casi nunca hace falta Super+B / Super+V, que siguen funcionando.
#
#     autotile.py            arranca (lo lanza autostart.sh)
#     autotile.py toggle     lo activa o desactiva (Super+T)
#     autotile.py stop
#
#  Para no usarlo nunca, comenta su línea en scripts/autostart.sh.
# ═══════════════════════════════════════════════════════════════════════════
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

HEADER = "=6sII"
RUN_COMMAND, SUBSCRIBE, GET_TREE = 0, 2, 4
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/alpha-hud-{os.getuid()}") / "alpha-hud"
PIDFILE = RUNTIME / "autotile.pid"


def socket_path():
    path = os.environ.get("I3SOCK")
    if path and os.path.exists(path):
        return path
    try:
        out = subprocess.run(["i3", "--get-socketpath"], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def send(sock, mtype, payload=b""):
    sock.sendall(struct.pack(HEADER, b"i3-ipc", len(payload), mtype) + payload)


def recv(sock):
    def read(n):
        data = b""
        while len(data) < n:
            chunk = sock.recv(n - len(data))
            if not chunk:
                raise ConnectionError("i3 cerró la conexión")
            data += chunk
        return data
    _magic, length, mtype = struct.unpack(HEADER, read(14))
    return mtype, read(length)


def request(path, mtype, payload=b""):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(2)
        sock.connect(path)
        send(sock, mtype, payload)
        return json.loads(recv(sock)[1].decode("utf-8", "replace"))


def find_focused(node, parent=None, floating=False):
    floating = floating or node.get("type") == "floating_con"
    if node.get("focused"):
        return node, parent, floating
    for child in (node.get("nodes") or []) + (node.get("floating_nodes") or []):
        found = find_focused(child, node, floating)
        if found:
            return found
    return None


def retile(path):
    found = find_focused(request(path, GET_TREE))
    if not found:
        return
    node, parent, floating = found
    if floating or not node.get("window") or node.get("fullscreen_mode"):
        return
    if parent and parent.get("layout") in ("stacked", "tabbed"):
        return
    rect = node.get("rect") or {}
    wanted = "splitv" if rect.get("height", 0) > rect.get("width", 0) else "splith"
    # Si la ventana está sola en su contenedor se cambia el del padre al vuelo
    if parent and parent.get("layout") != wanted:
        request(path, RUN_COMMAND, ("split v" if wanted == "splitv" else "split h").encode())


def running_pid():
    try:
        pid = int(PIDFILE.read_text().strip())
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, ValueError):
        return None
    return pid if b"autotile.py" in cmdline else None


def notify(text):
    subprocess.run(["notify-send", "-a", "ALPHA-1", "-t", "1800", "-h", "string:x-dunst-stack-tag:alpha-autotile",
                    "MOSAICO AUTOMÁTICO", text], check=False)


def serve():
    if running_pid():
        return 0
    RUNTIME.mkdir(parents=True, exist_ok=True)
    PIDFILE.write_text(f"{os.getpid()}\n")
    signal.signal(signal.SIGTERM, lambda *_a: sys.exit(0))
    try:
        while True:
            path = socket_path()
            if not path:
                time.sleep(2)
                continue
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sub:
                    sub.connect(path)
                    send(sub, SUBSCRIBE, b'["window"]')
                    recv(sub)
                    while True:
                        _mtype, payload = recv(sub)
                        change = json.loads(payload.decode("utf-8", "replace")).get("change")
                        if change in ("focus", "new", "move", "close", "floating", "fullscreen_mode"):
                            retile(path)
            except (OSError, ConnectionError, ValueError):
                time.sleep(1.5)   # i3 se reinicia: reintenta
    finally:
        if running_pid() == os.getpid():
            PIDFILE.unlink(missing_ok=True)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    pid = running_pid()
    if cmd in ("stop", "toggle") and pid:
        os.kill(pid, signal.SIGTERM)
        if cmd == "toggle":
            notify("desactivado")
        return 0
    if cmd == "stop":
        return 0
    if cmd == "toggle":
        subprocess.Popen([sys.executable, __file__], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        notify("activado")
        return 0
    return serve()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
