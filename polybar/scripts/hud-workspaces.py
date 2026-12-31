#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · hud-workspaces.py
#  Módulo de escritorios para Polybar (custom/script con tail = true).
#  Muestra cada escritorio con los iconos de las aplicaciones que tiene
#  abiertas:   01     02     03 
#  El activo va en cian y subrayado, los urgentes en rojo; clic para ir.
#  También enseña el modo de i3 cuando no es el normal (p. ej. RESIZE).
#
#  Los iconos por aplicación están en polybar/app-icons.json (expresión
#  regular sobre la clase de la ventana -> glifo de Nerd Font).
#  Con varios monitores, cada barra enseña solo sus escritorios ($MONITOR).
# ═══════════════════════════════════════════════════════════════════════════
import json
import os
import re
import select
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ICONS_FILE = HERE.parent / "app-icons.json"
MONITOR = os.environ.get("MONITOR", "")
MAX_ICONS = 4

CYAN, ICE, STEEL, DIM, RED, AMBER, BG = "#52e3ff", "#e8f7ff", "#8fb3c4", "#567383", "#ff4d5e", "#ffb454", "#070d12"
HEADER = "=6sII"
RUN_COMMAND, GET_WORKSPACES, SUBSCRIBE, GET_TREE = 0, 1, 2, 4


def load_icons():
    try:
        data = json.loads(ICONS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    rules = []
    for pattern, glyph in (data.get("apps") or {}).items():
        try:
            rules.append((re.compile(pattern, re.IGNORECASE), str(glyph)))
        except re.error:
            continue
    return rules, str(data.get("default", "\uf2d0"))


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
    magic, length, mtype = struct.unpack(HEADER, read(14))
    if magic != b"i3-ipc":
        raise ConnectionError("respuesta inválida")
    return mtype, read(length)


def query(path, mtype):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(2)
        sock.connect(path)
        send(sock, mtype)
        return json.loads(recv(sock)[1].decode("utf-8", "replace"))


def classes_by_workspace(tree):
    """{nombre del escritorio: [clases de ventana en orden]}"""
    result = {}

    def walk(node, ws):
        if node.get("type") == "workspace":
            ws = node.get("name")
            result.setdefault(ws, [])
        if node.get("window") and ws is not None:
            cls = (node.get("window_properties") or {}).get("class") or ""
            if cls.lower() not in ("alpha-launcher", "alpha-panel", "polybar"):
                result[ws].append(cls)
        for child in (node.get("nodes") or []) + (node.get("floating_nodes") or []):
            walk(child, ws)

    walk(tree, None)
    return result


def render(path, rules, default_icon, mode):
    spaces = query(path, GET_WORKSPACES)
    apps = classes_by_workspace(query(path, GET_TREE))
    parts = []
    for ws in sorted(spaces, key=lambda w: (w.get("num", -1) < 0, w.get("num", 0), str(w.get("name")))):
        if MONITOR and ws.get("output") != MONITOR:
            continue
        name = str(ws.get("name", "?"))
        icons = []
        for cls in apps.get(name, []):
            glyph = next((g for rx, g in rules if rx.search(cls)), default_icon)
            if glyph not in icons:
                icons.append(glyph)
        shown = icons[:MAX_ICONS]
        text = name + ("  " + " ".join(shown) if shown else "") + ("…" if len(icons) > MAX_ICONS else "")
        if ws.get("urgent"):
            style = f"%{{F{RED}}}%{{u{RED}}}%{{+u}}"
        elif ws.get("focused"):
            style = f"%{{F{CYAN}}}%{{u{CYAN}}}%{{+u}}%{{T2}}"
        elif ws.get("visible"):
            style = f"%{{F{ICE}}}"
        else:
            style = f"%{{F{STEEL if shown else DIM}}}"
        target = f"number {ws['num']}" if ws.get("num", -1) >= 0 else f'"{name}"'
        cmd = f"i3-msg -q workspace {target}".replace(":", "\\:")
        parts.append(f"%{{A1:{cmd}:}}{style} {text} %{{T-}}%{{-u}}%{{F-}}%{{A}}")
    line = " ".join(parts)
    if mode and mode != "default":
        line += f"  %{{B{AMBER}}}%{{F{BG}}}%{{T2}} {mode.upper()} %{{T-}}%{{F-}}%{{B-}}"
    return line


def main():
    rules, default_icon = load_icons()
    last = None
    while True:
        path = socket_path()
        if not path:
            time.sleep(2)
            continue
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sub:
                sub.connect(path)
                send(sub, SUBSCRIBE, b'["workspace","window","mode"]')
                recv(sub)
                mode = "default"
                dirty = True
                while True:
                    if dirty:
                        line = render(path, rules, default_icon, mode)
                        if line != last:
                            sys.stdout.write(line + "\n")
                            sys.stdout.flush()
                            last = line
                        dirty = False
                    # Espera un evento y agrupa los que lleguen seguidos (50 ms)
                    select.select([sub], [], [])
                    while select.select([sub], [], [], 0.05)[0]:
                        mtype, payload = recv(sub)
                        if mtype == 0x80000002:  # evento «mode»
                            try:
                                mode = json.loads(payload.decode("utf-8", "replace")).get("change", "default")
                            except ValueError:
                                pass
                        dirty = True
        except (OSError, ConnectionError, ValueError, KeyError):
            time.sleep(1.5)  # i3 se está reiniciando: reintenta


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
