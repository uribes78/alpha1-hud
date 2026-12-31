#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · alpha_launcher.py
#  Botón flotante + abanico de categorías. Punto de entrada y CLI.
#
#  Uso:
#      alpha_launcher.py daemon | start | toggle | open | close | status | quit
#
#  · Un único proceso persistente (daemon) con una ventana transparente.
#    Cerrado ocupa 112x112 px (el botón); al abrirse pasa a pantalla
#    completa transparente (overlay) con el panel del abanico en su ancla.
#    Un clic fuera del panel (o Esc) lo cierra.
#  · Se controla por un socket Unix ($XDG_RUNTIME_DIR/alpha-launcher.sock,
#    o /tmp/alpha-launcher-$UID.sock). Así lo usan Polybar, i3 y el CLI.
#  · Dos interfaces equivalentes que leen el mismo config.json:
#        backend_qt.py   Qt 6 + QML (PyQt6 o PySide6)
#        backend_gtk.py  GTK 3 + cairo (PyGObject; viene de serie en Mint/Ubuntu)
#    Se elige con "backend": "auto" | "qt" | "gtk" en config.json o con la
#    variable ALPHA_LAUNCHER_BACKEND. Con "auto" se usa Qt si está instalado
#    y, si no, GTK.
# ═══════════════════════════════════════════════════════════════════════════
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from alpha_core import (  # noqa: E402
    choose_backend,
    filter_config,
    load_config,
    send_command,
    start_daemon_detached,
)


def run_daemon() -> int:
    # Marca interna del arranque desacoplado: no debe heredarla lo que lance
    # el abanico (en una terminal abierta desde él, «alpha-launcher daemon»
    # se quedaría en primer plano).
    os.environ.pop("ALPHA_LAUNCHER_DAEMON", None)
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        sys.stderr.write("alpha-launcher: no hay DISPLAY (¿sesión gráfica activa?)\n")
        return 1
    if send_command("ping", timeout=0.25):
        return 0  # ya hay un daemon

    cfg = filter_config(load_config())
    backend, automatic = choose_backend(cfg)

    if backend == "qt":
        import backend_qt

        sys.stderr.write("alpha-launcher: backend Qt/QML\n")
        sys.stderr.flush()
        rc = backend_qt.run(cfg)
        if rc != backend_qt.UNAVAILABLE:
            return rc
        if not automatic:
            return 1
        # Qt no arrancó (faltan módulos QML…): reintenta con GTK en un proceso limpio.
        sys.stderr.write("alpha-launcher: Qt no disponible; usando el backend GTK\n")
        sys.stderr.flush()
        env = os.environ.copy()
        env["ALPHA_LAUNCHER_BACKEND"] = "gtk"
        os.execve(sys.executable, [sys.executable, str(Path(__file__).resolve()), "daemon", "--foreground"], env)

    import backend_gtk

    return backend_gtk.run(cfg)


# ───────────────────────────────────────────────────────────────────────────
#  CLI
# ───────────────────────────────────────────────────────────────────────────
USAGE = """ALPHA-1 HUD · lanzador en abanico

Uso: alpha-launcher [comando]
  daemon | start   arranca el proceso en segundo plano (si no está activo)
  daemon --foreground   ejecuta el proceso en primer plano (para autostart/debug)
  toggle           abre o cierra el abanico (por defecto)
  open | close     abre o cierra el abanico
  status           devuelve 0 si el daemon está activo, 1 si no
  quit             detiene el daemon
  restart          reinicia el daemon (relee config.json)
"""


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("-h", "--help", "help"):
        sys.stdout.write(USAGE)
        return 0
    if args and args[0] in ("-v", "--version"):
        sys.stdout.write("alpha-launcher 1.0 (ALPHA-1 HUD)\n")
        return 0
    cmd = (args[0] if args else "toggle").strip().lower()

    if cmd in ("daemon", "serve", "start"):
        if "--foreground" in args[1:] or os.environ.get("ALPHA_LAUNCHER_DAEMON") == "1":
            return run_daemon()
        # Por defecto «daemon» se desacopla y vuelve en cuanto el socket responde.
        if start_daemon_detached():
            return 0
        sys.stderr.write("alpha-launcher: no se pudo arrancar el daemon (revisa ~/.cache/alpha-hud/launcher.log)\n")
        return 1

    if cmd == "status":
        return 0 if send_command("ping", timeout=0.4) else 1

    if cmd == "quit":
        send_command("quit", timeout=0.6)
        return 0

    if cmd in ("restart", "reload"):
        send_command("quit", timeout=0.6)
        for _ in range(40):  # espera a que el daemon anterior suelte el socket
            if not send_command("ping", timeout=0.2):
                break
            time.sleep(0.1)
        return 0 if start_daemon_detached() else 1

    if cmd in ("toggle", "menu", "open", "close"):
        if cmd == "menu":
            cmd = "toggle"
        if not send_command(cmd):
            if not start_daemon_detached():
                sys.stderr.write("alpha-launcher: no se pudo arrancar el daemon (revisa ~/.cache/alpha-hud/launcher.log)\n")
                return 1
            if not send_command(cmd):
                sys.stderr.write("alpha-launcher: el daemon no respondió al comando\n")
                return 1
        return 0

    sys.stderr.write(f"alpha-launcher: comando desconocido '{cmd}'\n\n{USAGE}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
