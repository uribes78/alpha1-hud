#!/usr/bin/env python3
"""Genera el fondo de pantalla HUD "ALPHA-1" (estética Tron 2010 / Jason Bourne HUD).

Uso:
    python3 generate_wallpaper.py                 # 1920x1080 -> alpha1-hud-1920x1080.png
    python3 generate_wallpaper.py --size 2560x1440
    python3 generate_wallpaper.py --out ~/Pictures/alpha1.png

Solo requiere Pillow. Todo se dibuja en un lienzo 2x (supersampling) y se reduce
con LANCZOS para que los trazos de 1 px queden finos y limpios.
"""
from __future__ import annotations

import argparse
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ── Paleta ALPHA-1 ─────────────────────────────────────────────────────────────
PAL = {
    "bg0": (4, 8, 12),
    "bg1": (10, 20, 28),
    "bg2": (16, 32, 43),
    "line": (28, 51, 64),
    "cyan": (82, 227, 255),
    "cyan2": (43, 147, 173),
    "cyan3": (22, 76, 92),
    "ice": (232, 247, 255),
    "steel": (143, 179, 196),
    "dim": (86, 115, 131),
    "amber": (255, 180, 84),
    "green": (88, 245, 176),
    "red": (255, 77, 94),
}

# ── Modo «vivo» (--live) ───────────────────────────────────────────────────────
# Las lecturas de adorno del fondo se dejan en blanco y se anota en un JSON
# dónde iban y con qué estilo; widgets/alpha_desktop.py escribe ahí datos
# reales (hora, CPU, memoria, batería, red). Clave: el texto de adorno (o
# (texto, tamaño) si se repite); valor: plantilla con campos {entre llaves}.
LIVE = {
    "NODE 07  ·  UPLINK STABLE": "{host}  ·  {net_state}",
    "LAT 37.9763 N    LON 23.7358 E": "{date}",
    ("UPLINK", 10.5): "ACTIVO",
    "00:35:32": "{uptime}",
    ("TRANSMIT", 10.5): "CARGA",
    "ON": "{load}",
    "AZIMUTH": "CPU",
    ("046°", 24): "{cpu}",
    "ELEV 12°": "{temp}",
    "RANGE": "MEMORIA",
    "22.50": "{mem}",
    "GAIN 4.0": "{mem_total}",
    "LOCK": "{bat_label}",
    "STABLE": "{bat}",
    "SIGNAL": "{net_label}",
    "03/12": "{net_value}",
    ("046°", 19): "{time}",
    "COMPASS // HDG": "HORA LOCAL",
    "SECTOR 7G  ·  37.9763N 23.7358E": "{os}",
    "UPLINK 00:35:32  ·  TRANSMIT ON": "{rates}",
    "SIGNAL 03/12": "{ip}",
}

FONT_CANDIDATES = [
    "~/.local/share/fonts/JetBrains-Mono-Nerd-Font-Complete.ttf",
    "~/.local/share/fonts/JetBrainsMonoNerdFont-Regular.ttf",
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
]


def find_font() -> str:
    for cand in FONT_CANDIDATES:
        p = Path(os.path.expanduser(cand))
        if p.is_file():
            return str(p)
    raise SystemExit("No se encontró una fuente monoespaciada para generar el fondo.")


def rgba(color: str, alpha: int) -> tuple[int, int, int, int]:
    r, g, b = PAL[color]
    return (r, g, b, max(0, min(255, int(alpha))))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def polar(cx: float, cy: float, r: float, deg: float) -> tuple[float, float]:
    rad = math.radians(deg)
    return cx + r * math.cos(rad), cy + r * math.sin(rad)


