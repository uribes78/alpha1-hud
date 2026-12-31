#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · alpha_core.py
#  Parte del lanzador que no depende del toolkit gráfico: socket de control,
#  arranque del daemon, lectura de config.json, lanzamiento de aplicaciones
#  y puente con i3 (foco). La usan backend_qt.py y backend_gtk.py.
# ═══════════════════════════════════════════════════════════════════════════
from __future__ import annotations

import json
import os
import queue
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ENTRY_FILE = BASE_DIR / "alpha_launcher.py"
QML_FILE = BASE_DIR / "qml" / "FanLauncher.qml"
CONFIG_FILE = Path(os.environ.get("ALPHA_LAUNCHER_CONFIG", str(BASE_DIR / "config.json")))

COMMANDS = ("toggle", "open", "close", "quit", "ping")
DEFAULT_CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "alpha-hud"


# ───────────────────────────────────────────────────────────────────────────
#  Socket: cliente y servidor
# ───────────────────────────────────────────────────────────────────────────
def socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime and os.path.isdir(runtime) and os.access(runtime, os.W_OK):
        return Path(runtime) / "alpha-launcher.sock"
    return Path("/tmp") / f"alpha-launcher-{os.getuid()}.sock"


def send_command(cmd: str, timeout: float = 1.0) -> bool:
    """Envía un comando al daemon. Devuelve True si respondió 'ok'."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(socket_path()))
            sock.sendall((cmd.strip().lower() + "\n").encode("utf-8"))
            return sock.recv(64).strip() == b"ok"
    except OSError:
        return False


class CommandServer(threading.Thread):
    """Hilo que escucha el socket Unix y encola los comandos recibidos."""

    daemon = True

    def __init__(self, path: Path, inbox: "queue.Queue[str]") -> None:
        super().__init__(name="alpha-launcher-socket")
        self.path = path
        self.inbox = inbox
        self._stop = threading.Event()
        self._sock: socket.socket | None = None

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._sock = srv
        try:
            srv.bind(str(self.path))
            os.chmod(self.path, 0o600)
            srv.listen(8)
            srv.settimeout(0.4)
        except OSError as exc:
            sys.stderr.write(f"alpha-launcher: no se pudo abrir {self.path}: {exc}\n")
            return

        while not self._stop.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.settimeout(0.5)
                try:
                    raw = conn.recv(256)
                except OSError:
                    raw = b""
                cmd = raw.decode("utf-8", "replace").strip().lower()
                if cmd:
                    self.inbox.put(cmd)
                try:
                    conn.sendall(b"ok\n")
                except OSError:
                    pass
        try:
            srv.close()
        except OSError:
            pass
        try:
            self.path.unlink()
        except OSError:
            pass


def wait_for_daemon(timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if send_command("ping", timeout=0.25):
            return True
        time.sleep(0.08)
    return False


def gui_python() -> str:
    override = os.environ.get("ALPHA_LAUNCHER_PYTHON")
    if override:
        return override
    system = Path("/usr/bin/python3")
    if system.exists():
        return str(system)
    return sys.executable or "python3"


def _spawn(argv: list[str], log_name: str = "launch.log") -> None:
    """Lanza un proceso desacoplado del daemon (sesión propia) con log."""
    log_file: object = subprocess.DEVNULL
    try:
        DEFAULT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        log_file = open(DEFAULT_CACHE_DIR / log_name, "ab")
    except OSError:
        log_file = subprocess.DEVNULL
    try:
        subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=log_file,
            start_new_session=True,
            close_fds=True,
        )
    except OSError as exc:
        sys.stderr.write(f"alpha-launcher: no se pudo lanzar {argv!r}: {exc}\n")
    finally:
        if log_file is not subprocess.DEVNULL:
            try:
                log_file.close()  # type: ignore[union-attr]
            except OSError:
                pass


def start_daemon_detached() -> bool:
    if send_command("ping", timeout=0.25):
        return True
    env = os.environ.copy()
    env["ALPHA_LAUNCHER_DAEMON"] = "1"
    log_file: object = subprocess.DEVNULL
    try:
        DEFAULT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        log_file = open(DEFAULT_CACHE_DIR / "launcher.log", "ab")
    except OSError:
        log_file = subprocess.DEVNULL
    try:
        subprocess.Popen(
            [gui_python(), str(ENTRY_FILE), "daemon", "--foreground"],
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=log_file,
            start_new_session=True,
            close_fds=True,
            env=env,
        )
    except OSError as exc:
        sys.stderr.write(f"alpha-launcher: no se pudo arrancar el daemon: {exc}\n")
        return False
    finally:
        if log_file is not subprocess.DEVNULL:
            try:
                log_file.close()  # type: ignore[union-attr]
            except OSError:
                pass
    return wait_for_daemon(6.0)


# ───────────────────────────────────────────────────────────────────────────
#  Lanzamiento de aplicaciones
# ───────────────────────────────────────────────────────────────────────────
def _desktop_dirs() -> list[Path]:
    home = Path.home()
    dirs = [
        Path(os.environ.get("XDG_DATA_HOME", str(home / ".local/share"))) / "applications",
        home / ".local/share/flatpak/exports/share/applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
    ]
    extra = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    for entry in extra.split(":"):
        if entry:
            dirs.append(Path(entry) / "applications")
    return dirs


def launch_desktop(app_id: str) -> None:
    """Lanza una app por su id .desktop con gtk-launch (o gio launch)."""
    app_id = app_id.strip()
    if not app_id:
        return
    gtk_launch = shutil.which("gtk-launch")
    if gtk_launch:
        _spawn([gtk_launch, app_id])
        return
    gio = shutil.which("gio")
    if gio:
        filename = app_id if app_id.endswith(".desktop") else app_id + ".desktop"
        for folder in _desktop_dirs():
            candidate = folder / filename
            if candidate.is_file():
                _spawn([gio, "launch", str(candidate)])
                return
    _spawn(["/bin/sh", "-c", f"gtk-launch {shlex.quote(app_id)}"])


# ───────────────────────────────────────────────────────────────────────────
#  Búsqueda (escribir con el abanico abierto)
# ───────────────────────────────────────────────────────────────────────────
SEARCH_LIMIT = 6
_installed_cache: list[dict] | None = None
_icon_rules: list | None = None


def _fold(text: str) -> str:
    """Minúsculas y sin acentos, para comparar."""
    import unicodedata
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _glyph_for(*names: str) -> str:
    """Glifo para una app instalada, con el mismo mapa que los escritorios de la barra."""
    global _icon_rules
    if _icon_rules is None:
        import re
        _icon_rules = []
        try:
            path = Path(__file__).resolve().parent.parent / "polybar" / "app-icons.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            for pattern, glyph in (data.get("apps") or {}).items():
                _icon_rules.append((re.compile(pattern, re.IGNORECASE), str(glyph)))
        except (OSError, ValueError, re.error):
            pass
    for name in names:
        for rx, glyph in _icon_rules:
            if name and rx.search(name):
                return glyph
    return "\uf2d0"


def installed_apps() -> list[dict]:
    """Aplicaciones con lanzador .desktop visible (se leen una vez por sesión)."""
    global _installed_cache
    if _installed_cache is not None:
        return _installed_cache
    lang = (os.environ.get("LANG") or "")[:2]
    apps, seen = [], set()
    for folder in _desktop_dirs():
        try:
            files = sorted(folder.glob("*.desktop"))
        except OSError:
            continue
        for path in files:
            if path.name in seen:
                continue
            seen.add(path.name)
            entry, section = {}, ""
            try:
                for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                    line = line.strip()
                    if line.startswith("["):
                        section = line
                    elif section == "[Desktop Entry]" and "=" in line:
                        key, value = line.split("=", 1)
                        entry.setdefault(key.strip(), value.strip())
            except OSError:
                continue
            if entry.get("Type", "Application") != "Application":
                continue
            if entry.get("NoDisplay", "").lower() == "true" or entry.get("Hidden", "").lower() == "true":
                continue
            name = entry.get(f"Name[{lang}]") or entry.get("Name")
            if not name:
                continue
            apps.append({"label": name, "desktop": path.name,
                         "glyph": _glyph_for(path.stem, entry.get("Icon", ""), entry.get("Name", "")),
                         "_extra": _fold(" ".join((entry.get("GenericName", ""), entry.get(f"GenericName[{lang}]", ""),
                                                   entry.get("Keywords", ""), path.stem)))})
    _installed_cache = apps
    return apps


def search_apps(cfg: dict, query: str, limit: int = SEARCH_LIMIT) -> list[dict]:
    """Apps que casan con lo escrito: primero las del abanico, luego el resto de instaladas."""
    q = _fold(query).strip()
    if not q:
        return []
    scored, seen_ids, seen_labels, configured = [], set(), set(), {}

    def rank(label: str, extra: str = "") -> int | None:
        name = _fold(label)
        if name.startswith(q):
            return 0
        if any(word.startswith(q) for word in name.replace("-", " ").split()):
            return 1
        if q in name:
            return 2
        if q in extra:
            return 3
        return None

    order = 0
    for cat in cfg.get("categories") or []:
        for app in (cat.get("apps") if isinstance(cat, dict) else None) or []:
            if not isinstance(app, dict):
                continue
            if app.get("desktop"):
                configured.setdefault(str(app["desktop"]).removesuffix(".desktop").lower(), app)
            r = rank(str(app.get("label", "")))
            order += 1
            if r is None or _fold(app.get("label", "")) in seen_labels:
                continue
            seen_labels.add(_fold(app.get("label", "")))
            if app.get("desktop"):
                seen_ids.add(str(app["desktop"]).removesuffix(".desktop").lower())
            scored.append((r, 0, order, app))
    for app in installed_apps():
        ident = app["desktop"].removesuffix(".desktop").lower()
        if ident in seen_ids or _fold(app["label"]) in seen_labels:
            continue
        r = rank(app["label"], app["_extra"])
        order += 1
        if r is None:
            continue
        seen_labels.add(_fold(app["label"]))
        # Si ya está en el abanico se enseña con su nombre y glifo de allí
        scored.append((r, 1, order, configured.get(ident, app)))
    scored.sort(key=lambda t: t[:3])
    out = []
    for *_x, app in scored[:limit]:
        item = {k: v for k, v in app.items() if not k.startswith("_")}
        label = str(item.get("label", ""))
        if len(label) > 18:                      # las etiquetas del abanico son cortas
            item["label"] = label[:17].rstrip() + "\u2026"
        out.append(item)
    return out


# ───────────────────────────────────────────────────────────────────────────
#  i3 IPC: recordar y devolver el foco
# ───────────────────────────────────────────────────────────────────────────
class I3Focus:
    """Puente mínimo con i3 IPC (solo stdlib) para devolver el foco al cerrar.

    i3 no restaura el foco por sí solo cuando una ventana flotante deja de
    estar activa (nuestro botón sigue mapeado siempre). Escuchamos los eventos
    ``window::focus`` para recordar la última ventana externa enfocada y, al
    plegar el abanico, devolvemos el foco a ella si seguimos siendo nosotros
    quienes lo tenemos. Si i3 no está disponible, todo esto se ignora.
    """

    _HEADER = "=6sII"
    _MSG_RUN_COMMAND = 0
    _MSG_GET_WORKSPACES = 1
    _MSG_SUBSCRIBE = 2
    _MSG_GET_TREE = 4
    _EVENT_WORKSPACE = 0x80000000
    _EVENT_WINDOW = 0x80000003

    def __init__(self, on_workspace_change=None) -> None:
        self.sock_path: str | None = os.environ.get("I3SOCK") or self._detect_socket()
        self.on_workspace_change = on_workspace_change
        self.own_id: int | None = None
        self.prev_id: int | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # Auto-ocultado: rectángulo del botón en pantalla y aviso de cambios
        self.cover_rect: tuple[int, int, int, int] | None = None
        self.on_cover_change = None
        self._covered: bool | None = None
        self._cover_timer: threading.Timer | None = None
        self._cover_lock = threading.Lock()

    @staticmethod
    def _detect_socket() -> str | None:
        try:
            out = subprocess.run(
                ["i3", "--get-socketpath"], capture_output=True, text=True, timeout=1.5
            )
        except (OSError, subprocess.SubprocessError):
            return None
        path = out.stdout.strip()
        return path if out.returncode == 0 and path else None

    @property
    def available(self) -> bool:
        return bool(self.sock_path) and os.path.exists(self.sock_path or "")

    def start(self, own_id: int) -> None:
        self.own_id = int(own_id)
        if self.available and self._thread is None:
            # Arranque: lo que esté enfocado ahora mismo es la ventana "previa"
            tree = self._get_tree()
            current = self._focused_window(tree) if tree else None
            if current and current != self.own_id:
                self.prev_id = current
            self._thread = threading.Thread(target=self._listen, name="i3-focus", daemon=True)
            self._thread.start()
            self._schedule_cover(0.3)

    def stop(self) -> None:
        self._stop.set()
        with self._cover_lock:
            if self._cover_timer is not None:
                self._cover_timer.cancel()

    # -- auto-ocultado -----------------------------------------------------
    def watch_cover(self, rect: tuple[int, int, int, int], callback) -> None:
        """Avisa con callback(True/False) cuando alguna ventana del escritorio
        visible pasa a ocupar (o deja libre) el rectángulo «rect» de pantalla."""
        self.cover_rect = tuple(int(v) for v in rect)  # type: ignore[assignment]
        self.on_cover_change = callback

    def _schedule_cover(self, delay: float = 0.12) -> None:
        if self.cover_rect is None or self.on_cover_change is None:
            return
        with self._cover_lock:
            if self._cover_timer is not None:
                self._cover_timer.cancel()
            timer = threading.Timer(delay, self._check_cover)
            timer.daemon = True
            self._cover_timer = timer
            timer.start()

    def _check_cover(self) -> None:
        covered = self.is_covered()
        if covered is None or covered == self._covered or self._stop.is_set():
            return
        self._covered = covered
        try:
            self.on_cover_change(covered)
        except Exception:  # noqa: BLE001
            pass

    def is_covered(self) -> bool | None:
        """¿Hay alguna ventana (que no sea el lanzador) sobre el hueco del botón?

        Se mira solo el escritorio visible en el monitor del botón. Devuelve
        None si i3 no responde.
        """
        if self.cover_rect is None:
            return None
        bx, by, bw, bh = self.cover_rect
        cx, cy = bx + bw // 2, by + bh // 2
        spaces = self._get_workspaces()
        tree = self._get_tree()
        if spaces is None or tree is None:
            return None
        name = None
        for ws in spaces:
            r = ws.get("rect") or {}
            inside = (r.get("x", 0) <= cx < r.get("x", 0) + r.get("width", 0)
                      and r.get("y", 0) <= cy < r.get("y", 0) + r.get("height", 0))
            if ws.get("visible") and inside:
                name = ws.get("name")
                break
        if name is None:
            name = next((ws.get("name") for ws in spaces if ws.get("focused")), None)
        workspace = self._find_workspace(tree, name)
        if workspace is None:
            return False
        stack = [workspace]
        while stack:
            node = stack.pop()
            wid = node.get("window")
            if wid and int(wid) != self.own_id:
                r = node.get("rect") or {}
                x, y, w, h = r.get("x", 0), r.get("y", 0), r.get("width", 0), r.get("height", 0)
                if x < bx + bw and bx < x + w and y < by + bh and by < y + h:
                    return True
            stack.extend(node.get("nodes") or [])
            stack.extend(node.get("floating_nodes") or [])
        return False

    # -- protocolo IPC -----------------------------------------------------
    def _connect(self) -> socket.socket:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(1.0)
        sock.connect(str(self.sock_path))
        return sock

    @classmethod
    def _send(cls, sock: socket.socket, mtype: int, payload: bytes = b"") -> None:
        sock.sendall(struct.pack(cls._HEADER, b"i3-ipc", len(payload), mtype) + payload)

    @staticmethod
    def _recv(sock: socket.socket) -> tuple[int, bytes]:
        header = b""
        while len(header) < 14:
            chunk = sock.recv(14 - len(header))
            if not chunk:
                raise ConnectionError("i3 IPC cerró la conexión")
            header += chunk
        magic, length, mtype = struct.unpack("=6sII", header)
        if magic != b"i3-ipc":
            raise ConnectionError("respuesta i3 IPC inválida")
        data = b""
        while len(data) < length:
            chunk = sock.recv(length - len(data))
            if not chunk:
                raise ConnectionError("respuesta i3 IPC truncada")
            data += chunk
        return mtype, data

    def _listen(self) -> None:
        while not self._stop.is_set():
            try:
                with self._connect() as sock:
                    sock.settimeout(None)
                    self._send(sock, self._MSG_SUBSCRIBE, b'["window","workspace"]')
                    self._recv(sock)  # respuesta {"success": true}
                    while not self._stop.is_set():
                        mtype, payload = self._recv(sock)
                        if mtype not in (self._EVENT_WINDOW, self._EVENT_WORKSPACE):
                            continue
                        try:
                            ev = json.loads(payload.decode("utf-8", "replace"))
                        except ValueError:
                            continue
                        # Cualquier cambio de ventanas o de escritorio puede
                        # tapar o destapar el botón: se recalcula (con retardo).
                        self._schedule_cover()
                        if ev.get("change") != "focus":
                            continue
                        if mtype == self._EVENT_WORKSPACE:
                            # El usuario cambió de escritorio: cerrar el abanico
                            if self.on_workspace_change is not None:
                                try:
                                    self.on_workspace_change()
                                except Exception:  # noqa: BLE001
                                    pass
                            continue
                        wid = (ev.get("container") or {}).get("window")
                        if wid and int(wid) != self.own_id:
                            self.prev_id = int(wid)
            except (OSError, ConnectionError, ValueError):
                if self._stop.wait(2.0):
                    break

    # -- operaciones -------------------------------------------------------
    def _get_tree(self) -> dict | None:
        try:
            with self._connect() as sock:
                self._send(sock, self._MSG_GET_TREE)
                _, data = self._recv(sock)
            tree = json.loads(data.decode("utf-8", "replace"))
        except (OSError, ConnectionError, ValueError):
            return None
        return tree if isinstance(tree, dict) else None

    @staticmethod
    def _focused_window(tree: dict) -> int | None:
        stack = [tree]
        while stack:
            node = stack.pop()
            if node.get("focused") and node.get("window"):
                return int(node["window"])
            stack.extend(node.get("nodes") or [])
            stack.extend(node.get("floating_nodes") or [])
        return None

    def _get_workspaces(self) -> list | None:
        try:
            with self._connect() as sock:
                self._send(sock, self._MSG_GET_WORKSPACES)
                _, data = self._recv(sock)
            spaces = json.loads(data.decode("utf-8", "replace"))
        except (OSError, ConnectionError, ValueError):
            return None
        if not isinstance(spaces, list):
            return None
        return [ws for ws in spaces if isinstance(ws, dict)]

    @staticmethod
    def _find_workspace(tree: dict, name: str | None) -> dict | None:
        if name is None:
            return None
        stack = [tree]
        while stack:
            node = stack.pop()
            if node.get("type") == "workspace" and node.get("name") == name:
                return node
            stack.extend(node.get("nodes") or [])
            stack.extend(node.get("floating_nodes") or [])
        return None

    def _focused_workspace(self) -> str | None:
        for ws in self._get_workspaces() or []:
            if ws.get("focused"):
                name = ws.get("name")
                return str(name) if name is not None else None
        return None

    @staticmethod
    def _workspace_windows(tree: dict, name: str | None) -> set[int]:
        if name is None:
            return set()
        workspace = None
        stack = [tree]
        while stack:
            node = stack.pop()
            if node.get("type") == "workspace" and node.get("name") == name:
                workspace = node
                break
            stack.extend(node.get("nodes") or [])
            stack.extend(node.get("floating_nodes") or [])
        ids: set[int] = set()
        if workspace is None:
            return ids
        stack = [workspace]
        while stack:
            node = stack.pop()
            if node.get("window"):
                ids.add(int(node["window"]))
            stack.extend(node.get("nodes") or [])
            stack.extend(node.get("floating_nodes") or [])
        return ids

    def restore(self) -> None:
        """Si el lanzador sigue teniendo el foco, devuélvelo a la ventana previa.

        Solo se hace si la ventana previa está en el mismo escritorio que el
        lanzador; así no saltamos de escritorio si el usuario cambió de uno.
        """
        prev = self.prev_id
        if not prev or prev == self.own_id:
            return
        tree = self._get_tree()
        if tree is None or self._focused_window(tree) != self.own_id:
            return
        if prev not in self._workspace_windows(tree, self._focused_workspace()):
            return
        try:
            with self._connect() as sock:
                cmd = f'[id="{prev}"] focus'.encode("utf-8")
                self._send(sock, self._MSG_RUN_COMMAND, cmd)
                self._recv(sock)
        except (OSError, ConnectionError, ValueError):
            pass


# ───────────────────────────────────────────────────────────────────────────
#  Configuración
# ───────────────────────────────────────────────────────────────────────────
def load_config() -> dict:
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"alpha-launcher: config inválida ({CONFIG_FILE}): {exc}\n")
        return {}


def desktop_exists(app_id: str) -> bool:
    """¿Existe el .desktop indicado en alguna carpeta de aplicaciones?"""
    app_id = app_id.strip()
    if not app_id:
        return False
    filename = app_id if app_id.endswith(".desktop") else app_id + ".desktop"
    return any((folder / filename).is_file() for folder in _desktop_dirs())


def command_exists(cmd: str) -> bool:
    """¿Existe el ejecutable de una orden de shell (su primera palabra)?"""
    try:
        words = shlex.split(cmd)
    except ValueError:
        return True  # orden compleja: no la juzgamos
    # Salta asignaciones de entorno tipo VAR=valor al principio
    while words and "=" in words[0] and not words[0].startswith(("/", "~", ".")):
        words.pop(0)
    if not words:
        return False
    exe = os.path.expanduser(os.path.expandvars(words[0]))
    if os.sep in exe:
        return os.path.isfile(exe) and os.access(exe, os.X_OK)
    return shutil.which(exe) is not None


def app_available(app: object) -> bool:
    if not isinstance(app, dict):
        return False
    if app.get("desktop"):
        return desktop_exists(str(app["desktop"]))
    if app.get("cmd"):
        return command_exists(str(app["cmd"]))
    return False


def filter_config(cfg: dict) -> dict:
    """Quita las apps que no están instaladas y las categorías que quedan vacías.

    Se desactiva con "hide_missing": false en config.json. Lo ocultado se
    anota en stderr (launcher.log) para que sea fácil saber por qué falta algo.
    """
    cats = cfg.get("categories")
    if not isinstance(cats, list):
        cfg["categories"] = []
        return cfg
    if cfg.get("hide_missing", True) is False:
        return cfg
    kept = []
    for cat in cats:
        if not isinstance(cat, dict):
            continue
        apps = cat.get("apps") if isinstance(cat.get("apps"), list) else []
        present = [a for a in apps if app_available(a)]
        hidden = [str(a.get("label", "?")) for a in apps if isinstance(a, dict) and a not in present]
        if hidden:
            sys.stderr.write(
                f"alpha-launcher: {cat.get('label', '?')}: no instaladas, ocultas: {', '.join(hidden)}\n"
            )
        if present:
            new_cat = dict(cat)
            new_cat["apps"] = present
            kept.append(new_cat)
    cfg["categories"] = kept
    return cfg


def choose_backend(cfg: dict) -> tuple[str, bool]:
    """Devuelve (backend, automático). backend es "qt" o "gtk".

    Orden de preferencia: variable ALPHA_LAUNCHER_BACKEND, clave "backend" de
    config.json y, con "auto", Qt si está instalado y si no GTK 3.
    """
    wanted = (os.environ.get("ALPHA_LAUNCHER_BACKEND") or str(cfg.get("backend", "auto"))).strip().lower()
    if wanted in ("qt", "qml", "qt6"):
        return "qt", False
    if wanted in ("gtk", "gtk3"):
        return "gtk", False
    import importlib.util

    def has(module: str) -> bool:
        try:
            return importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            return False

    if has("PyQt6.QtQml") or has("PySide6.QtQml"):
        return "qt", True
    return "gtk", True
