#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · alpha_desktop.py — lecturas reales en el escritorio
#
#  El fondo ALPHA-1 trae lecturas de adorno (AZIMUTH 046°, RANGE 22.50…).
#  Este programa las sustituye por datos de verdad, en el mismo sitio y con
#  la misma letra:
#
#     bloque del título   equipo · red, fecha, tiempo encendido, carga
#     retícula            CPU (+ temperatura), memoria, batería, Wi-Fi
#     brújula             hora
#     cabecera y pie      sistema, velocidad de red, IP
#
#  Cómo funciona: genera una versión del fondo sin esas lecturas
#  (wallpaper/generate_wallpaper.py --live, una vez por resolución, en
#  ~/.cache/alpha-hud/) y lo pinta en una ventana que hace de escritorio,
#  siempre debajo de todo y que no recibe clics. Lee de /proc y /sys cada
#  2 s y solo repinta el texto que cambia: no lanza procesos ni gasta CPU.
#
#     alpha_desktop.py          arranca (lo lanza autostart.sh)
#     alpha_desktop.py stop     lo cierra y devuelve el fondo fijo
#     alpha_desktop.py toggle
#
#  Necesita python3-gi (GTK 3) y python3-pil (para generar el fondo).
# ═══════════════════════════════════════════════════════════════════════════
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GENERATOR = REPO / "wallpaper" / "generate_wallpaper.py"
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "alpha-hud"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/alpha-hud-{os.getuid()}") / "alpha-hud"
PIDFILE = RUNTIME / "desktop.pid"
INTERVAL_MS = 2000

DAYS = ("LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO", "DOMINGO")
MONTHS = ("ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC")


# ── lecturas del sistema (solo /proc y /sys) ───────────────────────────────
def read(path, default=""):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return default