class Canvas:
    """Dibuja en coordenadas base (1920x1080) escaladas a un lienzo supersampleado."""

    def __init__(self, width: int, height: int, ss: int = 2, live: bool = False):
        self.live = live
        self.live_items: list[dict] = []
        self.out_w, self.out_h = width, height
        self.ss = ss
        self.W, self.H = width * ss, height * ss
        self.k = self.W / 1920.0  # factor de escala base -> lienzo
        # Tamaño del lienzo en unidades base: los elementos anclados a los
        # bordes (esquinas, pie, rejilla) deben usar esto y no los píxeles de
        # salida, o quedan descolocados en resoluciones distintas de 1920x1080.
        self.base_w, self.base_h = 1920.0, self.H / self.k
        self.font_path = find_font()
        self._fonts: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}
        self.bg = self._background()
        self.glow = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        self.dg = ImageDraw.Draw(self.glow)
        self.ov = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ov)

    # ── utilidades ────────────────────────────────────────────────────────────
    def s(self, v: float) -> float:
        return v * self.k

    def font(self, size: float, bold: bool = False) -> ImageFont.FreeTypeFont:
        key = (int(round(self.s(size))), bold)
        if key not in self._fonts:
            f = ImageFont.truetype(self.font_path, key[0])
            try:  # fuentes variables: intenta seleccionar un peso concreto
                f.set_variation_by_name("Bold" if bold else "Regular")
            except Exception:
                pass
            self._fonts[key] = f
        return self._fonts[key]

    def _background(self) -> Image.Image:
        # Gradiente radial + vertical calculado a baja resolución y ampliado.
        gw, gh = 240, 135
        small = Image.new("RGB", (gw, gh))
        px = small.load()
        for y in range(gh):
            v = y / (gh - 1)
            for x in range(gw):
                u = x / (gw - 1)
                d = math.hypot((u - 0.63) * 1.0, (v - 0.50) * 1.35)
                g = max(0.0, 1.0 - d / 0.68) ** 1.7
                r = 4 + 11 * g + 2 * (1 - v)
                gg = 8 + 21 * g + 3 * (1 - v)
                b = 12 + 30 * g + 5 * (1 - v)
                px[x, y] = (int(r), int(gg), int(b))
        bg = small.resize((self.W, self.H), Image.BICUBIC).convert("RGBA")

        # Grano fino para evitar banding en el degradado.
        rnd = random.Random(1010)
        noise = Image.new("L", (self.W // 3, self.H // 3))
        noise.putdata(bytes(128 + rnd.randint(-7, 7) for _ in range((self.W // 3) * (self.H // 3))))
        noise = noise.resize((self.W, self.H), Image.BILINEAR)
        grain = Image.merge("RGBA", (noise, noise, noise, Image.new("L", noise.size, 12)))
        bg = Image.alpha_composite(bg, Image.blend(Image.new("RGBA", bg.size, (0, 0, 0, 0)), grain, 0.5))
        return bg

    # ── primitivas de dibujo (coordenadas base) ───────────────────────────────
    def line(self, p0, p1, color, alpha, width=1.0, glow=0.0):
        pts = [(self.s(p0[0]), self.s(p0[1])), (self.s(p1[0]), self.s(p1[1]))]
        w = max(1, int(round(self.s(width))))
        self.d.line(pts, fill=rgba(color, alpha), width=w)
        if glow > 0:
            self.dg.line(pts, fill=rgba(color, alpha * glow), width=max(1, int(round(self.s(width * 3)))))

    def rect(self, box, color, alpha, outline=None, width=1.0, glow=0.0):
        b = [self.s(v) for v in box]
        if outline:
            w = max(1, int(round(self.s(width))))
            self.d.rectangle(b, outline=rgba(outline, alpha), width=w)
            if glow > 0:
                self.dg.rectangle(b, outline=rgba(outline, alpha * glow), width=max(1, int(round(self.s(width * 2.5)))))
        else:
            self.d.rectangle(b, fill=rgba(color, alpha))
            if glow > 0:
                self.dg.rectangle(b, fill=rgba(color, alpha * glow))

    def circle(self, cx, cy, r, color, alpha, width=1.0, fill=False, glow=0.0):
        box = [self.s(cx - r), self.s(cy - r), self.s(cx + r), self.s(cy + r)]
        if fill:
            self.d.ellipse(box, fill=rgba(color, alpha))
            if glow > 0:
                self.dg.ellipse(box, fill=rgba(color, alpha * glow))
            return
        w = max(1, int(round(self.s(width))))
        self.d.ellipse(box, outline=rgba(color, alpha), width=w)
        if glow > 0:
            self.dg.ellipse(box, outline=rgba(color, alpha * glow), width=max(1, int(round(self.s(width * 2.5)))))

    def arc(self, cx, cy, r, start, end, color, alpha, width=1.0, glow=0.0):
        box = [self.s(cx - r), self.s(cy - r), self.s(cx + r), self.s(cy + r)]
        w = max(1, int(round(self.s(width))))
        self.d.arc(box, start, end, fill=rgba(color, alpha), width=w)
        if glow > 0:
            self.dg.arc(box, start, end, fill=rgba(color, alpha * glow), width=max(1, int(round(self.s(width * 3)))))

    def dashed_ring(self, cx, cy, r, color, alpha, width=2.5, step=6.0, frac=0.38, offset=0.0, glow=0.0):
        a = offset
        while a < offset + 360 - 1e-6:
            self.arc(cx, cy, r, a, a + step * frac, color, alpha, width, glow)
            a += step

    def tick_ring(self, cx, cy, r, color, alpha, width=1.0, step=5.0, major_every=5,
                  minor_len=6.0, major_len=13.0, inward=False, offset=0.0):
        n = int(round(360 / step))
        sign = -1 if inward else 1
        for i in range(n):
            a = offset + i * step
            major = (major_every and i % major_every == 0)
            ln = major_len if major else minor_len
            al = alpha if major else alpha * 0.55
            p0 = polar(cx, cy, r, a)
            p1 = polar(cx, cy, r + sign * ln, a)
            self.line(p0, p1, color, al, width if major else max(0.7, width * 0.7))

    def text(self, x, y, txt, size, color, alpha, spacing=0.0, bold=False,
             anchor="la", glow=0.0, fill_shadow=False):
        """Texto con letter-spacing (PIL no lo trae). anchor: l/m/r + a/m/b (vertical)."""
        f = self.font(size, bold)
        sp = self.s(spacing)
        widths = [self.d.textlength(ch, font=f) for ch in txt]
        total = sum(widths) + sp * max(0, len(txt) - 1)
        ax, ay = anchor[0], anchor[1]
        h = f.size
        x0 = self.s(x) - (total if ax == "r" else total / 2 if ax == "m" else 0)
        if ay == "m":
            y0 = self.s(y) - h * 0.62
        elif ay == "b":
            y0 = self.s(y) - h
        else:
            y0 = self.s(y)
        if self.live:
            template = LIVE.get((txt, size), LIVE.get(txt))
            if template is not None:
                # No se pinta: se anota para el widget (coordenadas en píxeles de salida)
                self.live_items.append({
                    "text": template, "anchor": ax,
                    "x": round(self.s(x) / self.ss, 2),
                    "baseline": round((y0 + f.getmetrics()[0]) / self.ss, 2),
                    "size": round(f.size / self.ss, 2), "spacing": round(sp / self.ss, 2),
                    "color": list(PAL[color]), "alpha": alpha, "bold": bool(bold),
                })
                return total / self.k
        target = self.dg if glow > 0 else self.d
        cx = x0
        for ch, w in zip(txt, widths):
            target.text((cx, y0), ch, font=f, fill=rgba(color, alpha),
                        stroke_width=1 if (bold and fill_shadow) else 0,
                        stroke_fill=rgba(color, alpha))
            cx += w + sp
        return total / self.k  # ancho en unidades base

    def corner_brackets(self, inset=14, arm=26, color="cyan", alpha=115, width=1.5):
        Wb, Hb = self.base_w, self.base_h
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            x = inset if sx > 0 else Wb - inset
            y = inset if sy > 0 else Hb - inset
            self.line((x, y), (x + sx * arm, y), color, alpha, width)
            self.line((x, y), (x, y + sy * arm), color, alpha, width)
            # pequeño remate
            self.rect((min(x, x + sx * 3), min(y, y + sy * 3), max(x, x + sx * 3), max(y, y + sy * 3)), color, alpha)

    # ── composición ───────────────────────────────────────────────────────────
    def draw_grid(self):
        Wb, Hb = self.base_w, self.base_h
        for x in range(0, int(Wb) + 1, 60):
            major = x % 240 == 0
            self.line((x, 0), (x, Hb), "cyan", 15 if major else 7, 1)
        for y in range(0, int(Hb) + 1, 60):
            major = y % 240 == 0
            self.line((0, y), (Wb, y), "cyan", 15 if major else 7, 1)

    def draw_reticle(self, cx=1290.0, cy=560.0):
        R = 326.0
        # halo de neón (capa que luego se desenfoca)
        self.circle(cx, cy, R, "cyan", 150, 3, glow=1)
        self.circle(cx, cy, 250, "cyan", 90, 2, glow=1)
        self.circle(cx, cy, 188, "cyan", 110, 2, glow=1)
        for a0, a1, w, al in ((-78, -30, 4.0, 230), (62, 108, 4.0, 200), (150, 172, 3.0, 150), (-12, 12, 2.5, 130)):
            self.arc(cx, cy, R + 24, a0, a1, "cyan", al, w, glow=0.9)

        # anillos
        self.circle(cx, cy, R, "cyan", 135, 2.0)
        self.arc(cx, cy, R - 9, 0, 360, "cyan2", 70, 1.0)
        self.dashed_ring(cx, cy, 300, "cyan", 100, width=3.0, step=6.0, frac=0.34)
        self.circle(cx, cy, 250, "cyan", 85, 1.2)
        self.tick_ring(cx, cy, 250, "cyan", 120, 1.2, step=3.0, major_every=5, minor_len=5, major_len=11, inward=True)
        self.circle(cx, cy, 186, "cyan", 110, 1.4)
        self.circle(cx, cy, 182, "cyan", 26, 0, fill=True)
        self.dashed_ring(cx, cy, 168, "cyan2", 100, width=3.5, step=9.0, frac=0.30, offset=3)
        self.circle(cx, cy, 92, "cyan", 75, 1.2)
        self.circle(cx, cy, 88, "cyan", 18, 0, fill=True)

        # marcas exteriores (como la imagen de referencia)
        self.tick_ring(cx, cy, R, "cyan", 150, 1.4, step=5.0, major_every=6, minor_len=6, major_len=15)
        for a in (-60, -45, 30, 45, 120, 135, 210, 225, 300, 315):
            p0 = polar(cx, cy, R + 22, a)
            p1 = polar(cx, cy, R + 34, a)
            self.line(p0, p1, "cyan", 70, 1.0)

        # radios tenues
        for a in range(0, 360, 30):
            p0 = polar(cx, cy, 250, a)
            p1 = polar(cx, cy, R - 9, a)
            self.line(p0, p1, "cyan", 22, 1)

        # mirilla central
        self.line((cx - 452, cy), (cx - 46, cy), "cyan", 105, 1.4)
        self.line((cx + 46, cy), (cx + 452, cy), "cyan", 105, 1.4)
        self.line((cx, cy - 420), (cx, cy - 40), "cyan", 105, 1.4)
        self.line((cx, cy + 40), (cx, cy + 420), "cyan", 105, 1.4)
        for d in range(60, 240, 10):
            ln = 9 if d % 50 == 0 else 5
            self.line((cx - d, cy - ln), (cx - d, cy + ln), "cyan", 95 if d % 50 == 0 else 55, 1)
            self.line((cx + d, cy - ln), (cx + d, cy + ln), "cyan", 95 if d % 50 == 0 else 55, 1)
            self.line((cx - ln, cy - d), (cx + ln, cy - d), "cyan", 95 if d % 50 == 0 else 55, 1)
            self.line((cx - ln, cy + d), (cx + ln, cy + d), "cyan", 95 if d % 50 == 0 else 55, 1)
        self.circle(cx, cy, 11, "cyan", 180, 1.4, glow=1)
        self.circle(cx, cy, 2.4, "cyan", 230, 0, fill=True)

        # marcadores brillantes sobre el anillo
        for a in (-32, 64, 152, 243):
            p = polar(cx, cy, R, a)
            self.circle(p[0], p[1], 4.5, "cyan", 235, 0, fill=True, glow=1)

        # escala vertical tipo HUD (derecha)
        sx = cx + 396
        for i, yy in enumerate(range(int(cy - 150), int(cy + 151), 10)):
            ln = 14 if i % 5 == 0 else 6
            self.line((sx, yy), (sx + ln, yy), "cyan", 120 if i % 5 == 0 else 55, 1.2 if i % 5 == 0 else 1)
        for i, val in enumerate((30, 20, 10, 0, -10, -20, -30)):
            yy = cy - 150 + i * 50
            self.text(sx + 22, yy, f"{val:+03d}" if val != 0 else "000", 10.5, "steel", 150, 1.2, anchor="lm")
        self.line((sx, cy - 160), (sx, cy - 150), "cyan", 130, 1.2)
        self.line((sx, cy + 150), (sx, cy + 160), "cyan", 130, 1.2)

        # rótulos alrededor
        self.text(cx - 404, cy - 238, "AZIMUTH", 11, "dim", 190, 2.2)
        self.text(cx - 404, cy - 218, "046°", 24, "ice", 215, 2.0)
        self.text(cx - 404, cy - 182, "ELEV 12°", 11, "steel", 150, 2.0)
        self.line((cx - 404, cy - 160), (cx - 250, cy - 160), "cyan", 70, 1)

        self.text(cx + 300, cy - 238, "RANGE", 11, "dim", 190, 2.2)
        self.text(cx + 300, cy - 218, "22.50", 24, "ice", 215, 2.0)
        self.text(cx + 300, cy - 182, "GAIN 4.0", 11, "steel", 150, 2.0)
        self.line((cx + 300, cy - 160), (cx + 420, cy - 160), "cyan", 70, 1)

        self.text(cx - 404, cy + 206, "LOCK", 11, "dim", 190, 2.2)
        self.text(cx - 404, cy + 228, "STABLE", 15, "cyan", 210, 2.4)
        self.circle(cx - 318, cy + 238, 3.2, "green", 220, 0, fill=True, glow=1)
        self.line((cx - 404, cy + 258), (cx - 250, cy + 258), "cyan", 70, 1)

        self.text(cx + 300, cy + 206, "SIGNAL", 11, "dim", 190, 2.2)
        for i, h in enumerate((8, 14, 20, 12, 26)):
            bx = cx + 300 + i * 9
            self.rect((bx, cy + 250 - h, bx + 5, cy + 250), "cyan", 210 if i != 3 else 90)
        self.text(cx + 356, cy + 238, "03/12", 13, "ice", 190, 1.6, anchor="lm")

    def draw_compass(self, cx=206.0, cy=876.0, r=66.0, bearing=46.0):
        self.circle(cx, cy, r, "cyan", 95, 1.4, glow=0.8)
        self.circle(cx, cy, r - 9, "cyan", 70, 1.0)
        self.tick_ring(cx, cy, r - 9, "cyan", 130, 1.2, step=10.0, major_every=3, minor_len=5, major_len=10, inward=True)
        self.dashed_ring(cx, cy, r + 8, "cyan2", 80, width=2.5, step=12.0, frac=0.3)
        # aguja
        tip = polar(cx, cy, r - 15, bearing - 90)
        left = polar(cx, cy, 8, bearing - 90 + 110)
        right = polar(cx, cy, 8, bearing - 90 - 110)
        self.line(left, tip, "cyan", 220, 2.2, glow=1.2)
        self.line(right, tip, "cyan2", 170, 1.6)
        self.line((cx, cy - 3), (cx, cy - 3), "cyan", 0, 1)
        self.text(cx, cy + 1, "046°", 19, "ice", 220, 1.0, anchor="mm")
        self.text(cx, cy - r - 16, "N", 11, "cyan", 170, 2.0, anchor="mm")
        self.text(cx, cy + r + 22, "COMPASS // HDG", 9.5, "dim", 180, 2.0, anchor="mm")

    def draw_title_block(self):
        x, y = 100, 196
        w1 = self.text(x, y, "ALPHA-1", 58, "ice", 228, 12, bold=True)
        self.text(x + w1 + 26, y + 33, "// GRID OS", 19, "cyan2", 225, 4.0)
        self.line((x, y + 82), (x + 560, y + 82), "cyan", 60, 1)
        self.line((x, y + 82), (x + 150, y + 82), "cyan", 220, 3, glow=1)
        for i in range(0, 7):
            self.line((x + 170 + i * 14, y + 78), (x + 170 + i * 14, y + 86), "cyan", 70, 1)
        self.rect((x, y + 80, x + 6, y + 84), "cyan", 230)

        self.text(x, y + 108, "NODE 07  ·  UPLINK STABLE", 14.5, "steel", 200, 3.0)
        self.text(x, y + 136, "LAT 37.9763 N    LON 23.7358 E", 14.5, "cyan2", 200, 2.4)
        w_ready = self.text(x, y + 164, "SYS // READY", 12.5, "ice", 170, 2.6)
        self.circle(x + w_ready + 14, y + 172, 3.0, "green", 220, 0, fill=True, glow=1)
        self.line((x + w_ready + 28, y + 172), (x + 330, y + 172), "line", 200, 1.2)

        # mini lecturas decorativas
        rows = (("UPLINK", "00:35:32"), ("TRANSMIT", "ON"))
        for i, (k, v) in enumerate(rows):
            yy = y + 196 + i * 20
            self.text(x, yy, k, 10.5, "dim", 190, 2.2)
            self.text(x + 150, yy, v, 10.5, "steel", 190, 2.0)

    def draw_topline(self):
        Wb = self.base_w
        y = 62
        self.line((0, y), (640, y), "cyan", 70, 1)
        self.line((250, y), (340, y), "cyan", 220, 2.5, glow=1)
        for i in range(0, 9):
            self.line((250 + i * 24, y - 4), (250 + i * 24, y + 4), "cyan", 80, 1)
        self.text(660, y - 7, "SYS.GRID // ALPHA-1", 10.5, "steel", 160, 2.4)
        self.line((Wb - 520, y), (Wb, y), "cyan", 60, 1)
        self.text(Wb - 100, y - 7, "SECTOR 7G  ·  37.9763N 23.7358E", 10.5, "steel", 160, 2.2, anchor="ra")
        self.line((Wb - 100, y - 14), (Wb - 100, y), "cyan", 200, 2)

    def draw_footer(self):
        Wb, Hb = self.base_w, self.base_h
        y = Hb - 58
        # bloque inferior derecho
        self.text(Wb - 96, y, "UPLINK 00:35:32  ·  TRANSMIT ON", 11, "steel", 175, 2.2, anchor="ra")
        bars_x = Wb - 96 - 150
        self.line((Wb - 96 - 250, y + 28), (Wb - 96, y + 28), "line", 170, 1.2)
        self.text(bars_x - 10, y + 20, "SIGNAL 03/12", 10.5, "dim", 190, 2.0, anchor="ra")
        for i, h in enumerate((9, 15, 21, 27, 17, 11)):
            bx = Wb - 96 - (6 - i) * 9
            self.rect((bx, y + 44 - h, bx + 5, y + 44), "cyan", 200 if i < 4 else 90)
        # bloque inferior izquierdo (debajo del compás)
        self.text(100, y + 18, "ALPHA-1 // HUD v1.0", 10, "dim", 150, 2.2)

    def compose(self) -> Image.Image:
        self.draw_grid()
        self.draw_topline()
        self.draw_title_block()
        self.draw_reticle()
        self.draw_compass()
        self.draw_footer()
        self.corner_brackets()

        # 1) fondo; 2) neón desenfocado debajo del trazo nítido; 3) trazos y texto; 4) viñeta
        img = self.bg.copy()
        glow = self.glow.filter(ImageFilter.GaussianBlur(radius=self.s(7)))
        img = Image.alpha_composite(img, glow)
        img = Image.alpha_composite(img, self.ov)
        img = Image.alpha_composite(img, self._vignette())
        return img.resize((self.out_w, self.out_h), Image.LANCZOS).convert("RGB")

    def _vignette(self) -> Image.Image:
        gw, gh = 240, 135
        small = Image.new("L", (gw, gh))
        px = small.load()
        for y in range(gh):
            v = y / (gh - 1)
            for x in range(gw):
                u = x / (gw - 1)
                d = math.hypot((u - 0.5) * 1.1, (v - 0.5) * 1.25)
                a = max(0.0, (d - 0.42) / 0.42) ** 1.8
                px[x, y] = int(min(170, a * 190))
        alpha = small.resize((self.W, self.H), Image.BICUBIC)
        layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        layer.putalpha(alpha)
        return layer


def main() -> None:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Genera el fondo HUD ALPHA-1.")
    ap.add_argument("--size", default="1920x1080", help="resolución WxH (por defecto 1920x1080)")
    ap.add_argument("--out", default=None, help="ruta de salida PNG")
    ap.add_argument("--live", action="store_true",
                    help="deja en blanco las lecturas de adorno y escribe <salida>.json con su posición "
                         "(lo usa widgets/alpha_desktop.py para pintar datos reales)")
    args = ap.parse_args()
    w, h = (int(v) for v in args.size.lower().split("x"))
    out = Path(os.path.expanduser(args.out)) if args.out else here / f"alpha1-hud-{w}x{h}.png"
    cv = Canvas(w, h, ss=2, live=args.live)
    img = cv.compose()
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    if args.live:
        import json
        layout = {"size": [w, h], "font": Path(cv.font_path).name, "items": cv.live_items}
        out.with_suffix(".json").write_text(json.dumps(layout, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Fondo generado: {out} ({w}x{h})")


if __name__ == "__main__":
    main()
