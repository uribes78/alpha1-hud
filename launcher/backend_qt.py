#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · backend_qt.py
#  Lanzador en abanico con Qt 6 + QML (qml/FanLauncher.qml).
#  Funciona con PyQt6 (paquetes de Ubuntu/Mint) o PySide6.
# ═══════════════════════════════════════════════════════════════════════════
from __future__ import annotations

import os
import queue
import signal
import sys

from alpha_core import (
    QML_FILE,
    CommandServer,
    I3Focus,
    _spawn,
    launch_desktop,
    search_apps,
    socket_path,
)

# Código de salida que indica «Qt no pudo arrancar; prueba otro backend».
UNAVAILABLE = 3


def _import_qt():
    try:  # PyQt6: paquetes python3-pyqt6* de Ubuntu / Mint
        from PyQt6.QtCore import QObject, QRect, QTimer, QUrl, pyqtSignal as Signal, pyqtSlot as Slot
        from PyQt6.QtGui import QGuiApplication, QRegion
        from PyQt6.QtQml import QQmlApplicationEngine
    except ImportError:  # PySide6 (pruebas / alternativa)
        from PySide6.QtCore import QObject, QRect, QTimer, QUrl, Signal, Slot
        from PySide6.QtGui import QGuiApplication, QRegion
        from PySide6.QtQml import QQmlApplicationEngine
    return QObject, QRect, QTimer, QUrl, Signal, Slot, QGuiApplication, QRegion, QQmlApplicationEngine