class Sensors:
    def __init__(self) -> None:
        self.prev_cpu = self._cpu_times()
        self.prev_net = None
        self.os_name = self._os_name()
        self.host = socket.gethostname().split(".")[0].upper()
        self.mem_total = ""

    @staticmethod
    def _cpu_times():
        parts = read("/proc/stat").split("\n", 1)[0].split()[1:]
        nums = [int(p) for p in parts] if parts else [0]
        idle = nums[3] + (nums[4] if len(nums) > 4 else 0) if len(nums) > 3 else 0
        return sum(nums), idle

    @staticmethod
    def _os_name():
        name = ""
        for line in read("/etc/os-release").splitlines():
            if line.startswith("PRETTY_NAME="):
                name = line.split("=", 1)[1].strip().strip('"')
        kernel = os.uname().release.split("-")[0]
        return f"{name or 'LINUX'}  \u00b7  KERNEL {kernel}".upper()

    @staticmethod
    def _temperature():
        best = None
        for zone in sorted(Path("/sys/class/thermal").glob("thermal_zone*")):
            kind = read(zone / "type")
            try:
                value = int(read(zone / "temp")) / 1000.0
            except ValueError:
                continue
            if kind == "x86_pkg_temp":
                return value
            if best is None or kind.startswith(("cpu", "soc", "acpitz")):
                best = value
        return best

    @staticmethod
    def _battery():
        for bat in sorted(Path("/sys/class/power_supply").glob("BAT*")):
            try:
                return int(read(bat / "capacity")), read(bat / "status")
            except ValueError:
                continue
        return None

    @staticmethod
    def _default_iface():
        for line in read("/proc/net/route").splitlines()[1:]:
            cols = line.split()
            if len(cols) > 3 and cols[1] == "00000000" and int(cols[3], 16) & 2:
                return cols[0]
        return ""

    @staticmethod
    def _local_ip():
        try:   # no envía nada: solo pregunta al núcleo qué dirección usaría
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("10.255.255.255", 9))
                return s.getsockname()[0]
        except OSError:
            return ""

    @staticmethod
    def _rate(bps):
        if bps >= 1024 * 1024:
            return f"{bps / 1048576:.1f} MB/S"
        return f"{bps / 1024:.0f} KB/S"

    def sample(self) -> dict:
        v = {"host": self.host, "os": self.os_name}
        now = time.localtime()
        v["time"] = time.strftime("%H:%M", now)
        v["date"] = f"{DAYS[now.tm_wday]} {now.tm_mday:02d} {MONTHS[now.tm_mon - 1]} {now.tm_year}"

        total, idle = self._cpu_times()
        dt, di = total - self.prev_cpu[0], idle - self.prev_cpu[1]
        self.prev_cpu = (total, idle)
        v["cpu"] = f"{max(0, min(100, round(100 * (dt - di) / dt))) if dt > 0 else 0:02d}%"
        temp = self._temperature()
        v["temp"] = f"TEMP {temp:.0f}°C" if temp is not None else "PROCESADOR"

        mem = {}
        for line in read("/proc/meminfo").splitlines():
            key, _sep, rest = line.partition(":")
            if key in ("MemTotal", "MemAvailable"):
                mem[key] = int(rest.split()[0])
        if mem.get("MemTotal"):
            used = (mem["MemTotal"] - mem.get("MemAvailable", 0)) / 1048576
            v["mem"] = f"{used:.1f} GB"
            v["mem_total"] = f"DE {mem['MemTotal'] / 1048576:.1f} GB"
        else:
            v["mem"], v["mem_total"] = "--", ""

        try:
            up = int(float(read("/proc/uptime").split()[0]))
        except (ValueError, IndexError):
            up = 0
        d, h, m = up // 86400, (up % 86400) // 3600, (up % 3600) // 60
        v["uptime"] = f"{d} D {h:02d} H" if d else f"{h:02d} H {m:02d} MIN"
        v["load"] = " ".join(read("/proc/loadavg").split()[:3])

        bat = self._battery()
        if bat is None:
            v["bat_label"], v["bat"] = "ENERGÍA", "CA"
        else:
            pct, status = bat
            v["bat_label"] = "BATERÍA  \u00b7  CARGANDO" if status == "Charging" else "BATERÍA"
            v["bat"] = f"{pct}%"

        iface = self._default_iface()
        v["net_state"] = "EN LÍNEA" if iface else "SIN RED"
        quality = None
        for line in read("/proc/net/wireless").splitlines()[2:]:
            cols = line.split()
            if cols and cols[0].rstrip(":") == iface:
                try:
                    quality = round(float(cols[2].rstrip(".")) * 100 / 70)
                except ValueError:
                    pass
        if not iface:
            v["net_label"], v["net_value"] = "RED", "--"
        elif quality is not None:
            v["net_label"], v["net_value"] = "WI-FI", f"{max(0, min(100, quality))}%"
        else:
            v["net_label"], v["net_value"] = "RED", "CABLE"

        rx = tx = 0
        for line in read("/proc/net/dev").splitlines()[2:]:
            name, _sep, rest = line.partition(":")
            if name.strip() == iface:
                cols = rest.split()
                rx, tx = int(cols[0]), int(cols[8])
        stamp = time.monotonic()
        if iface and self.prev_net and self.prev_net[0] == iface and stamp > self.prev_net[3]:
            span = stamp - self.prev_net[3]
            down, up_rate = max(0, rx - self.prev_net[1]) / span, max(0, tx - self.prev_net[2]) / span
            v["rates"] = f"\u2193 {self._rate(down)}  \u00b7  \u2191 {self._rate(up_rate)}"
        else:
            v["rates"] = "\u2193 0 KB/S  \u00b7  \u2191 0 KB/S" if iface else "SIN CONEXIÓN"
        self.prev_net = (iface, rx, tx, stamp)
        ip = self._local_ip() if iface else ""
        v["ip"] = f"{iface.upper()}  \u00b7  {ip}" if ip else ""
        return v


# ── recursos: fondo sin lecturas + posiciones ──────────────────────────────
def assets_for(width: int, height: int):
    """Devuelve (png, layout). Genera el fondo «vivo» la primera vez (unos segundos)."""
    png = CACHE / f"desktop-{width}x{height}.png"
    layout = png.with_suffix(".json")
    fresh = (png.exists() and layout.exists()
             and png.stat().st_mtime >= GENERATOR.stat().st_mtime)
    if not fresh:
        CACHE.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, str(GENERATOR), "--size", f"{width}x{height}", "--live", "--out", str(png)],
                       check=True, stdout=subprocess.DEVNULL)
    return png, json.loads(layout.read_text(encoding="utf-8"))


def set_root_wallpaper(path) -> None:
    """El fondo de la raíz también se cambia: lo usan los programas con falsa transparencia."""
    try:
        subprocess.run(["feh", "--no-fehbg", "--bg-fill", str(path)], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def running_pid():
    try:
        pid = int(PIDFILE.read_text().strip())
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, ValueError):
        return None
    return pid if b"alpha_desktop.py" in cmdline and pid != os.getpid() else None


