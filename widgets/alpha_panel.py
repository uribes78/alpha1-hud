#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · alpha_panel.py
#  Paneles flotantes del tema (GTK 3, sin dependencias extra):
#
#      alpha-panel control    centro de control + notificaciones
#      alpha-panel calendar   reloj y calendario
#      alpha-panel close      cierra el panel abierto
#
#  Repetir la orden cierra el panel (conmutador), y pedir el otro panel lo
#  cambia. Se cierra también con Esc o al perder el foco. No queda ningún
#  proceso en segundo plano: al cerrarse el panel, el programa termina.
#
#  Centro de control:
#    · Interruptores: Wi-Fi, Bluetooth, no molestar, luz nocturna, silencio,
#      micrófono
#    · Deslizadores de volumen y brillo
#    · Reproductor (si hay alguno activo: playerctl)
#    · Sistema: CPU, memoria, disco, batería, red
#    · Historial de notificaciones (dunst) con «borrar todo»
# ═══════════════════════════════════════════════════════════════════════════
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("GDK_BACKEND", "x11")

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

APP_ID = "com.alpha1.Panel"
FONT = "JetBrainsMono Nerd Font"
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "alpha-hud"
NIGHT_FILE = CACHE_DIR / "nightlight"
NIGHT_GAMMA = "1.0:0.86:0.68"

BAR_BOTTOM = 50      # px desde arriba donde termina la barra flotante
EDGE = 12            # separación con el borde de la pantalla
CONTROL_WIDTH = 384
CALENDAR_WIDTH = 316

# Glifos (Nerd Font)
G = {
    "wifi": "\uf1eb", "bt": "\uf293", "dnd": "\uf1f6", "bell": "\uf0f3", "night": "\uf186",
    "vol": "\uf028", "mute": "\uf026", "mic": "\uf130", "micoff": "\uf131", "sun": "\uf185",
    "prev": "\uf048", "play": "\uf04b", "pause": "\uf04c", "next": "\uf051", "power": "\uf011",
    "trash": "\uf1f8", "close": "\uf00d", "cpu": "\uf2db", "ram": "\uf1c0", "disk": "\uf0a0",
    "bat": "\uf240", "net": "\uf0ac", "lock": "\uf023", "music": "\uf001", "cog": "\uf013",
}

# Sonido, energía y pantallas comparten código con los menús de rofi
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
try:
    import hudtool
except Exception:  # noqa: BLE001 - sin el script, esas filas simplemente no aparecen
    hudtool = None

CSS = f"""
* {{
    font-family: "{FONT}";
    font-size: 10pt;
    color: #e8f7ff;
    outline-width: 0;
    -gtk-icon-style: symbolic;
}}
window {{ background-color: #070d12; }}
.root {{ padding: 16px; }}
.title {{ font-size: 11pt; font-weight: bold; letter-spacing: 2px; }}
.accent {{ color: #52e3ff; }}
.dim {{ color: #567383; }}
.steel {{ color: #8fb3c4; }}
.small {{ font-size: 8pt; letter-spacing: 1px; }}
.section {{ font-size: 8pt; font-weight: bold; letter-spacing: 2px; color: #2b93ad; margin-top: 4px; }}
.rule {{ background-color: #1c3340; min-height: 1px; }}

button {{
    background-image: none; background-color: #0b141b;
    border: 1px solid #1c3340; border-radius: 9px; box-shadow: none; text-shadow: none;
    padding: 6px 10px; min-height: 0; min-width: 0;
}}
button:hover {{ border-color: #2b93ad; background-color: #0f1d27; }}
button:active {{ background-color: #142a36; }}
button.flat {{ border-color: transparent; background-color: transparent; padding: 4px 8px; }}
button.flat:hover {{ background-color: #0f1d27; border-color: #1c3340; }}

button.device {{ padding: 5px 8px; }}
button.profile {{ padding: 7px 4px; }}
button.profile.on {{ background-color: rgba(82, 227, 255, 0.16); border-color: #52e3ff; }}
button.profile.on label {{ color: #e8f7ff; }}
button.toggle {{ padding: 9px 10px; }}
button.toggle .glyph {{ font-size: 13pt; color: #8fb3c4; }}
button.toggle .name {{ font-size: 9pt; font-weight: bold; letter-spacing: 1px; }}
button.toggle .state {{ font-size: 8pt; color: #567383; }}
button.toggle.on {{ background-color: rgba(82, 227, 255, 0.16); border-color: #52e3ff; }}
button.toggle.on .glyph {{ color: #52e3ff; }}
button.toggle.on .state {{ color: #8fb3c4; }}

.glyph {{ font-size: 12pt; }}
.big-glyph {{ font-size: 13pt; color: #52e3ff; }}

scale {{ padding: 6px 0; }}
scale trough {{ background-color: #1c3340; border: none; border-radius: 4px; min-height: 6px; }}
scale highlight {{ background-color: #52e3ff; border: none; border-radius: 4px; }}
scale slider {{
    background-image: none; background-color: #e8f7ff; border: 2px solid #52e3ff;
    border-radius: 8px; min-width: 12px; min-height: 12px; margin: -5px; box-shadow: none;
}}
levelbar trough {{ background-color: #1c3340; border: none; border-radius: 3px; min-height: 5px; padding: 0; }}
levelbar block.filled {{ background-color: #52e3ff; border: none; border-radius: 3px; min-height: 5px; }}
levelbar.warn block.filled {{ background-color: #ffb454; }}
levelbar.alert block.filled {{ background-color: #ff4d5e; }}
levelbar block.empty {{ background-color: transparent; border: none; }}

.card {{ background-color: #0b141b; border: 1px solid #1c3340; border-radius: 9px; padding: 9px 11px; }}
.card.critical {{ border-color: #ff4d5e; }}
.card .app {{ font-size: 8pt; font-weight: bold; letter-spacing: 1px; color: #2b93ad; }}
.card .summary {{ font-weight: bold; }}
.card .body {{ color: #8fb3c4; font-size: 9pt; }}
scrolledwindow, viewport, list {{ background-color: transparent; border: none; }}
scrollbar {{ background-color: transparent; border: none; }}
scrollbar slider {{ background-color: #1c3340; border-radius: 4px; min-width: 4px; }}

.clock {{ font-size: 30pt; font-weight: bold; color: #52e3ff; letter-spacing: 2px; }}
.date {{ font-size: 9pt; letter-spacing: 2px; color: #8fb3c4; }}
calendar {{
    background-color: transparent; border: none; padding: 4px; color: #e8f7ff; font-size: 10pt;
}}
calendar.header {{ color: #52e3ff; font-weight: bold; }}
calendar.button {{ color: #2b93ad; }}
calendar.button:hover {{ color: #52e3ff; }}
calendar.highlight {{ color: #2b93ad; font-weight: bold; }}
calendar:indeterminate {{ color: #2a4350; }}
calendar:selected {{ background-color: #52e3ff; color: #070d12; border-radius: 6px; }}
"""


