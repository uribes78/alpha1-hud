#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · backend_gtk.py
#  Lanzador en abanico con GTK 3 + cairo (PyGObject). Equivalente a
#  qml/FanLauncher.qml: misma geometría, mismos colores, mismo teclado y el
#  mismo config.json. No necesita paquetes extra en Linux Mint / Ubuntu.
#
#  Todo se dibuja a mano sobre la ventana:
#    · Cerrado: ventana de 112x112 recortada en círculo (el botón).
#    · Abierto con compositor (picom): ventana transparente a pantalla
#      completa; un clic fuera del panel cierra el abanico.
#    · Abierto sin compositor: la ventana ocupa solo el panel (opaco) y el
#      abanico se cierra al perder el foco.
#  Las fórmulas (ángulos, radios, tiempos) son las de FanLauncher.qml; si
#  cambias el aspecto en un backend, replícalo en el otro.
# ═══════════════════════════════════════════════════════════════════════════
from __future__ import annotations

import math
import os
import queue
import signal
import sys
import time

from alpha_core import CommandServer, I3Focus, _spawn, launch_desktop, search_apps, socket_path

# ── Paleta ALPHA-1 (RGB 0..1) ──────────────────────────────────────────────
def _rgb(hex6: str) -> tuple[float, float, float]:
    hex6 = hex6.lstrip("#")
    return tuple(int(hex6[i:i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


BG = _rgb("070d12")
PANEL = _rgb("0b141b")
RAISED = _rgb("0f1d27")
CYAN = _rgb("52e3ff")
CYAN_DIM = _rgb("2b93ad")
ICE = _rgb("e8f7ff")
STEEL = _rgb("8fb3c4")
DIM = _rgb("567383")
FOCUS_CAT = _rgb("12242f")
FOCUS_APP = _rgb("142a36")

CLOSED_DEFAULT = 112
BUTTON_D = 56.0


def clamp(v: float, a: float, b: float) -> float:
    return max(a, min(b, v))


def ease_out_cubic(t: float) -> float:
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t: float) -> float:
    return t ** 3


def ease_out_back(t: float) -> float:
    c1 = 1.35
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def pad2(n: int) -> str:
    return f"{n:02d}"


class Tween:
    """Valor animado: va de su valor actual a un destino en un tiempo dado."""

    def __init__(self, value: float = 0.0) -> None:
        self.a = self.b = value
        self.t0 = 0.0
        self.dur = 0.0
        self.ease = ease_out_cubic

    def set(self, value: float) -> None:
        self.a = self.b = value
        self.dur = 0.0

    def to(self, target: float, dur: float, ease, now: float, delay: float = 0.0) -> None:
        self.a = self.get(now)
        self.b = target
        self.t0 = now + delay
        self.dur = dur
        self.ease = ease

    def get(self, now: float) -> float:
        if self.dur <= 0:
            return self.b
        t = (now - self.t0) / self.dur
        if t <= 0:
            return self.a
        if t >= 1:
            return self.b
        return self.a + (self.b - self.a) * self.ease(t)

    def busy(self, now: float) -> bool:
        return self.dur > 0 and now < self.t0 + self.dur


def run(cfg: dict) -> int:
    forced_gdk_backend = "GDK_BACKEND" not in os.environ
    os.environ.setdefault("GDK_BACKEND", "x11")
    try:
        import cairo
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("Pango", "1.0")
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
    except (ImportError, ValueError) as exc:
        sys.stderr.write(
            "alpha-launcher: falta GTK 3 para Python.\n"
            "  Instala: sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0\n"
            f"  Detalle: {exc}\n"
        )
        return 1

    GLib.set_prgname("alpha-launcher")
    GLib.set_application_name("ALPHA-1 // GRID OS")
    Gdk.set_program_class("alpha-launcher")
    if not Gtk.init_check(sys.argv[:1])[0]:
        sys.stderr.write("alpha-launcher: GTK no pudo abrir la pantalla\n")
        return 1
    if forced_gdk_backend:
        # Solo era para esta ventana: que no lo hereden las apps lanzadas.
        os.environ.pop("GDK_BACKEND", None)

    # ── Configuración ──────────────────────────────────────────────────────
    cats: list = cfg.get("categories") if isinstance(cfg.get("categories"), list) else []
    font_family = str(cfg.get("font") or "JetBrainsMono Nerd Font")
    anchor = str(cfg.get("anchor", "top-left")).strip().lower()
    centered = anchor == "top-center"
    fan_r = float(cfg.get("fan_radius") or 148)
    apps_r = float(cfg.get("apps_radius") or 252)
    sizes = cfg.get("sizes") if isinstance(cfg.get("sizes"), dict) else {}
    closed = int(sizes.get("closed", CLOSED_DEFAULT) or CLOSED_DEFAULT)
    exp_w, exp_h = sizes.get("top-center" if centered else "top-left", [720, 392] if centered else [376, 392])
    exp_w, exp_h = int(exp_w), int(exp_h)
    gap = int(cfg.get("edge_gap", 8) or 0)
    top_offset = int(cfg.get("top_offset", 36 + gap) or 0)
    autohide = cfg.get("autohide", True) is not False

    min_ang = 14.0 if centered else 8.0
    max_ang = 166.0 if centered else 90.0
    sweep = max_ang - min_ang

    inbox: "queue.Queue[str]" = queue.Queue()
    focus = I3Focus(lambda: inbox.put("close"))

    class Fan(Gtk.Window):
        def __init__(self) -> None:
            super().__init__(type=Gtk.WindowType.TOPLEVEL)
            self.set_title("ALPHA-1 // GRID OS")
            self.set_wmclass("alpha-launcher", "alpha-launcher")
            self.set_decorated(False)
            self.set_keep_above(True)
            self.set_skip_taskbar_hint(True)
            self.set_skip_pager_hint(True)
            self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            self.set_app_paintable(True)
            self.set_default_size(closed, closed)

            screen = self.get_screen()
            visual = screen.get_rgba_visual()
            self.composited = bool(visual is not None and screen.is_composited())
            if self.composited:
                self.set_visual(visual)

            # Estado (mismos nombres que en FanLauncher.qml)
            self.opened = False
            self.overlay = False
            self.opened_at = 0.0
            self.open_p = Tween(0.0)
            self.apps_p = Tween(0.0)
            self.btn_rot = Tween(0.0)
            self.spin_t0 = time.monotonic()
            self.active_cat = -1
            self.focus_cat = 0
            self.focus_app = 0
            self.query = ""
            self.results: list = []
            self.apps_mode = False
            self.hover_btn = False
            self.covered = False  # hay una ventana sobre el hueco del botón
            self.pressed = None
            self.panel = (0.0, 0.0, float(exp_w), float(exp_h))  # x, y, w, h locales
            self.tick_id = None
            self.collapse_id = 0
            self.clock_text = time.strftime("%H:%M")

            self.add_events(
                Gdk.EventMask.POINTER_MOTION_MASK
                | Gdk.EventMask.BUTTON_PRESS_MASK
                | Gdk.EventMask.BUTTON_RELEASE_MASK
                | Gdk.EventMask.LEAVE_NOTIFY_MASK
                | Gdk.EventMask.KEY_PRESS_MASK
                | Gdk.EventMask.FOCUS_CHANGE_MASK
            )
            self.connect("draw", self.on_draw)
            self.connect("motion-notify-event", self.on_motion)
            self.connect("leave-notify-event", self.on_leave)
            self.connect("button-press-event", self.on_press)
            self.connect("button-release-event", self.on_release)
            self.connect("key-press-event", self.on_key)
            self.connect("focus-out-event", self.on_focus_out)
            self.connect("delete-event", lambda *_a: True)

        # ── Geometría de pantalla ──────────────────────────────────────────
        def monitor_rects(self):
            display = self.get_display()
            mon = display.get_primary_monitor() or display.get_monitor(0)
            if mon is None:
                return (0, 0, 1366, 768), (0, 0, 1366, 768)
            g, w = mon.get_geometry(), mon.get_workarea()
            return (g.x, g.y, g.width, g.height), (w.x, w.y, w.width, w.height)

        def closed_rect(self):
            _geo, (wx, wy, ww, _wh) = self.monitor_rects()
            y = max(wy, top_offset)
            if centered:
                return (wx + ww // 2 - closed // 2, y, closed, closed)
            return (wx + gap, y, closed, closed)

        def panel_screen_rect(self):
            _geo, (wx, wy, ww, _wh) = self.monitor_rects()
            y = max(wy, top_offset)
            if centered:
                return (wx + ww // 2 - exp_w // 2, y, exp_w, exp_h)
            return (wx + gap, y, exp_w, exp_h)

        def place(self, rect) -> None:
            x, y, w, h = (int(v) for v in rect)
            self.move(x, y)
            self.resize(w, h)
            gdk_win = self.get_window()
            if gdk_win is not None:
                gdk_win.move_resize(x, y, w, h)

        def circle_region(self):
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, closed, closed)
            cr = cairo.Context(surf)
            cr.arc(closed / 2, closed / 2, closed / 2, 0, 2 * math.pi)
            cr.fill()
            return Gdk.cairo_region_create_from_surface(surf)

        def set_expanded(self, expanded: bool) -> None:
            if expanded:
                px, py, pw, ph = self.panel_screen_rect()
                if self.composited:
                    (gx, gy, gw, gh), _work = self.monitor_rects()
                    self.panel = (float(px - gx), float(py - gy), float(pw), float(ph))
                    target = (gx, gy, gw, gh)
                else:
                    self.panel = (0.0, 0.0, float(pw), float(ph))
                    target = (px, py, pw, ph)
                self.overlay = True
                self.shape_combine_region(None)
                self.place(target)
            else:
                self.overlay = False
                self.shape_combine_region(self.circle_region())
                self.place(self.closed_rect())
                GLib.timeout_add(80, self._restore_focus)
            self.queue_draw()

        def _restore_focus(self) -> bool:
            focus.restore()
            return False

        # ── Auto-ocultado del botón ────────────────────────────────────────
        def set_covered(self, covered: bool) -> None:
            self.covered = covered
            self.apply_cover()

        def apply_cover(self) -> None:
            """Oculta el botón si una ventana ocupa su sitio; si no, lo muestra.

            Con el abanico abierto (o plegándose) no se toca: se aplica al
            terminar de plegar. Oculto se sigue abriendo con Super+Espacio o
            con el botón GRID de la barra.
            """
            if self.opened or self.overlay:
                return
            if self.covered and autohide:
                if self.get_visible():
                    self.hover_btn = False
                    self.hide()
            elif not self.get_visible():
                self.reveal()

        def reveal(self) -> None:
            if self.get_visible():
                return
            self.show()
            if not self.overlay:
                self.place(self.closed_rect())
                GLib.timeout_add(150, self._replace_closed)

        def _replace_closed(self) -> bool:
            if not self.overlay and self.get_visible():
                self.place(self.closed_rect())
            return False

        # ── Geometría del abanico (igual que en QML) ───────────────────────
        @property
        def ox(self) -> float:
            if not self.overlay:
                return closed / 2
            return self.panel[0] + (self.panel[2] / 2 if centered else closed / 2)

        @property
        def oy(self) -> float:
            return self.panel[1] + closed / 2 if self.overlay else closed / 2

        def active_apps(self) -> list:
            if self.query:
                return self.results
            if 0 <= self.active_cat < len(cats):
                apps = cats[self.active_cat].get("apps")
                return apps if isinstance(apps, list) else []
            return []

        @staticmethod
        def cat_angle(i: int) -> float:
            if len(cats) <= 1:
                return (min_ang + max_ang) / 2
            return min_ang + sweep * i / (len(cats) - 1)

        @staticmethod
        def cat_reveal(i: int, op: float) -> float:
            return clamp((op - i * 0.055) / 0.60, 0, 1)

        def cat_pos(self, i: int, op: float) -> tuple[float, float]:
            a = math.radians(self.cat_angle(i))
            r = fan_r * ease_out_back(self.cat_reveal(i, op))
            return self.ox + r * math.cos(a), self.oy + r * math.sin(a)

        def app_angle(self, j: int) -> float:
            m = len(self.active_apps())
            c = self.cat_angle(self.active_cat) if 0 <= self.active_cat < len(cats) else (min_ang + max_ang) / 2
            if m <= 1:
                return clamp(c, min_ang, max_ang)
            step = min(15.0, 76.0 / (m - 1))
            span = step * (m - 1)
            start = c - span / 2
            if start < min_ang:
                start = min_ang
            if start + span > max_ang:
                start = max_ang - span
            return start + step * j

        @staticmethod
        def app_reveal(j: int, ap: float) -> float:
            return clamp((ap - j * 0.06) / 0.58, 0, 1)

        def app_pos(self, j: int, ap: float) -> tuple[float, float]:
            a = math.radians(self.app_angle(j))
            r = apps_r * ease_out_back(self.app_reveal(j, ap))
            return self.ox + r * math.cos(a), self.oy + r * math.sin(a)

        def status_line(self) -> str:
            apps = self.active_apps()
            if self.query:
                tail = f"{pad2(self.focus_app + 1)}/{pad2(len(apps))}" if apps else "SIN RESULTADOS"
                return f"BUSCAR  \u25b8  {self.query.upper()}\u258f  \u00b7  {tail}"
            if self.apps_mode and 0 <= self.active_cat < len(cats):
                return (f"CANAL {pad2(self.active_cat + 1)} \u00b7 {cats[self.active_cat].get('label', '')}"
                        f"  \u25b8  {pad2(self.focus_app + 1)}/{pad2(len(apps))} NODO")
            if not cats:
                return "SIN CANALES CONFIGURADOS"
            fc = int(clamp(self.focus_cat, 0, len(cats) - 1))
            return f"CANAL {pad2(fc + 1)}/{pad2(len(cats))} \u00b7 {cats[fc].get('label', '')}  \u25b8  ABRIR"

        # ── Transiciones de estado ─────────────────────────────────────────
        def reset_state(self) -> None:
            self.apps_p.set(0.0)
            self.apps_mode = False
            self.active_cat = -1
            self.focus_cat = 0
            self.focus_app = 0
            self.query = ""
            self.results = []

        def set_query(self, query: str) -> None:
            """Búsqueda: lo escrito sustituye al abanico de apps por los resultados."""
            was_searching = bool(self.query)
            if not query:
                self.back_to_cats()
                return
            self.query = query[:24]
            self.results = search_apps(cfg, self.query)
            self.active_cat = -1
            self.focus_app = 0
            self.apps_mode = True
            if not was_searching:
                self.apps_p.set(0.0)
                self.apps_p.to(1.0, 0.4, ease_out_cubic, time.monotonic())
            self.start_tick()

        def open_fan(self) -> None:
            if self.opened:
                return
            now = time.monotonic()
            self.opened_at = now
            self.reset_state()
            self.opened = True
            if self.collapse_id:
                GLib.source_remove(self.collapse_id)
                self.collapse_id = 0
            if not self.get_visible():
                self.show()
            self.set_expanded(True)
            self.open_p.to(1.0, 0.66, ease_out_cubic, now)
            self.btn_rot.to(90.0, 0.26, ease_out_cubic, now)
            self.clock_text = time.strftime("%H:%M")
            self.grab_keyboard_focus()
            self.start_tick()

        def close_fan(self) -> None:
            if not self.opened:
                return
            now = time.monotonic()
            self.opened = False
            self.apps_p.set(0.0)
            self.apps_mode = False
            self.active_cat = -1
            self.pressed = None
            self.open_p.to(0.0, 0.38, ease_in_cubic, now)
            self.btn_rot.to(0.0, 0.26, ease_out_cubic, now)
            if self.collapse_id:
                GLib.source_remove(self.collapse_id)
            self.collapse_id = GLib.timeout_add(400, self._collapse)
            self.start_tick()

        def _collapse(self) -> bool:
            self.collapse_id = 0
            if not self.opened:
                self.open_p.set(0.0)
                self.set_expanded(False)
                self.apply_cover()
            return False

        def toggle(self) -> None:
            if self.opened:
                self.close_fan()
            else:
                self.open_fan()

        def select_category(self, i: int) -> None:
            if i < 0 or i >= len(cats):
                return
            if self.apps_mode and self.active_cat == i and not self.query:
                self.back_to_cats()
                return
            self.query = ""
            self.results = []
            self.active_cat = i
            self.focus_cat = i
            self.focus_app = 0
            self.apps_mode = True
            self.apps_p.set(0.0)
            self.apps_p.to(1.0, 0.5, ease_out_cubic, time.monotonic(), delay=0.024)
            self.start_tick()

        def back_to_cats(self) -> None:
            self.query = ""
            self.results = []
            self.apps_mode = False
            self.active_cat = -1
            self.apps_p.set(0.0)
            self.focus_app = 0
            self.queue_draw()

        def launch_app(self, j: int) -> None:
            apps = self.active_apps()
            if not self.apps_mode or j < 0 or j >= len(apps):
                return
            app = apps[j]
            if isinstance(app, dict):
                if app.get("desktop"):
                    launch_desktop(str(app["desktop"]))
                elif app.get("cmd"):
                    target = str(app["cmd"]).strip()
                    if target:
                        _spawn(["/bin/sh", "-c", target])
            self.close_fan()

        def grab_keyboard_focus(self) -> None:
            stamp = Gdk.CURRENT_TIME
            try:
                from gi.repository import GdkX11

                gdk_win = self.get_window()
                if isinstance(gdk_win, GdkX11.X11Window):
                    stamp = GdkX11.x11_get_server_time(gdk_win)
            except (ImportError, ValueError, TypeError):
                pass
            self.present_with_time(stamp)

        # ── Animación ──────────────────────────────────────────────────────
        def animating(self, now: float) -> bool:
            return (self.opened or self.open_p.get(now) > 0.01 or self.open_p.busy(now)
                    or self.btn_rot.busy(now) or self.apps_p.busy(now))

        def start_tick(self) -> None:
            if self.tick_id is None:
                self.tick_id = self.add_tick_callback(self._tick)
            self.queue_draw()

        def _tick(self, _widget, _clock) -> bool:
            now = time.monotonic()
            self.invalidate()
            if self.animating(now):
                return True
            self.tick_id = None
            return False

        def invalidate(self) -> None:
            if self.overlay:
                x, y, w, h = self.panel
                self.queue_draw_area(int(x) - 4, int(y) - 4, int(w) + 8, int(h) + 8)
            else:
                self.queue_draw()

        # ── Entrada: ratón ─────────────────────────────────────────────────
        def target_at(self, x: float, y: float):
            """Qué hay bajo el puntero: ("btn",), ("app", j), ("cat", i) o None."""
            now = time.monotonic()
            if math.hypot(x - self.ox, y - self.oy) <= BUTTON_D / 2 + 2:
                return ("btn",)
            if not self.opened:
                return None
            if self.apps_mode:
                ap = self.apps_p.get(now)
                for j in range(len(self.active_apps())):
                    if self.app_reveal(j, ap) <= 0.55:
                        continue
                    cx, cy = self.app_pos(j, ap)
                    if abs(x - cx) <= 23 and -24 <= y - cy <= 22:
                        return ("app", j)
            op = self.open_p.get(now)
            for i in range(len(cats)):
                if self.cat_reveal(i, op) <= 0.55:
                    continue
                cx, cy = self.cat_pos(i, op)
                if abs(x - cx) <= 23 and -24 <= y - cy <= 22:
                    return ("cat", i)
            return None

        def in_panel(self, x: float, y: float) -> bool:
            px, py, pw, ph = self.panel
            return px <= x <= px + pw and py <= y <= py + ph

        def on_motion(self, _w, ev) -> bool:
            target = self.target_at(ev.x, ev.y)
            self.hover_btn = target == ("btn",)
            if target and target[0] == "cat" and not self.apps_mode:
                self.focus_cat = target[1]
            elif target and target[0] == "app" and self.apps_mode:
                self.focus_app = target[1]
            gdk_win = self.get_window()
            if gdk_win is not None:
                name = "pointer" if target else "default"
                gdk_win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name))
            self.invalidate()
            return True

        def on_leave(self, _w, _ev) -> bool:
            if self.hover_btn:
                self.hover_btn = False
                self.invalidate()
            return False

        def on_press(self, _w, ev) -> bool:
            target = self.target_at(ev.x, ev.y)
            if target is None:
                # Clic en el fondo: cierra (como el MouseArea «backdrop» de QML)
                if self.opened and self.overlay and not self.in_panel(ev.x, ev.y):
                    self.close_fan()
                self.pressed = None
                return True
            self.pressed = target if ev.button == 1 else None
            return True

        def on_release(self, _w, ev) -> bool:
            target = self.target_at(ev.x, ev.y)
            pressed, self.pressed = self.pressed, None
            if ev.button != 1 or target is None or target != pressed:
                return True
            if target[0] == "btn":
                self.toggle()
            elif target[0] == "cat":
                self.select_category(target[1])
            elif target[0] == "app":
                self.launch_app(target[1])
            return True

        # ── Entrada: teclado (mismo mapa que handleKey en QML) ──────────────
        def on_key(self, _w, ev) -> bool:
            if not self.opened:
                return False
            k = ev.keyval
            apps = self.active_apps()
            # Escribir busca: letras siempre; cifras, espacio y signos solo si
            # ya hay texto (sueltos siguen eligiendo canal / abriendo).
            mods = ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK
                               | Gdk.ModifierType.MOD4_MASK)
            code = Gdk.keyval_to_unicode(k)
            ch = chr(code) if code else ""
            if not mods and ch and (ch.isalpha() or (self.query and (ch.isdigit() or ch in " .-+_"))):
                self.set_query(self.query + ch)
                self.invalidate()
                return True
            if self.query and k == Gdk.KEY_BackSpace:
                self.set_query(self.query[:-1])
                self.invalidate()
                return True
            if k == Gdk.KEY_Escape:
                if self.apps_mode:
                    self.back_to_cats()
                else:
                    self.close_fan()
            elif k == Gdk.KEY_BackSpace or k in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
                if self.apps_mode:
                    self.back_to_cats()
            elif k in (Gdk.KEY_Left, Gdk.KEY_KP_Left):
                if self.apps_mode and apps:
                    self.focus_app = (self.focus_app - 1) % len(apps)
                elif not self.apps_mode and cats:
                    self.focus_cat = (self.focus_cat - 1) % len(cats)
            elif k in (Gdk.KEY_Right, Gdk.KEY_KP_Right):
                if self.apps_mode and apps:
                    self.focus_app = (self.focus_app + 1) % len(apps)
                elif not self.apps_mode and cats:
                    self.focus_cat = (self.focus_cat + 1) % len(cats)
            elif k in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
                if not self.apps_mode:
                    self.select_category(self.focus_cat)
            elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter, Gdk.KEY_space):
                if self.apps_mode:
                    self.launch_app(self.focus_app)
                else:
                    self.select_category(self.focus_cat)
            elif Gdk.KEY_1 <= k <= Gdk.KEY_9 or Gdk.KEY_KP_1 <= k <= Gdk.KEY_KP_9:
                idx = k - (Gdk.KEY_1 if k <= Gdk.KEY_9 else Gdk.KEY_KP_1)
                if idx < len(cats):
                    self.select_category(idx)
            else:
                return False
            self.invalidate()
            return True

        def on_focus_out(self, _w, _ev) -> bool:
            # Cambio de foco (otra ventana, atajo de teclado): cerrar el abanico
            if self.opened and time.monotonic() - self.opened_at > 0.3:
                self.close_fan()
            return False

        # ── Dibujo: utilidades ─────────────────────────────────────────────
        @staticmethod
        def rounded(cr, x, y, w, h, r) -> None:
            cr.new_sub_path()
            cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
            cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
            cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
            cr.close_path()

        @staticmethod
        def disc(cr, cx, cy, d, fill, fill_a, border=None, border_a=1.0, border_w=0.0) -> None:
            """Círculo con el borde por dentro, como un Rectangle de QML."""
            r = d / 2
            if fill is not None and fill_a > 0:
                cr.set_source_rgba(*fill, fill_a)
                cr.arc(cx, cy, r, 0, 2 * math.pi)
                cr.fill()
            if border is not None and border_w > 0:
                cr.set_source_rgba(*border, border_a)
                cr.set_line_width(border_w)
                cr.arc(cx, cy, r - border_w / 2, 0, 2 * math.pi)
                cr.stroke()

        def layout(self, cr, text, px, weight=Pango.Weight.NORMAL, spacing=0.0, markup=False,
                   width=None, align=Pango.Alignment.LEFT):
            lay = PangoCairo.create_layout(cr)
            desc = Pango.FontDescription()
            desc.set_family(font_family)
            desc.set_absolute_size(px * Pango.SCALE)
            desc.set_weight(weight)
            lay.set_font_description(desc)
            body = text if markup else GLib.markup_escape_text(text)
            if spacing:
                body = f'<span letter_spacing="{int(spacing * 768)}">{body}</span>'  # px -> 1/1024 pt
            lay.set_markup(body, -1)
            if width is not None:
                lay.set_width(int(width * Pango.SCALE))
                lay.set_ellipsize(Pango.EllipsizeMode.END)
                lay.set_alignment(align)
            return lay

        def text_at(self, cr, x, y, text, px, color, alpha=1.0, **kw) -> None:
            if alpha <= 0.01:
                return
            lay = self.layout(cr, text, px, **kw)
            cr.set_source_rgba(*color, alpha)
            cr.move_to(x, y)
            PangoCairo.show_layout(cr, lay)

        def text_centered(self, cr, cx, cy, text, px, color, alpha=1.0, rotation=0.0, **kw) -> tuple[int, int]:
            lay = self.layout(cr, text, px, **kw)
            w, h = lay.get_pixel_size()
            cr.save()
            cr.translate(cx, cy)
            if rotation:
                cr.rotate(math.radians(rotation))
            cr.set_source_rgba(*color, alpha)
            cr.move_to(-w / 2, -h / 2)
            PangoCairo.show_layout(cr, lay)
            cr.restore()
            return w, h

        def with_reveal(self, cr, reveal, pivot, bbox, paint) -> None:
            """Dibuja un nodo con la opacidad y escala de aparición de QML."""
            if reveal <= 0.001:
                return
            opacity = clamp(reveal * 2.4, 0, 1)
            scale = 0.4 + 0.6 * min(1.0, reveal)
            cr.save()
            cr.translate(*pivot)
            cr.scale(scale, scale)
            cr.translate(-pivot[0], -pivot[1])
            if opacity < 0.999:
                cr.rectangle(*bbox)
                cr.clip()
                cr.push_group()
                paint()
                cr.pop_group_to_source()
                cr.paint_with_alpha(opacity)
            else:
                paint()
            cr.restore()

        # ── Dibujo: escena ─────────────────────────────────────────────────
        def on_draw(self, _w, cr) -> bool:
            now = time.monotonic()
            op = self.open_p.get(now)
            ap = self.apps_p.get(now)
            spin = ((now - self.spin_t0) * 20.0) % 360.0 if (self.opened or op > 0.01) else 0.0

            cr.set_operator(cairo.OPERATOR_SOURCE)
            if self.composited:
                cr.set_source_rgba(0, 0, 0, 0)
            else:
                cr.set_source_rgb(*BG)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)

            px, py, pw, ph = self.panel
            if op > 0.01 and self.overlay:
                self.rounded(cr, px + 0.5, py + 0.5, pw - 1, ph - 1, 14)
                cr.set_source_rgba(*BG, 0.90 * op)
                cr.fill_preserve()
                cr.set_source_rgba(*CYAN_DIM, 0.65 * op)
                cr.set_line_width(1)
                cr.stroke()

            self.draw_hud(cr, op, ap, spin)
            if op > 0.01 and self.overlay:
                self.draw_texts(cr, op)
                for i in range(len(cats)):
                    self.draw_category(cr, i, op)
                if self.apps_mode:
                    for j in range(len(self.active_apps())):
                        self.draw_app(cr, j, ap)
            self.draw_button(cr, now)
            return True

        def draw_hud(self, cr, op, ap, spin) -> None:
            """Equivale al Canvas de FanLauncher.qml (retícula, arcos y radios)."""
            ox, oy = self.ox, self.oy
            n = len(cats)

            # 1) Retícula de trazos alrededor del botón (gira lentamente)
            cr.save()
            cr.translate(ox, oy)
            cr.rotate(math.radians(spin))
            cr.set_line_width(1.2)
            cr.set_source_rgba(*CYAN, 0.30 + 0.45 * op)
            for t in range(48):
                ang = t * math.pi / 24
                r1 = 51.5 if t % 4 == 0 else 48.0
                cr.move_to(math.cos(ang) * 44.5, math.sin(ang) * 44.5)
                cr.line_to(math.cos(ang) * r1, math.sin(ang) * r1)
            cr.stroke()
            cr.set_line_width(1.6)
            cr.set_source_rgba(*CYAN, 0.45 + 0.35 * op)
            cr.new_sub_path()
            cr.arc(0, 0, 54.5, -0.9, 0.35)
            cr.new_sub_path()
            cr.arc(0, 0, 54.5, math.pi - 0.35, math.pi + 0.9)
            cr.stroke()
            cr.restore()

            if op < 0.01 or not self.overlay:
                return

            # 2) Esquinas HUD del panel
            px, py, pw, ph = self.panel
            m, ln = 12, 16
            pl, pt, pr, pb = px + m, py + m, px + pw - m, py + ph - m
            cr.set_source_rgba(*CYAN, 0.55 * min(1, op * 1.4))
            cr.set_line_width(1.6)
            for pts in (
                ((pl, pt + ln), (pl, pt), (pl + ln, pt)),
                ((pr - ln, pt), (pr, pt), (pr, pt + ln)),
                ((pr, pb - ln), (pr, pb), (pr - ln, pb)),
                ((pl + ln, pb), (pl, pb), (pl, pb - ln)),
            ):
                cr.move_to(*pts[0])
                cr.line_to(*pts[1])
                cr.line_to(*pts[2])
            cr.stroke()

            if n == 0:
                return

            # 3) Sector del abanico sobre el borde de la retícula
            a0 = math.radians(self.cat_angle(0))
            a1 = math.radians(self.cat_angle(n - 1))
            if n == 1:
                a0, a1 = a0 - 0.2, a1 + 0.2
            cr.set_source_rgba(*CYAN, 0.55 * min(1, op * 1.3))
            cr.set_line_width(1.4)
            cr.new_sub_path()
            cr.arc(ox, oy, 54.5, a0, a1)
            cr.stroke()

            # 4) Arco guía de categorías (punteado) a radio fanR
            cr.set_source_rgba(*CYAN, 0.32 * min(1, op * 1.4))
            cr.set_line_width(1)
            cr.set_dash([2, 6])
            cr.new_sub_path()
            cr.arc(ox, oy, fan_r, a0, a1)
            cr.stroke()
            cr.set_dash([])

            # 5) Radios tenues y radios activos hacia cada categoría
            cr.set_source_rgba(*CYAN, 0.10 * op)
            cr.set_line_width(1)
            for k in range(n):
                ak = math.radians(self.cat_angle(k))
                cr.move_to(ox + math.cos(ak) * 60, oy + math.sin(ak) * 60)
                cr.line_to(ox + math.cos(ak) * fan_r, oy + math.sin(ak) * fan_r)
            cr.stroke()
            for k in range(n):
                rev = self.cat_reveal(k, op)
                if rev <= 0.02:
                    continue
                ak = math.radians(self.cat_angle(k))
                rk = max(60.0, fan_r * ease_out_back(rev) - 24)
                focused = (not self.apps_mode) and k == self.focus_cat
                active = k == self.active_cat or focused
                cr.set_source_rgba(*(ICE if focused else CYAN), (0.85 if active else 0.30) * min(1, rev * 1.5))
                cr.set_line_width(1.8 if active else 1.1)
                cr.move_to(ox + math.cos(ak) * 57, oy + math.sin(ak) * 57)
                cr.line_to(ox + math.cos(ak) * rk, oy + math.sin(ak) * rk)
                cr.stroke()

            # 6) Segundo arco: aplicaciones de la categoría activa
            apps = self.active_apps()
            if self.apps_mode and apps:
                mm = len(apps)
                b0 = math.radians(self.app_angle(0))
                b1 = math.radians(self.app_angle(mm - 1))
                if mm == 1:
                    b0, b1 = b0 - 0.2, b1 + 0.2
                cr.set_source_rgba(*CYAN, 0.34 * ap)
                cr.set_line_width(1)
                cr.set_dash([2, 5])
                cr.new_sub_path()
                cr.arc(ox, oy, apps_r, b0, b1)
                cr.stroke()
                cr.set_dash([])
                for j in range(mm):
                    arev = self.app_reveal(j, ap)
                    if arev <= 0.02:
                        continue
                    aj = math.radians(self.app_angle(j))
                    rj = max(60.0, apps_r * ease_out_back(arev) - 24)
                    foc = j == self.focus_app
                    cr.set_source_rgba(*(ICE if foc else CYAN), (0.70 if foc else 0.22) * min(1, arev * 1.6))
                    cr.set_line_width(1.8 if foc else 1.0)
                    cr.move_to(ox + math.cos(aj) * 57, oy + math.sin(aj) * 57)
                    cr.line_to(ox + math.cos(aj) * rj, oy + math.sin(aj) * rj)
                    cr.stroke()

        def draw_texts(self, cr, op) -> None:
            px, py, pw, ph = self.panel
            head_x = px + 44 if centered else px + 116
            head_y = py + 14
            head_w = (pw / 2 - 44 - 28) if centered else (pw - 116 - 18)

            self.text_at(cr, head_x, head_y, "ALPHA-1 <span foreground='#2b93ad'>//</span> APP GRID", 13, ICE, op,
                         weight=Pango.Weight.BOLD, spacing=2.2, markup=True, width=head_w)
            self.text_at(cr, head_x, head_y + 20, self.status_line(), 9, CYAN, op * 0.95,
                         weight=Pango.Weight.SEMIBOLD, spacing=1.3, width=head_w)
            if centered:
                mode = "MODO APPS" if self.apps_mode else "MODO GRID"
                self.text_at(cr, px + pw - 214, head_y + 1, f"{mode}  //  SECTOR 07  //  {self.clock_text}", 8, DIM,
                             op * 0.95, spacing=1.1, width=200, align=Pango.Alignment.RIGHT)

            cr.set_source_rgba(*CYAN_DIM, op * 0.85)
            cr.rectangle((px + pw / 2 - 22) if centered else (px + 116), py + ph - 36, 44, 1.5)
            cr.fill()
            if self.query:
                hint = "ENTER LANZAR  \u00b7  \u2190 \u2192 ELEGIR  \u00b7  \u232b BORRAR  \u00b7  ESC VOLVER"
            elif self.apps_mode:
                hint = "ENTER LANZAR  \u00b7  \u2190 \u2192 NAVEGAR  \u00b7  \u2191 VOLVER  \u00b7  ESCRIBE: BUSCAR"
            else:
                hint = "ENTER ABRIR  \u00b7  \u2190 \u2192 NAVEGAR  \u00b7  ESCRIBE PARA BUSCAR  \u00b7  ESC CERRAR"
            self.text_at(cr, px, py + ph - 28, hint, 8, DIM, op * 0.95, spacing=1.1, width=pw,
                         align=Pango.Alignment.CENTER)

        def draw_category(self, cr, i, op) -> None:
            reveal = self.cat_reveal(i, op)
            cx, cy = self.cat_pos(i, op)
            cat = cats[i] if isinstance(cats[i], dict) else {}
            active = self.active_cat == i
            focused = self.focus_cat == i

            def paint() -> None:
                if active:
                    self.disc(cr, cx, cy + 1, 46, CYAN, 0x38 / 255)
                elif focused:
                    self.disc(cr, cx, cy + 1, 46, CYAN, 0x24 / 255)
                if active:
                    self.disc(cr, cx, cy, 40, CYAN, 1.0, ICE, 1.0, 1.8)
                    glyph = BG
                elif focused:
                    self.disc(cr, cx, cy, 40, FOCUS_CAT, 1.0, CYAN, 1.0, 1.3)
                    glyph = ICE
                else:
                    self.disc(cr, cx, cy, 40, PANEL, 0xF2 / 255, CYAN_DIM, 0x99 / 255, 1.3)
                    glyph = CYAN
                self.text_centered(cr, cx, cy, str(cat.get("glyph") or "?"), 17, glyph)

            self.with_reveal(cr, reveal, (cx, cy + 11), (cx - 60, cy - 23, 120, 66), paint)

        def draw_app(self, cr, j, ap) -> None:
            apps = self.active_apps()
            reveal = self.app_reveal(j, ap)
            cx, cy = self.app_pos(j, ap)
            app = apps[j] if isinstance(apps[j], dict) else {}
            focused = self.apps_mode and self.focus_app == j

            def paint() -> None:
                if focused:
                    self.disc(cr, cx, cy + 2, 48, CYAN, 0x33 / 255)
                    self.disc(cr, cx, cy + 1, 42, FOCUS_APP, 1.0, ICE, 1.0, 1.7)
                else:
                    self.disc(cr, cx, cy + 1, 42, PANEL, 0xF2 / 255, CYAN_DIM, 0xB3 / 255, 1.2)
                self.text_centered(cr, cx, cy + 1, str(app.get("glyph") or "?"), 16, ICE if focused else CYAN)

                # Etiqueta con pastilla oscura para leerse sobre cualquier fondo
                lay = self.layout(cr, str(app.get("label") or ""), 8, weight=Pango.Weight.SEMIBOLD, spacing=0.4)
                tw, th = lay.get_pixel_size()
                pill_w, pill_h = tw + 12, 17
                pill_x, pill_y = cx - pill_w / 2, cy + 25
                self.rounded(cr, pill_x + 0.5, pill_y + 0.5, pill_w - 1, pill_h - 1, 4)
                if focused:
                    cr.set_source_rgba(*FOCUS_CAT, 0xF2 / 255)
                else:
                    cr.set_source_rgba(*PANEL, 0xE6 / 255)
                cr.fill_preserve()
                if focused:
                    cr.set_source_rgba(*CYAN, 1.0)
                else:
                    cr.set_source_rgba(*CYAN_DIM, 0x66 / 255)
                cr.set_line_width(1)
                cr.stroke()
                cr.set_source_rgba(*(ICE if focused else STEEL), 1.0)
                cr.move_to(cx - tw / 2, pill_y + (pill_h - th) / 2)
                PangoCairo.show_layout(cr, lay)

            self.with_reveal(cr, reveal, (cx, cy + 13), (cx - 80, cy - 24, 160, 72), paint)

        def draw_button(self, cr, now) -> None:
            ox, oy = self.ox, self.oy
            lit = self.opened or self.hover_btn
            # Halos translúcidos
            self.disc(cr, ox, oy, BUTTON_D + 30, CYAN, (0x10 / 255) * (1.0 if lit else 0.72))
            self.disc(cr, ox, oy, BUTTON_D + 14, CYAN, (0x1F / 255) * (1.0 if lit else 0.55))
            # Disco principal y anillo interior
            self.disc(cr, ox, oy, BUTTON_D, RAISED if lit else PANEL, 0xF5 / 255, ICE if lit else CYAN, 1.0, 1.5)
            self.disc(cr, ox, oy, BUTTON_D - 10, None, 0, CYAN_DIM, 0x40 / 255, 1.0)
            # Icono: rejilla (cerrado) / aspa (abierto), rota al abrir
            self.text_centered(cr, ox, oy, "\uf00d" if self.opened else "\uf00a", 21, ICE if lit else CYAN,
                               rotation=self.btn_rot.get(now))

    # ── Arranque ───────────────────────────────────────────────────────────
    server = CommandServer(socket_path(), inbox)
    server.start()

    win = Fan()
    win.place(win.closed_rect())
    win.realize()
    win.shape_combine_region(win.circle_region())
    win.show()
    win.place(win.closed_rect())
    # Algunos gestores recolocan la ventana al mapearla: reafirma la posición.
    GLib.timeout_add(300, lambda: (not win.overlay and win.place(win.closed_rect())) and False)

    try:
        from gi.repository import GdkX11

        gdk_win = win.get_window()
        if isinstance(gdk_win, GdkX11.X11Window):
            if autohide:
                focus.watch_cover(win.closed_rect(), lambda c: inbox.put("_cover:1" if c else "_cover:0"))
            focus.start(int(gdk_win.get_xid()))
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"alpha-launcher: i3 IPC desactivado: {exc}\n")

    def poll_commands() -> bool:
        while True:
            try:
                cmd = inbox.get_nowait()
            except queue.Empty:
                break
            if cmd in ("toggle", "menu"):
                win.toggle()
            elif cmd == "open":
                win.open_fan()
            elif cmd == "close":
                win.close_fan()
            elif cmd == "quit":
                Gtk.main_quit()
            elif cmd.startswith("_cover:"):
                win.set_covered(cmd.endswith("1"))
        return True

    GLib.timeout_add(40, poll_commands)

    def request_quit(*_args) -> bool:
        Gtk.main_quit()
        return False

    for sig in (signal.SIGINT, signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, request_quit)

    sys.stderr.write(
        f"alpha-launcher: backend GTK activo ({'con' if win.composited else 'sin'} compositor)\n"
    )
    sys.stderr.flush()
    Gtk.main()

    server.stop()
    focus.stop()
    try:
        socket_path().unlink()
    except OSError:
        pass
    return 0