def run(cfg: dict) -> int:
    if not QML_FILE.is_file():
        sys.stderr.write(f"alpha-launcher: falta {QML_FILE}\n")
        return UNAVAILABLE

    try:
        (QObject, QRect, QTimer, QUrl, Signal, Slot, QGuiApplication, QRegion,
         QQmlApplicationEngine) = _import_qt()
    except ImportError as exc:
        sys.stderr.write(
            "alpha-launcher: faltan módulos Qt (PyQt6 o PySide6).\n"
            "  Instala: sudo apt install python3-pyqt6 python3-pyqt6.qtqml python3-pyqt6.qtquick "
            "qml6-module-qtquick qml6-module-qtquick-window qml6-module-qtqml qml6-module-qtqml-workerscript\n"
            f"  Detalle: {exc}\n"
        )
        return UNAVAILABLE

    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("alpha-launcher")
    app.setApplicationDisplayName("ALPHA-1 // GRID OS")
    app.setDesktopFileName("alpha-launcher")
    app.setQuitOnLastWindowClosed(False)

    # ── Geometría: el botón queda anclado; la ventana crece hacia el abanico
    anchor = str(cfg.get("anchor", "top-left")).strip().lower()
    centered = anchor == "top-center"
    sizes = cfg.get("sizes") if isinstance(cfg.get("sizes"), dict) else {}
    closed = int(sizes.get("closed", 112) or 112)
    exp_w, exp_h = sizes.get("top-center" if centered else "top-left", [720, 392] if centered else [376, 392])
    exp_w, exp_h = int(exp_w), int(exp_h)
    gap = int(cfg.get("edge_gap", 8) or 0)
    top_offset = int(cfg.get("top_offset", 36 + gap) or 0)

    def work_area():
        screen = app.primaryScreen()
        if screen is None:
            return QRect(0, 0, 1366, 768)
        return screen.availableGeometry()

    def rect_for(expanded: bool):
        """Rectángulo de la ventana cuando está cerrada (botón) o abierta.

        Cerrada: 112x112 en la esquina del panel (top-left) o centrada arriba,
        justo debajo de la barra (top_offset). Abierta: pantalla completa
        (modo overlay) para poder capturar clics fuera del panel.
        """
        avail = work_area()
        y = max(avail.y(), top_offset)
        if expanded:
            screen = app.primaryScreen()
            if screen is None:
                return QRect(0, 0, 1366, 768)
            g = screen.geometry()
            return QRect(g.x(), g.y(), g.width(), g.height())
        if centered:
            cx = avail.x() + avail.width() // 2
            return QRect(cx - closed // 2, y, closed, closed)
        return QRect(avail.x() + gap, y, closed, closed)

    def panel_rect():
        """Rectángulo del panel del abanico en coordenadas de pantalla."""
        avail = work_area()
        y = max(avail.y(), top_offset)
        if centered:
            cx = avail.x() + avail.width() // 2
            return QRect(cx - exp_w // 2, y, exp_w, exp_h)
        return QRect(avail.x() + gap, y, exp_w, exp_h)

    focus = I3Focus(lambda: inbox.put("close"))
    holder: dict = {}
    autohide = cfg.get("autohide", True) is not False
    # Auto-ocultado: «covered» = hay una ventana sobre el hueco del botón;
    # «expanded» = el abanico está abierto o plegándose.
    state = {"covered": False, "expanded": False}

    def apply_cover() -> None:
        """Oculta el botón si una ventana ocupa su sitio; si no, lo muestra."""
        win = holder.get("win")
        if win is None or state["expanded"]:
            return
        if state["covered"] and autohide:
            if win.isVisible():
                win.setVisible(False)
        elif not win.isVisible():
            win.setVisible(True)
            win.setGeometry(rect_for(False))

    def set_mask(win, region) -> None:
        """Aplica una máscara de entrada/visibilidad a la ventana (o la quita)."""
        try:
            win.setMask(region)
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"alpha-launcher: setMask falló: {exc}\n")

    def on_expand(expanded: bool) -> None:
        win = holder.get("win")
        if win is None:
            return
        try:
            state["expanded"] = bool(expanded)
            if expanded:
                if not win.isVisible():
                    win.setVisible(True)
                pr = panel_rect()
                for key, value in (
                    ("panelX", float(pr.x())),
                    ("panelY", float(pr.y())),
                    ("panelW", float(pr.width())),
                    ("panelH", float(pr.height())),
                ):
                    win.setProperty(key, value)
                win.setProperty("overlay", True)
                set_mask(win, QRegion())  # sin máscara en modo overlay
                win.setGeometry(rect_for(True))
            else:
                win.setProperty("overlay", False)
                set_mask(win, QRegion(0, 0, closed, closed, QRegion.RegionType.Ellipse))
                win.setGeometry(rect_for(False))
                # Tras plegar, devolver el foco a la ventana que lo tenía antes
                QTimer.singleShot(80, focus.restore)
                apply_cover()
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"alpha-launcher: setGeometry falló: {exc}\n")

    class Bridge(QObject):
        toggleRequested = Signal()
        openRequested = Signal()
        closeRequested = Signal()

        @Slot(bool)
        def setExpanded(self, expanded: bool) -> None:
            on_expand(bool(expanded))

        @Slot(str, str)
        def launch(self, kind: str, target: str) -> None:
            if kind == "desktop":
                launch_desktop(target)
            elif kind == "cmd":
                target = target.strip()
                if target:
                    _spawn(["/bin/sh", "-c", target])

        @Slot(str, result=str)
        def search(self, query: str) -> str:
            """Resultados de la búsqueda como JSON (lo lee FanLauncher.qml)."""
            import json
            return json.dumps(search_apps(cfg, query))

        @Slot()
        def quitApp(self) -> None:
            app.quit()

    inbox: "queue.Queue[str]" = queue.Queue()
    server = CommandServer(socket_path(), inbox)
    server.start()

    bridge = Bridge()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("AppConfig", cfg)
    engine.rootContext().setContextProperty("Launcher", bridge)
    engine.load(QUrl.fromLocalFile(str(QML_FILE)))
    roots = engine.rootObjects()
    if not roots:
        sys.stderr.write("alpha-launcher: no se pudo cargar FanLauncher.qml (¿faltan los qml6-module-*?)\n")
        server.stop()
        server.join(1.5)
        return UNAVAILABLE
    win = roots[0]
    holder["win"] = win
    win.setGeometry(rect_for(False))
    win.setTitle("ALPHA-1 // GRID OS")
    set_mask(win, QRegion(0, 0, closed, closed, QRegion.RegionType.Ellipse))
    try:
        if autohide:
            r0 = rect_for(False)
            focus.watch_cover((r0.x(), r0.y(), r0.width(), r0.height()),
                              lambda c: inbox.put("_cover:1" if c else "_cover:0"))
        focus.start(int(win.winId()))
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"alpha-launcher: i3 IPC desactivado: {exc}\n")

    # Algunos compositores (picom GLX bajo Xephyr) no pintan el primer buffer
    # de una ventana ARGB hasta que cambia su geometría. Un vaivén de 2 px al
    # arrancar fuerza ese refresco sin parpadeo perceptible.
    def initial_nudge() -> None:
        try:
            if win.width() != closed or win.height() != closed:
                return  # el usuario ya abrió el abanico
            r = rect_for(False)
            win.setGeometry(QRect(r.x(), r.y(), r.width() + 2, r.height() + 2))

            def restore() -> None:
                if win.width() == closed + 2 and win.height() == closed + 2:
                    win.setGeometry(rect_for(False))
            QTimer.singleShot(120, restore)
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"alpha-launcher: nudge falló: {exc}\n")

    QTimer.singleShot(700, initial_nudge)

    def poll_commands() -> None:
        while True:
            try:
                cmd = inbox.get_nowait()
            except queue.Empty:
                break
            if cmd in ("toggle", "menu"):
                bridge.toggleRequested.emit()
            elif cmd == "open":
                bridge.openRequested.emit()
            elif cmd == "close":
                bridge.closeRequested.emit()
            elif cmd == "quit":
                app.quit()
            elif cmd.startswith("_cover:"):
                state["covered"] = cmd.endswith("1")
                apply_cover()

    poller = QTimer()
    poller.setInterval(40)
    poller.timeout.connect(poll_commands)
    poller.start()

    def request_quit(*_args) -> None:
        app.quit()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, request_quit)
        except (ValueError, OSError):
            pass
    app.aboutToQuit.connect(server.stop)
    app.aboutToQuit.connect(focus.stop)

    rc = app.exec()
    server.stop()
    try:
        socket_path().unlink()
    except OSError:
        pass
    return int(rc)