# ───────────────────────────────────────────────────────────────────────────
#  Utilidades de sistema (todas toleran que falte la herramienta)
# ───────────────────────────────────────────────────────────────────────────
def run(argv: list[str], timeout: float = 2.0) -> str:
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def fire(argv: list[str]) -> None:
    """Lanza una orden sin esperar su resultado."""
    try:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def in_thread(work, done) -> None:
    """Ejecuta work() fuera del hilo gráfico y entrega el resultado a done()."""
    def target() -> None:
        try:
            result = work()
        except Exception:  # noqa: BLE001
            result = None
        GLib.idle_add(lambda: (done(result), False)[1])
    threading.Thread(target=target, daemon=True).start()


# -- audio ------------------------------------------------------------------
def volume_state() -> tuple[int, bool]:
    vol = run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
    pct = 0
    for word in vol.replace("/", " ").split():
        if word.endswith("%"):
            try:
                pct = int(word[:-1])
            except ValueError:
                pct = 0
            break
    muted = "yes" in run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"]).lower() \
        or "sí" in run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"]).lower()
    return pct, muted


def mic_muted() -> bool:
    out = run(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"]).lower()
    return "yes" in out or "sí" in out


# -- brillo -----------------------------------------------------------------
def backlight_dir() -> Path | None:
    base = Path("/sys/class/backlight")
    if base.is_dir():
        for d in sorted(base.iterdir()):
            if (d / "brightness").is_file() and (d / "max_brightness").is_file():
                return d
    return None


def brightness_pct() -> int | None:
    d = backlight_dir()
    if d is None:
        return None
    try:
        cur = int((d / "brightness").read_text().strip())
        mx = max(1, int((d / "max_brightness").read_text().strip()))
    except (OSError, ValueError):
        return None
    return round(cur * 100 / mx)


def set_brightness(pct: int) -> None:
    d = backlight_dir()
    if d is None:
        return
    try:
        mx = max(1, int((d / "max_brightness").read_text().strip()))
    except (OSError, ValueError):
        return
    value = max(max(1, mx // 100), min(mx, round(mx * pct / 100)))
    # logind funciona sin permisos extra; brightnessctl como alternativa
    try:
        ok = subprocess.run(
            ["busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1/session/auto",
             "org.freedesktop.login1.Session", "SetBrightness", "ssu", "backlight", d.name, str(value)],
            capture_output=True, timeout=2).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    if not ok and have("brightnessctl"):
        fire(["brightnessctl", "set", str(value)])


# -- red y radios -----------------------------------------------------------
def rfkill_blocked(kind: str) -> bool | None:
    """True si todos los dispositivos de ese tipo están bloqueados; None si no hay."""
    states = []
    base = Path("/sys/class/rfkill")
    if base.is_dir():
        for d in base.iterdir():
            try:
                if (d / "type").read_text().strip() == kind:
                    states.append((d / "soft").read_text().strip() == "1")
            except OSError:
                continue
    return all(states) if states else None


def wifi_state() -> tuple[bool | None, str]:
    blocked = rfkill_blocked("wlan")
    if blocked is None:
        return None, "sin adaptador"
    if blocked:
        return False, "apagado"
    name = ""
    for line in run(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active"]).splitlines():
        parts = line.rsplit(":", 1)
        if len(parts) == 2 and "wireless" in parts[1]:
            name = parts[0].replace("\\:", ":")
            break
    return True, name or "sin conexión"


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # no envía nada: solo elige la interfaz de salida
            return s.getsockname()[0]
    except OSError:
        return "sin red"


# -- luz nocturna: la lógica (y el horario) está en scripts/hudtool.py -------
def night_on() -> bool:
    return NIGHT_FILE.exists()


def set_night(on: bool) -> None:
    hud = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "alpha-hud"
    fire([str(hud / "scripts" / "hudtool.py"), "night", "on" if on else "off"])
    try:   # el archivo de estado se toca ya, para que el interruptor responda al instante
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        NIGHT_FILE.write_text("on\n") if on else NIGHT_FILE.unlink(missing_ok=True)
    except OSError:
        pass


# -- notificaciones (dunst) -------------------------------------------------
def dnd_on() -> bool:
    return run(["dunstctl", "is-paused"]) == "true"


def notification_history() -> list[dict]:
    raw = run(["dunstctl", "history"], timeout=3)
    if not raw:
        return []
    try:
        data = json.loads(raw)["data"][0]
    except (ValueError, KeyError, IndexError, TypeError):
        return []
    items = []
    for entry in data:
        def field(key: str, default=""):
            value = entry.get(key)
            return value.get("data", default) if isinstance(value, dict) else default
        items.append({
            "id": field("id", 0),
            "app": str(field("appname")),
            "summary": str(field("summary")),
            "body": str(field("body")),
            "urgency": str(field("urgency", "NORMAL")).upper(),
            "timestamp": field("timestamp", 0),
        })
    return items


def age_text(timestamp_us) -> str:
    """dunst da el instante en microsegundos desde el arranque del equipo."""
    try:
        seconds = time.clock_gettime(time.CLOCK_BOOTTIME) - int(timestamp_us) / 1_000_000
    except (ValueError, OSError, TypeError):
        return ""
    if seconds < 0:
        return ""
    if seconds < 60:
        return "ahora"
    if seconds < 3600:
        return f"hace {int(seconds // 60)} min"
    if seconds < 86400:
        return f"hace {int(seconds // 3600)} h"
    return f"hace {int(seconds // 86400)} d"


# -- sistema ----------------------------------------------------------------
def cpu_times() -> tuple[int, int]:
    try:
        parts = Path("/proc/stat").read_text().splitlines()[0].split()[1:]
        values = [int(v) for v in parts]
    except (OSError, ValueError, IndexError):
        return 0, 0
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return idle, sum(values)


def mem_pct() -> int:
    info = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            info[key] = int(rest.split()[0])
    except (OSError, ValueError, IndexError):
        return 0
    total = info.get("MemTotal", 0)
    return round((total - info.get("MemAvailable", 0)) * 100 / total) if total else 0


def battery() -> tuple[int, str] | None:
    base = Path("/sys/class/power_supply")
    if base.is_dir():
        for d in sorted(base.iterdir()):
            if d.name.startswith("BAT") or d.name == "battery":
                try:
                    return int((d / "capacity").read_text().strip()), (d / "status").read_text().strip()
                except (OSError, ValueError):
                    continue
    return None


def uptime_text() -> str:
    try:
        seconds = float(Path("/proc/uptime").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return ""
    hours, minutes = int(seconds // 3600), int(seconds % 3600 // 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"


# ───────────────────────────────────────────────────────────────────────────
#  Piezas de interfaz
# ───────────────────────────────────────────────────────────────────────────
def label(text: str = "", *classes: str, xalign: float = 0.0, ellipsize: bool = False,
          wrap: bool = False, markup: bool = False) -> Gtk.Label:
    lb = Gtk.Label(xalign=xalign)
    if markup:
        lb.set_markup(text)
    else:
        lb.set_text(text)
    for cls in classes:
        lb.get_style_context().add_class(cls)
    if ellipsize:
        lb.set_ellipsize(Pango.EllipsizeMode.END)
    if wrap:
        lb.set_line_wrap(True)
        lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lb.set_max_width_chars(20)
        lb.set_lines(3)
        lb.set_ellipsize(Pango.EllipsizeMode.END)
    return lb


def rule() -> Gtk.Box:
    box = Gtk.Box()
    box.get_style_context().add_class("rule")
    return box


class Toggle(Gtk.Button):
    """Interruptor tipo «pastilla»: glifo, nombre y estado."""

    def __init__(self, glyph: str, name: str, on_click) -> None:
        super().__init__()
        self.get_style_context().add_class("toggle")
        self.set_can_focus(False)
        row = Gtk.Box(spacing=10)
        self.glyph = label(glyph, "glyph")
        self.glyph.set_width_chars(2)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        texts.pack_start(label(name, "name", ellipsize=True), False, False, 0)
        self.state = label("", "state", ellipsize=True)
        self.state.set_max_width_chars(8)
        texts.pack_start(self.state, False, False, 0)
        row.pack_start(self.glyph, False, False, 0)
        row.pack_start(texts, True, True, 0)
        self.add(row)
        self.connect("clicked", lambda *_a: on_click())

    def update(self, on: bool | None, state: str, glyph: str | None = None) -> None:
        ctx = self.get_style_context()
        if on:
            ctx.add_class("on")
        else:
            ctx.remove_class("on")
        self.set_sensitive(on is not None)
        self.state.set_text(state)
        if glyph:
            self.glyph.set_text(glyph)


class Meter(Gtk.Box):
    """Fila «glifo · nombre · barra · valor» para la sección de sistema."""

    def __init__(self, glyph: str, name: str) -> None:
        super().__init__(spacing=10)
        g = label(glyph, "steel")
        g.set_width_chars(2)
        n = label(name, "small", "steel")
        n.set_width_chars(8)
        self.bar = Gtk.LevelBar(min_value=0, max_value=100)
        for offset in ("low", "high", "full"):
            self.bar.remove_offset_value(offset)
        self.bar.set_valign(Gtk.Align.CENTER)
        self.bar.set_size_request(60, -1)
        self.value = label("", "small", xalign=1.0, ellipsize=True)
        self.value.set_width_chars(14)
        self.value.set_max_width_chars(14)
        self.pack_start(g, False, False, 0)
        self.pack_start(n, False, False, 0)
        self.pack_start(self.bar, True, True, 0)
        self.pack_start(self.value, False, False, 0)

    def update(self, pct: float, text: str, warn: float = 80, alert: float = 92, invert: bool = False) -> None:
        pct = max(0.0, min(100.0, float(pct)))
        self.bar.set_value(pct)
        ctx = self.bar.get_style_context()
        ctx.remove_class("warn")
        ctx.remove_class("alert")
        level = 100 - pct if invert else pct
        if level >= alert:
            ctx.add_class("alert")
        elif level >= warn:
            ctx.add_class("warn")
        self.value.set_text(text)


# ───────────────────────────────────────────────────────────────────────────
#  Ventana base
# ───────────────────────────────────────────────────────────────────────────
class Panel(Gtk.ApplicationWindow):
    kind = ""
    width = 320

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="ALPHA-1 // PANEL")
        self.set_wmclass("alpha-panel", "alpha-panel")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.opened_at = time.monotonic()
        self.timers: list[int] = []

        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.root.get_style_context().add_class("root")
        self.add(self.root)

        self.connect("key-press-event", self.on_key)
        self.connect("focus-out-event", self.on_focus_out)
        self.connect("destroy", self.on_destroy)

    # -- geometría -----------------------------------------------------------
    def monitor_geometry(self):
        display = self.get_display()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        if mon is None:
            return 0, 0, 1366, 768
        g = mon.get_geometry()
        return g.x, g.y, g.width, g.height

    def target_height(self) -> int:
        return -1

    def place(self) -> bool:
        if not self.get_realized():
            return False
        gx, gy, gw, _gh = self.monitor_geometry()
        w, _h = self.get_size()
        self.move(gx + gw - max(w, self.width) - EDGE, gy + BAR_BOTTOM)
        return False

    def present_panel(self) -> None:
        height = self.target_height()
        if height > 0:
            # Tamaño fijo: el contenido se recorta (…) en vez de ensanchar el panel
            self.set_default_size(self.width, height)
            self.set_size_request(self.width, height)
            self.resize(self.width, height)
        else:
            self.set_size_request(self.width, -1)
            self.set_resizable(False)
        self.show_all()
        self.after_show()
        self.place()
        # i3 puede recolocar la ventana al mapearla: se reafirma la posición
        GLib.timeout_add(60, self.place)
        GLib.timeout_add(220, self.place)
        self.present()

    def after_show(self) -> None:
        pass

    def every(self, ms: int, fn) -> None:
        self.timers.append(GLib.timeout_add(ms, lambda: (fn(), True)[1]))

    # -- cierre ----------------------------------------------------------------
    def on_key(self, _w, ev) -> bool:
        if ev.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def on_focus_out(self, _w, _ev) -> bool:
        if time.monotonic() - self.opened_at > 0.4:
            GLib.timeout_add(80, self._close_if_inactive)
        return False

    def _close_if_inactive(self) -> bool:
        if not self.is_active():
            self.close()
        return False

    def on_destroy(self, *_a) -> None:
        # Solo se guardan los temporizadores periódicos (los de un disparo ya
        # se han consumido y quitarlos dos veces provoca avisos de GLib).
        for tid in self.timers + list(getattr(self, "pending", {}).values()):
            GLib.source_remove(tid)
        self.timers.clear()


# ───────────────────────────────────────────────────────────────────────────
#  Calendario
# ───────────────────────────────────────────────────────────────────────────
class CalendarPanel(Panel):
    kind = "calendar"
    width = CALENDAR_WIDTH

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(app)
        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        head.pack_start(label("ALPHA-1 <span foreground='#2b93ad'>//</span> RELOJ", "title", markup=True),
                        False, False, 0)
        self.clock = label("", "clock")
        self.date = label("", "date")
        head.pack_start(self.clock, False, False, 0)
        head.pack_start(self.date, False, False, 0)
        self.root.pack_start(head, False, False, 0)
        self.root.pack_start(rule(), False, False, 0)

        self.calendar = Gtk.Calendar()
        self.calendar.set_display_options(
            Gtk.CalendarDisplayOptions.SHOW_HEADING | Gtk.CalendarDisplayOptions.SHOW_DAY_NAMES
        )
        self.root.pack_start(self.calendar, False, False, 0)

        foot = Gtk.Box(spacing=8)
        self.week = label("", "small", "dim")
        today = Gtk.Button(label="HOY")
        today.get_style_context().add_class("flat")
        today.set_can_focus(False)
        today.connect("clicked", lambda *_a: self.go_today())
        foot.pack_start(self.week, True, True, 0)
        foot.pack_end(today, False, False, 0)
        self.root.pack_start(foot, False, False, 0)

        self.tick()
        self.every(1000, self.tick)

    def tick(self) -> None:
        now = time.localtime()
        self.clock.set_text(time.strftime("%H:%M:%S", now))
        self.date.set_text(time.strftime("%A %d de %B de %Y", now).upper())
        self.week.set_text(f"SEMANA {int(time.strftime('%V', now)):02d}  ·  DÍA {now.tm_yday:03d}")

    def go_today(self) -> None:
        now = time.localtime()
        self.calendar.select_month(now.tm_mon - 1, now.tm_year)
        self.calendar.select_day(now.tm_mday)


# ───────────────────────────────────────────────────────────────────────────
#  Centro de control
# ───────────────────────────────────────────────────────────────────────────
class ControlPanel(Panel):
    kind = "control"
    width = CONTROL_WIDTH

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(app)
        self.updating = False          # evita bucles al mover los deslizadores por código
        self.pending: dict[str, int] = {}
        self.prev_cpu = cpu_times()

        # ── Cabecera ────────────────────────────────────────────────────────
        head = Gtk.Box(spacing=8)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        titles.pack_start(label("ALPHA-1 <span foreground='#2b93ad'>//</span> CONTROL", "title", markup=True),
                          False, False, 0)
        self.sub = label("", "small", "dim", ellipsize=True)
        self.sub.set_max_width_chars(10)
        titles.pack_start(self.sub, False, False, 0)
        head.pack_start(titles, True, True, 0)
        for glyph, tip, action in (
            (G["lock"], "Bloquear", self.do_lock),
            (G["power"], "Menú de energía", self.do_power),
        ):
            b = Gtk.Button()
            b.add(label(glyph, "glyph", "accent", xalign=0.5))
            b.get_style_context().add_class("flat")
            b.set_tooltip_text(tip)
            b.set_can_focus(False)
            b.connect("clicked", lambda *_a, fn=action: fn())
            head.pack_end(b, False, False, 0)
        self.root.pack_start(head, False, False, 0)

        # Todo lo que va bajo la cabecera se desplaza junto (rueda del ratón o
        # barra lateral): así las notificaciones se ven enteras aunque no
        # quepan en la pantalla. A partir de aquí self.root es ese contenido.
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_end(10)       # hueco para la barra de desplazamiento
        body.set_margin_bottom(4)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_overlay_scrolling(False)
        self.scroll.add(body)
        self.root.pack_start(self.scroll, True, True, 0)
        self.root = body

        # ── Interruptores ───────────────────────────────────────────────────
        grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        self.t_wifi = Toggle(G["wifi"], "WI-FI", self.toggle_wifi)
        self.t_bt = Toggle(G["bt"], "BLUETOOTH", self.toggle_bt)
        self.t_dnd = Toggle(G["dnd"], "NO MOLESTAR", self.toggle_dnd)
        self.t_night = Toggle(G["night"], "LUZ NOCTURNA", self.toggle_night)
        self.t_night.set_tooltip_text("Clic: encender o apagar · clic derecho: horario")
        self.t_night.connect("button-press-event",
                             lambda _w, ev: (self.open_tool("night"), True)[1] if ev.button == 3 else False)
        self.t_mute = Toggle(G["vol"], "SONIDO", self.toggle_mute)
        self.t_mic = Toggle(G["mic"], "MICRÓFONO", self.toggle_mic)
        for i, toggle in enumerate((self.t_wifi, self.t_bt, self.t_dnd, self.t_night, self.t_mute, self.t_mic)):
            grid.attach(toggle, i % 2, i // 2, 1, 1)
        self.root.pack_start(grid, False, False, 0)

        # ── Deslizadores ────────────────────────────────────────────────────
        sliders = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.s_vol, self.l_vol = self.slider_row(sliders, G["vol"], 100, self.on_volume)
        self.bright_row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.s_bri, self.l_bri = self.slider_row(self.bright_row, G["sun"], 100, self.on_brightness, minimum=1)
        sliders.pack_start(self.bright_row, False, False, 0)
        self.root.pack_start(sliders, False, False, 0)

        # ── Dispositivos de sonido (clic: pasa al siguiente) ────────────────
        self.devices = {"sink": [], "source": []}
        self.dev_buttons, self.dev_labels = {}, {}
        dev_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for kind, glyph, tip in (("sink", G["vol"], "Salida de sonido"), ("source", G["mic"], "Entrada de sonido")):
            b = Gtk.Button()
            b.get_style_context().add_class("flat")
            b.get_style_context().add_class("device")
            b.set_can_focus(False)
            b.set_tooltip_text(f"{tip}: clic para cambiar al siguiente dispositivo")
            row = Gtk.Box(spacing=8)
            row.pack_start(label("SALIDA" if kind == "sink" else "ENTRADA", "small", "dim"), False, False, 0)
            text = label("", "small", ellipsize=True)
            text.set_max_width_chars(10)
            row.pack_start(text, True, True, 0)
            b.add(row)
            b.connect("clicked", lambda *_a, k=kind: self.next_device(k))
            self.dev_buttons[kind], self.dev_labels[kind] = b, text
            dev_box.pack_start(b, False, False, 0)
        self.dev_box = dev_box
        self.root.pack_start(dev_box, False, False, 0)

        # ── Energía y pantallas ─────────────────────────────────────────────
        self.power_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.power_box.pack_start(label("ENERGÍA", "section"), False, False, 0)
        self.profile_row = Gtk.Box(spacing=6, homogeneous=True)
        self.profile_buttons = {}
        self.power_box.pack_start(self.profile_row, False, False, 0)
        self.root.pack_start(self.power_box, False, False, 0)

        screens = Gtk.Button()
        screens.get_style_context().add_class("device")
        screens.set_can_focus(False)
        srow = Gtk.Box(spacing=8)
        srow.pack_start(label("\uf108", "glyph", "accent"), False, False, 0)
        srow.pack_start(label("PANTALLAS", "small"), False, False, 0)
        self.l_screens = label("", "small", "dim", xalign=1.0, ellipsize=True)
        srow.pack_start(self.l_screens, True, True, 0)
        screens.add(srow)
        screens.connect("clicked", lambda *_a: self.open_tool("display"))
        self.root.pack_start(screens, False, False, 0)

        # ── Reproductor ─────────────────────────────────────────────────────
        self.media = Gtk.Box(spacing=8)
        self.media.get_style_context().add_class("card")
        self.media.pack_start(label(G["music"], "big-glyph"), False, False, 0)
        mtexts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.m_title = label("", "summary", ellipsize=True)
        self.m_title.set_max_width_chars(22)
        self.m_artist = label("", "body", ellipsize=True)
        self.m_artist.set_max_width_chars(22)
        mtexts.pack_start(self.m_title, False, False, 0)
        mtexts.pack_start(self.m_artist, False, False, 0)
        self.media.pack_start(mtexts, True, True, 0)
        self.m_play = None
        for key, cmd in (("prev", "previous"), ("play", "play-pause"), ("next", "next")):
            b = Gtk.Button()
            lb = label(G[key], "glyph", xalign=0.5)
            b.add(lb)
            b.get_style_context().add_class("flat")
            b.set_can_focus(False)
            b.connect("clicked", lambda *_a, c=cmd: (fire(["playerctl", c]),
                                                    GLib.timeout_add(250, lambda: (self.get_realized() and self.refresh_slow(), False)[1])))
            self.media.pack_start(b, False, False, 0)
            if key == "play":
                self.m_play = lb
        self.root.pack_start(self.media, False, False, 0)

        # ── Sistema ─────────────────────────────────────────────────────────
        self.root.pack_start(label("SISTEMA", "section"), False, False, 0)
        system = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.m_cpu = Meter(G["cpu"], "CPU")
        self.m_ram = Meter(G["ram"], "MEMORIA")
        self.m_disk = Meter(G["disk"], "DISCO")
        self.m_bat = Meter(G["bat"], "BATERÍA")
        for meter in (self.m_cpu, self.m_ram, self.m_disk, self.m_bat):
            system.pack_start(meter, False, False, 0)
        net = Gtk.Box(spacing=10)
        g = label(G["net"], "steel")
        g.set_width_chars(2)
        n = label("RED", "small", "steel")
        n.set_width_chars(8)
        self.l_net = label("", "small", ellipsize=True)
        self.l_net.set_max_width_chars(10)
        net.pack_start(g, False, False, 0)
        net.pack_start(n, False, False, 0)
        net.pack_start(self.l_net, True, True, 0)
        system.pack_start(net, False, False, 0)
        self.root.pack_start(system, False, False, 0)

        # ── Notificaciones ──────────────────────────────────────────────────
        nhead = Gtk.Box(spacing=8)
        self.n_title = label("NOTIFICACIONES", "section")
        nhead.pack_start(self.n_title, True, True, 0)
        clear = Gtk.Button()
        clear.add(label(f"{G['trash']}  BORRAR TODO", "small", "steel", xalign=0.5))
        clear.get_style_context().add_class("flat")
        clear.set_can_focus(False)
        clear.connect("clicked", lambda *_a: self.clear_notifications())
        self.n_clear = clear
        nhead.pack_end(clear, False, False, 0)
        self.root.pack_start(nhead, False, False, 0)

        self.n_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.root.pack_start(self.n_list, False, False, 0)

        self.refresh_fast()
        self.refresh_slow()
        self.refresh_notifications()
        self.every(1500, self.refresh_fast)
        self.every(4000, self.refresh_slow)
        self.every(5000, self.refresh_notifications)

    def target_height(self) -> int:
        _gx, _gy, _gw, gh = self.monitor_geometry()
        return max(420, gh - BAR_BOTTOM - EDGE)

    def after_show(self) -> None:
        # show_all() lo enseña todo: se esconde lo que no aplica a este equipo
        if brightness_pct() is None:
            self.bright_row.hide()
        if battery() is None:
            self.m_bat.hide()
        self.media.hide()   # refresh_slow lo muestra si hay un reproductor activo
        self.refresh_slow()

    # -- construcción ----------------------------------------------------------
    def slider_row(self, parent: Gtk.Box, glyph: str, maximum: int, on_change, minimum: int = 0):
        row = Gtk.Box(spacing=10)
        g = label(glyph, "big-glyph")
        g.set_width_chars(2)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimum, maximum, 1)
        scale.set_draw_value(False)
        scale.set_can_focus(False)
        value = label("", "small", xalign=1.0)
        value.set_width_chars(5)
        scale.connect("value-changed", lambda s: on_change(int(s.get_value())))
        row.pack_start(g, False, False, 0)
        row.pack_start(scale, True, True, 0)
        row.pack_start(value, False, False, 0)
        parent.pack_start(row, False, False, 0)
        return scale, value

    def debounce(self, key: str, ms: int, fn) -> None:
        old = self.pending.pop(key, 0)
        if old:
            GLib.source_remove(old)

        def call() -> bool:
            self.pending.pop(key, None)
            fn()
            return False
        self.pending[key] = GLib.timeout_add(ms, call)

    # -- refresco --------------------------------------------------------------
    def refresh_fast(self) -> None:
        """Lecturas baratas (archivos de /proc y /sys)."""
        idle, total = cpu_times()
        d_idle, d_total = idle - self.prev_cpu[0], total - self.prev_cpu[1]
        self.prev_cpu = (idle, total)
        cpu = round(100 * (1 - d_idle / d_total)) if d_total > 0 else 0
        self.m_cpu.update(cpu, f"{cpu}%", warn=75, alert=90)
        ram = mem_pct()
        self.m_ram.update(ram, f"{ram}%", warn=80, alert=92)
        try:
            usage = shutil.disk_usage(str(Path.home()))
            disk = round(usage.used * 100 / usage.total)
            self.m_disk.update(disk, f"{usage.free / 2**30:.0f} GB libres", warn=85, alert=95)
        except OSError:
            pass
        bat = battery()
        if bat is not None:
            pct, status = bat
            text = {"Charging": "cargando", "Full": "completa", "Discharging": "en uso"}.get(status, status.lower())
            self.m_bat.update(pct, f"{pct}% {text}", warn=80, alert=90, invert=(status == "Discharging"))
            self.m_bat.show()
        else:
            self.m_bat.hide()
        self.sub.set_text(f"{os.environ.get('USER', '')}@{socket.gethostname()}  ·  ACTIVO {uptime_text()}".upper())

        bri = brightness_pct()
        if bri is not None and "bri" not in self.pending:
            self.updating = True
            self.s_bri.set_value(bri)
            self.updating = False
            self.l_bri.set_text(f"{bri}%")
        self.t_night.update(night_on(), hudtool.night_status_text() if hudtool else
                            ("cálida" if night_on() else "apagada"))

    def refresh_slow(self) -> None:
        """Lecturas que lanzan procesos: se hacen fuera del hilo gráfico."""
        def work():
            media = run(["playerctl", "metadata", "--format", "{{status}}\t{{artist}}\t{{title}}"]) \
                if have("playerctl") else ""
            extra = {}
            if hudtool is not None:
                extra = {"sinks": hudtool.audio_devices("sink"), "sources": hudtool.audio_devices("source"),
                         "power": hudtool.power_profiles(),
                         "screens": hudtool.parse_xrandr(run(["xrandr", "--query"], timeout=4))}
            return {
                **extra,
                "vol": volume_state(), "mic": mic_muted(), "wifi": wifi_state(),
                "bt": rfkill_blocked("bluetooth"), "dnd": dnd_on(), "media": media, "ip": local_ip(),
            }

        def done(st) -> None:
            if not st or not self.get_realized():
                return
            self.show_devices(st.get("sinks"), st.get("sources"))
            self.show_power(*(st.get("power") or ([], "")))
            screens = st.get("screens") or []
            on = [o for o in screens if o["active"]]
            self.l_screens.set_text(f"{len(on)} activa(s) de {len(screens)} conectada(s)" if len(screens) > 1
                                    else "solo la del equipo")
            vol, muted = st["vol"]
            if "vol" not in self.pending:
                self.updating = True
                self.s_vol.set_value(min(100, vol))
                self.updating = False
                self.l_vol.set_text("MUTE" if muted else f"{vol}%")
            self.t_mute.update(not muted, "silenciado" if muted else f"{vol}%", G["mute"] if muted else G["vol"])
            self.t_mic.update(not st["mic"], "silenciado" if st["mic"] else "activo",
                              G["micoff"] if st["mic"] else G["mic"])
            wifi_on, wifi_text = st["wifi"]
            self.t_wifi.update(wifi_on, wifi_text)
            bt_blocked = st["bt"]
            self.t_bt.update(None if bt_blocked is None else not bt_blocked,
                             "sin adaptador" if bt_blocked is None else ("apagado" if bt_blocked else "encendido"))
            self.t_dnd.update(st["dnd"], "sin avisos" if st["dnd"] else "avisos activos",
                              G["dnd"] if st["dnd"] else G["bell"])
            self.l_net.set_text(f"{wifi_text}  ·  {st['ip']}" if wifi_on else st["ip"])
            parts = st["media"].split("\t") if st["media"] else []
            if len(parts) == 3 and parts[0] in ("Playing", "Paused") and parts[2]:
                self.m_title.set_text(parts[2])
                self.m_artist.set_text(parts[1] or ("reproduciendo" if parts[0] == "Playing" else "en pausa"))
                if self.m_play is not None:
                    self.m_play.set_text(G["pause"] if parts[0] == "Playing" else G["play"])
                self.media.show()
            else:
                self.media.hide()

        in_thread(work, done)

    def refresh_notifications(self) -> None:
        def done(items) -> None:
            if items is None or not self.get_realized():
                return
            signature = [(i["id"], i["summary"]) for i in items]
            if getattr(self, "_n_sig", None) == signature:
                return
            self._n_sig = signature
            for child in self.n_list.get_children():
                self.n_list.remove(child)
            self.n_title.set_text(f"NOTIFICACIONES · {len(items):02d}" if items else "NOTIFICACIONES")
            self.n_clear.set_sensitive(bool(items))
            if not items:
                empty = label("Sin notificaciones", "dim", xalign=0.5)
                empty.set_margin_top(18)
                self.n_list.pack_start(empty, False, False, 0)
            for item in items[:30]:
                self.n_list.pack_start(self.notification_card(item), False, False, 0)
            self.n_list.show_all()

        in_thread(notification_history, done)

    def notification_card(self, item: dict) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.get_style_context().add_class("card")
        if item["urgency"] == "CRITICAL":
            card.get_style_context().add_class("critical")
        top = Gtk.Box(spacing=6)
        app = label((item["app"] or "sistema").upper(), "app", ellipsize=True)
        top.pack_start(app, True, True, 0)
        top.pack_start(label(age_text(item["timestamp"]), "small", "dim", xalign=1.0), False, False, 0)
        close = Gtk.Button()
        close.add(label(G["close"], "small", "dim", xalign=0.5))
        close.get_style_context().add_class("flat")
        close.set_can_focus(False)
        close.connect("clicked", lambda *_a, nid=item["id"]: self.remove_notification(nid))
        top.pack_end(close, False, False, 0)
        card.pack_start(top, False, False, 0)
        if item["summary"]:
            summary = label(item["summary"], "summary", ellipsize=True)
            summary.set_max_width_chars(20)
            card.pack_start(summary, False, False, 0)
        if item["body"]:
            body = GLib.markup_escape_text(item["body"]) if "<" in item["body"] else item["body"]
            card.pack_start(label(body, "body", wrap=True), False, False, 0)
        return card

    # -- acciones --------------------------------------------------------------
    def later(self, ms: int = 350) -> None:
        GLib.timeout_add(ms, lambda: (self.get_realized() and self.refresh_slow(), False)[1])

    def toggle_wifi(self) -> None:
        on = rfkill_blocked("wlan") is False
        fire(["nmcli", "radio", "wifi", "off" if on else "on"])
        self.t_wifi.update(not on, "…")
        self.later(1500)

    def toggle_bt(self) -> None:
        blocked = rfkill_blocked("bluetooth")
        if blocked is None:
            return
        fire(["rfkill", "unblock" if blocked else "block", "bluetooth"])
        self.t_bt.update(blocked, "…")
        self.later(900)

    def toggle_dnd(self) -> None:
        fire(["dunstctl", "set-paused", "toggle"])
        self.later(250)

    def toggle_night(self) -> None:
        set_night(not night_on())
        self.refresh_fast()

    def toggle_mute(self) -> None:
        fire(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
        self.later(200)

    def toggle_mic(self) -> None:
        fire(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"])
        self.later(200)

    def on_volume(self, value: int) -> None:
        if self.updating:
            return
        self.l_vol.set_text(f"{value}%")
        self.debounce("vol", 40, lambda: fire(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{value}%"]))

    def on_brightness(self, value: int) -> None:
        if self.updating:
            return
        self.l_bri.set_text(f"{value}%")
        self.debounce("bri", 60, lambda: threading.Thread(target=set_brightness, args=(value,), daemon=True).start())

    def remove_notification(self, nid) -> None:
        run(["dunstctl", "history-rm", str(nid)])
        self.refresh_notifications()

    def clear_notifications(self) -> None:
        run(["dunstctl", "history-clear"])
        self.refresh_notifications()

    # -- sonido, energía, pantallas ------------------------------------------
    def show_devices(self, sinks, sources) -> None:
        for kind, devs in (("sink", sinks or []), ("source", sources or [])):
            self.devices[kind] = devs
            current = next((d for d in devs if d["default"]), None)
            more = f"   \u25b8 {len(devs) - 1} más" if len(devs) > 1 else ""
            self.dev_labels[kind].set_text((current["label"] if current else "sin dispositivo") + more)
            self.dev_buttons[kind].set_sensitive(len(devs) > 1)
        if sinks is None and sources is None:
            self.dev_box.hide()

    def next_device(self, kind: str) -> None:
        devs = self.devices.get(kind) or []
        if len(devs) < 2 or hudtool is None:
            return
        index = next((i for i, d in enumerate(devs) if d["default"]), -1)
        target = devs[(index + 1) % len(devs)]
        for d in devs:
            d["default"] = d is target
        self.show_devices(self.devices["sink"], self.devices["source"])
        in_thread(lambda: hudtool.set_audio_device(kind, target["name"]),
                  lambda _r: self.get_realized() and self.refresh_slow())

    def show_power(self, profiles, active) -> None:
        if not profiles:
            self.power_box.hide()
            return
        if set(profiles) != set(self.profile_buttons):
            for child in self.profile_row.get_children():
                self.profile_row.remove(child)
            self.profile_buttons = {}
            for name in profiles:
                b = Gtk.Button()
                b.get_style_context().add_class("profile")
                b.set_can_focus(False)
                b.add(label(hudtool.POWER_LABELS.get(name, name.upper()), "small", "steel", xalign=0.5))
                b.connect("clicked", lambda *_a, n=name: self.set_power(n))
                self.profile_row.pack_start(b, True, True, 0)
                self.profile_buttons[name] = b
            self.power_box.show_all()
        for name, b in self.profile_buttons.items():
            ctx = b.get_style_context()
            (ctx.add_class if name == active else ctx.remove_class)("on")

    def set_power(self, name: str) -> None:
        self.show_power(list(self.profile_buttons), name)       # respuesta inmediata
        in_thread(lambda: hudtool.set_power_profile(name),
                  lambda _r: self.get_realized() and self.refresh_slow())

    def open_tool(self, name: str) -> None:
        hud = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "alpha-hud"
        self.close()
        fire([str(hud / "scripts" / "hudtool.py"), name])

    def do_lock(self) -> None:
        hud = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "alpha-hud"
        fire([str(hud / "scripts" / "lock.sh")])
        self.close()

    def do_power(self) -> None:
        hud = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "alpha-hud"
        self.close()
        fire([str(hud / "scripts" / "powermenu.sh")])


# ───────────────────────────────────────────────────────────────────────────
#  Aplicación: una sola instancia; la segunda llamada conmuta el panel
# ───────────────────────────────────────────────────────────────────────────
PANELS = {"control": ControlPanel, "calendar": CalendarPanel}


class App(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.panel: Panel | None = None

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1
        )
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)

    def do_command_line(self, command_line) -> int:
        args = command_line.get_arguments()[1:]
        wanted = args[0].lower() if args else "control"
        if wanted not in PANELS and wanted not in ("close", "quit"):
            command_line.printerr(f"alpha-panel: panel desconocido '{wanted}' (control | calendar | close)\n")
            wanted = "close"

        # Cierra lo que hubiera. Se suelta la referencia antes de destruir para
        # que on_panel_closed no dé por terminada la aplicación.
        current, old = (self.panel.kind, self.panel) if self.panel is not None else (None, None)
        self.panel = None
        # hold(): GTK da por terminada la aplicación al quedarse sin ventanas;
        # al cambiar de panel hay un instante sin ninguna.
        self.hold()
        try:
            if old is not None:
                old.destroy()

            if wanted in ("close", "quit") or wanted == current:
                self.quit_if_idle()   # conmutador: la misma orden cierra el panel
                return 0

            panel = PANELS[wanted](self)
            panel.connect("destroy", self.on_panel_closed)
            self.panel = panel
            panel.present_panel()
        finally:
            self.release()
        return 0

    def on_panel_closed(self, panel) -> None:
        if self.panel is panel:
            self.panel = None
            self.quit_if_idle()

    def quit_if_idle(self) -> None:
        if self.panel is None:
            GLib.idle_add(lambda: (self.quit(), False)[1])


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help", "help"):
        print("Uso: alpha-panel [control|calendar|close]")
        return 0
    GLib.set_prgname("alpha-panel")
    Gdk.set_program_class("alpha-panel")
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