def serve() -> int:
    if running_pid():
        return 0
    import cairo
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

    display = Gdk.Display.get_default()
    if display is None:
        sys.stderr.write("alpha-desktop: no hay pantalla\n")
        return 1
    monitor = display.get_primary_monitor() or display.get_monitor(0)
    geo = monitor.get_geometry()
    try:
        png, layout = assets_for(geo.width, geo.height)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.stderr.write(f"alpha-desktop: no se pudo generar el fondo: {exc}\n")
        return 1
    background = cairo.ImageSurface.create_from_png(str(png))
    set_root_wallpaper(png)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    PIDFILE.write_text(f"{os.getpid()}\n")

    sensors = Sensors()
    items = layout.get("items", [])
    state = {"values": sensors.sample(), "drawn": {}}

    win = Gtk.Window(type=Gtk.WindowType.POPUP)       # sin gestor de ventanas: i3 no la toca
    win.set_wmclass("alpha-desktop", "alpha-desktop")
    win.set_title("ALPHA-1 // DESKTOP")
    win.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
    win.set_accept_focus(False)
    win.set_app_paintable(True)
    win.set_default_size(geo.width, geo.height)
    win.move(geo.x, geo.y)

    def make_layout(cr, item, text):
        lay = PangoCairo.create_layout(cr)
        desc = Pango.FontDescription()
        desc.set_family("JetBrainsMono Nerd Font, JetBrains Mono, DejaVu Sans Mono")
        desc.set_absolute_size(item["size"] * Pango.SCALE)
        desc.set_weight(Pango.Weight.BOLD if item.get("bold") else Pango.Weight.NORMAL)
        lay.set_font_description(desc)
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_letter_spacing_new(int(item.get("spacing", 0) * Pango.SCALE)))
        lay.set_attributes(attrs)
        lay.set_text(text, -1)
        return lay

    def text_of(item, values):
        try:
            return item["text"].format(**values)
        except (KeyError, IndexError, ValueError):
            return ""

    def box_of(cr, item, text):
        """(x, y, ancho, alto, layout) del texto ya colocado según su ancla."""
        lay = make_layout(cr, item, text)
        w, h = lay.get_pixel_size()
        w -= item.get("spacing", 0)                 # Pango añade el espaciado también tras la última letra
        x = item["x"] - (w if item["anchor"] == "r" else w / 2 if item["anchor"] == "m" else 0)
        y = item["baseline"] - lay.get_baseline() / Pango.SCALE
        return x, y, w, h, lay

    def on_draw(_w, cr):
        cr.set_source_surface(background, 0, 0)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        for index, item in enumerate(items):
            text = text_of(item, state["values"])
            x, y, w, h, lay = box_of(cr, item, text)
            state["drawn"][index] = (text, (x, y, w, h))
            if not text:
                continue
            r, g, b = (c / 255 for c in item["color"])
            cr.set_source_rgba(r, g, b, item["alpha"] / 255)
            cr.move_to(x, y)
            PangoCairo.show_layout(cr, lay)
        return True

    def tick():
        values = sensors.sample()
        state["values"] = values
        gdk_win = win.get_window()
        if gdk_win is None:
            return True
        scratch = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))
        for index, item in enumerate(items):
            text = text_of(item, values)
            old = state["drawn"].get(index)
            if old and old[0] == text:
                continue
            x, y, w, h, _lay = box_of(scratch, item, text)
            for bx, by, bw, bh in ((x, y, w, h),) + ((old[1],) if old else ()):
                win.queue_draw_area(int(bx) - 3, int(by) - 3, int(bw) + 8, int(bh) + 6)
        return True

    def on_realize(_w):
        gdk_win = win.get_window()
        gdk_win.input_shape_combine_region(cairo.Region(), 0, 0)   # los clics la atraviesan
        gdk_win.lower()

    def on_screen_change(*_a):
        # Cambió la resolución o los monitores: se reinicia para regenerar a la medida
        PIDFILE.unlink(missing_ok=True)
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])

    win.connect("draw", on_draw)
    win.connect("realize", on_realize)
    win.connect("map-event", lambda *_a: (win.get_window().lower(), False)[1])
    win.connect("destroy", Gtk.main_quit)
    screen = win.get_screen()
    screen.connect("size-changed", on_screen_change)
    screen.connect("monitors-changed", on_screen_change)
    win.show_all()
    GLib.timeout_add(INTERVAL_MS, tick)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, lambda *_a: (Gtk.main_quit(), False)[1])
    try:
        Gtk.main()
    finally:
        if not running_pid():
            PIDFILE.unlink(missing_ok=True)
        # Vuelve el fondo fijo (con sus lecturas de adorno) para no dejar huecos
        subprocess.run([str(REPO / "scripts" / "wallpaper.sh")], check=False)
    return 0


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    pid = running_pid()
    if cmd in ("stop", "toggle") and pid:
        os.kill(pid, signal.SIGTERM)
        return 0
    if cmd == "stop":
        return 0
    if cmd == "toggle":
        subprocess.Popen([sys.executable, os.path.abspath(__file__)], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    return serve()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
