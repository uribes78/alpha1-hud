#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · saver_alpha.py — pantalla de bloqueo con reloj y batería
#
#  Módulo «saver» de xsecurelock: xsecurelock se ocupa de bloquear y de
#  comprobar la contraseña, y este programa solo dibuja dentro de la ventana
#  que le pasa ($XSCREENSAVER_WINDOW): fondo del HUD oscurecido, rótulo
#  «SESIÓN BLOQUEADA», reloj digital, fecha e indicador de batería (si la
#  hay), actualizados cada segundo. El centro queda libre para el cuadro de
#  contraseña de xsecurelock. No lee el teclado ni tiene acceso a la clave.
#
#  Lo arranca scripts/lock.sh (XSECURELOCK_SAVER=…/saver_alpha.py).
#  Prueba suelta, en una ventana normal:   saver_alpha.py --window
# ═══════════════════════════════════════════════════════════════════════════
import os
import signal
import sys
import time
from pathlib import Path

os.environ.setdefault("GDK_BACKEND", "x11")
import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk, Pango, PangoCairo  # noqa: E402

CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "alpha-hud"
FONT = "JetBrainsMono Nerd Font, JetBrains Mono, DejaVu Sans Mono"


def rgb(hex6: str) -> tuple[float, float, float]:
    h = hex6.lstrip("#")
    return int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255


BG = rgb("#070d12")
PANEL = rgb("#0b141b")
LINE = rgb("#1c3340")
ACCENT = rgb("#52e3ff")
ACCENT_DIM = rgb("#2b93ad")
ICE = rgb("#e8f7ff")
STEEL = rgb("#8fb3c4")
DIM = rgb("#567383")
AMBER = rgb("#ffb454")
RED = rgb("#ff4d5e")
GREEN = rgb("#58f5b0")

DAYS = ("LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO", "DOMINGO")
MONTHS = ("ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE",
          "OCTUBRE", "NOVIEMBRE", "DICIEMBRE")


def battery():
    for bat in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        try:
            return int((bat / "capacity").read_text().strip()), (bat / "status").read_text().strip()
        except (OSError, ValueError):
            continue
    return None


def load_background(width: int, height: int):
    """Fondo oscurecido que prepara lock.sh; el de otra resolución también vale (se escala)."""
    exact = CACHE / f"lockbg-{width}x{height}.png"
    candidates = [exact] + sorted(CACHE.glob("lockbg-*.png"))
    for path in candidates:
        try:
            return cairo.ImageSurface.create_from_png(str(path))
        except (OSError, cairo.Error, MemoryError):
            continue
    return None


class Painter:
    def __init__(self, area: Gtk.DrawingArea) -> None:
        self.area = area
        self.background = None
        self.bg_size = (0, 0)

    def text(self, cr, cx, y, text, px, color, alpha=1.0, bold=False, spacing=0.0):
        """Texto centrado en cx con la parte de arriba en y. Devuelve (ancho, alto)."""
        lay = PangoCairo.create_layout(cr)
        desc = Pango.FontDescription()
        desc.set_family(FONT)
        desc.set_absolute_size(px * Pango.SCALE)
        desc.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
        lay.set_font_description(desc)
        if spacing:
            attrs = Pango.AttrList()
            attrs.insert(Pango.attr_letter_spacing_new(int(spacing * Pango.SCALE)))
            lay.set_attributes(attrs)
        lay.set_text(text, -1)
        w, h = lay.get_pixel_size()
        w -= spacing
        cr.set_source_rgba(*color, alpha)
        cr.move_to(cx - w / 2, y)
        PangoCairo.show_layout(cr, lay)
        return w, h

    def band(self, cr, w, top, height, strong=False):
        cr.set_source_rgba(*BG, 0.84)
        cr.rectangle(0, top, w, height)
        cr.fill()
        cr.set_source_rgba(*ACCENT, 1.0 if strong else 0.45)
        cr.rectangle(0, top, w, 2 if strong else 1)
        cr.fill()
        cr.set_source_rgba(*ACCENT, 0.45)
        cr.rectangle(0, top + height - 1, w, 1)
        cr.fill()

    def draw(self, _area, cr):
        w, h = self.area.get_allocated_width(), self.area.get_allocated_height()
        if self.bg_size != (w, h):
            self.background = load_background(w, h)
            self.bg_size = (w, h)
        cr.set_source_rgb(*BG)
        cr.paint()
        if self.background is not None:
            bw, bh = self.background.get_width(), self.background.get_height()
            scale = max(w / bw, h / bh)
            cr.save()
            cr.translate((w - bw * scale) / 2, (h - bh * scale) / 2)
            cr.scale(scale, scale)
            cr.set_source_surface(self.background, 0, 0)
            cr.paint()
            cr.restore()

        u = h / 768.0                      # unidad: el diseño está pensado para 768 px de alto
        cx = w / 2
        now = time.localtime()

        # ── Franja superior: candado, rótulo, reloj y fecha ────────────────
        top, band_h = 46 * u, 246 * u
        self.band(cr, w, top, band_h, strong=True)
        self.text(cr, cx - 190 * u, top + 20 * u, "\uf023", 20 * u, ACCENT)
        self.text(cr, cx + 14 * u, top + 22 * u, "S E S I Ó N   B L O Q U E A D A", 17 * u, ICE, bold=True)
        blink = ":" if now.tm_sec % 2 == 0 else " "
        self.text(cr, cx, top + 58 * u, time.strftime(f"%H{blink}%M", now), 104 * u, ACCENT, bold=True,
                  spacing=4 * u)
        date = f"{DAYS[now.tm_wday]} {now.tm_mday} DE {MONTHS[now.tm_mon - 1]} DE {now.tm_year}"
        self.text(cr, cx, top + 198 * u, date, 15 * u, STEEL, spacing=3 * u)

        # (el centro, de ~300 a ~480 px, es para el cuadro de contraseña)

        # ── Franja inferior: batería e instrucción ─────────────────────────
        bat = battery()
        low_top, low_h = 512 * u, (132 if bat else 70) * u
        self.band(cr, w, low_top, low_h)
        y = low_top + 20 * u
        if bat:
            pct, status = bat
            charging = status in ("Charging", "Full", "Not charging")
            color = RED if pct <= 10 and not charging else AMBER if pct <= 20 and not charging else ACCENT
            gw, gh = 300 * u, 16 * u
            gx = cx - gw / 2
            cr.set_source_rgba(*LINE, 1.0)                      # carril
            cr.rectangle(gx, y + 22 * u, gw, gh)
            cr.fill()
            cr.set_source_rgba(*color, 1.0)                     # carga
            cr.rectangle(gx, y + 22 * u, gw * max(0, min(100, pct)) / 100.0, gh)
            cr.fill()
            cr.set_source_rgba(*ACCENT_DIM, 1.0)                # marco y borne
            cr.set_line_width(1)
            cr.rectangle(gx - 3.5, y + 22 * u - 3.5, gw + 7, gh + 7)
            cr.stroke()
            cr.rectangle(gx + gw + 5, y + 22 * u + gh * 0.25, 4 * u, gh * 0.5)
            cr.fill()
            for i in range(1, 10):                              # divisiones cada 10 %
                cr.set_source_rgba(*BG, 0.9)
                cr.rectangle(gx + gw * i / 10 - 1, y + 22 * u, 2, gh)
                cr.fill()
            state = {"Charging": "CARGANDO", "Full": "CARGA COMPLETA", "Not charging": "CONECTADA",
                     "Discharging": "EN BATERÍA"}.get(status, status.upper())
            self.text(cr, cx, y - 4 * u, f"\uf240  BATERÍA  {pct}%  \u00b7  {state}", 13 * u,
                      color if color != ACCENT else ICE, spacing=2 * u)
            y += 62 * u
        self.text(cr, cx, y + 4 * u, "PULSA UNA TECLA Y ESCRIBE TU CONTRASEÑA PARA DESBLOQUEAR", 13 * u, ACCENT,
                  spacing=1.5 * u)
        return True


def main() -> int:
    windowed = "--window" in sys.argv
    parent_id = os.environ.get("XSCREENSAVER_WINDOW", "")
    if not windowed and not parent_id:
        sys.stderr.write("saver_alpha: falta XSCREENSAVER_WINDOW (lo pone xsecurelock). Prueba con --window\n")
        return 2
    Gtk.init([])
    display = Gdk.Display.get_default()
    area = Gtk.DrawingArea()
    painter = Painter(area)
    area.connect("draw", painter.draw)

    if windowed:
        win = Gtk.Window(title="ALPHA-1 // LOCK (prueba)")
        win.set_default_size(1366, 768)
        win.connect("destroy", Gtk.main_quit)
    else:
        parent = GdkX11.X11Window.foreign_new_for_display(display, int(parent_id, 0))
        if parent is None:
            sys.stderr.write("saver_alpha: no encuentro la ventana de xsecurelock\n")
            return 1
        width, height = parent.get_width(), parent.get_height()
        win = Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_default_size(width, height)
        win.set_accept_focus(False)
        win.realize()
        gdk_win = win.get_window()
        gdk_win.reparent(parent, 0, 0)          # dibuja dentro de la ventana del bloqueo
        gdk_win.move_resize(0, 0, width, height)
        gdk_win.input_shape_combine_region(cairo.Region(), 0, 0)

        def follow_parent() -> bool:              # cambio de resolución con la pantalla bloqueada
            w, h = parent.get_width(), parent.get_height()
            if (w, h) != (gdk_win.get_width(), gdk_win.get_height()):
                gdk_win.move_resize(0, 0, w, h)
            return True

        GLib.timeout_add(2000, follow_parent)
    win.add(area)
    win.show_all()
    GLib.timeout_add(1000, lambda: (area.queue_draw(), True)[1])
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, sig, lambda *_a: (Gtk.main_quit(), False)[1])
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
