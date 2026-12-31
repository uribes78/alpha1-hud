#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · lock.sh
#  Bloquea la pantalla con el aspecto del HUD.
#
#  · Con xsecurelock instalado: pantalla viva con reloj, fecha y batería
#    (la dibuja widgets/saver_alpha.py; la contraseña la comprueba xsecurelock).
#  · Sin él: i3lock con una imagen fija. i3lock no escala imágenes, así que
#    se genera una a la resolución exacta de la pantalla.
#  Las imágenes se guardan en ~/.cache/alpha-hud/. Para forzar i3lock aunque
#  esté xsecurelock:  ALPHA_LOCKER=i3lock
#
#  Uso: lock.sh            bloquea (no vuelve hasta desbloquear)
#       lock.sh --prepare  solo genera la imagen (lo hace autostart.sh)
# ═══════════════════════════════════════════════════════════════════════════
set -u

HUD="${XDG_CONFIG_HOME:-$HOME/.config}/alpha-hud"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/alpha-hud"
GEN="$HUD/wallpaper/generate_wallpaper.py"
BG_COLOR="070d12"

size="$(xdpyinfo 2>/dev/null | awk '/dimensions:/ {print $2; exit}')"
case "$size" in
    [0-9]*x[0-9]*) ;;
    *) size="" ;;
esac
img="$CACHE/lock-${size}.png"       # i3lock: fondo oscurecido + rótulos
bgimg="$CACHE/lockbg-${size}.png"   # xsecurelock: solo el fondo oscurecido

prepare() {
    [ -n "$size" ] || return 1
    # Se regenera si no existe o si el generador o este script son más recientes
    if [ -f "$img" ] && [ -f "$bgimg" ] && [ ! "$GEN" -nt "$img" ] && [ ! "$0" -nt "$img" ]; then
        return 0
    fi
    command -v python3 >/dev/null 2>&1 || return 1
    mkdir -p "$CACHE"
    local tmp="$CACHE/.lock-$$.png"
    python3 "$GEN" --size "$size" --out "$tmp" >/dev/null 2>&1 || { rm -f "$tmp"; return 1; }
    # Pantalla de bloqueo inconfundible: el fondo oscurecido, un candado y un
    # rótulo grande. (Con el fondo tal cual parecía el escritorio «congelado».)
    # El centro queda libre: ahí dibuja i3lock su anillo al teclear.
    python3 - "$tmp" "$bgimg" <<'PY' >/dev/null 2>&1 || true
import subprocess, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

path = sys.argv[1]
img = ImageEnhance.Brightness(Image.open(path).convert("RGB")).enhance(0.38)
img.save(sys.argv[2])        # fondo sin rótulos para la pantalla viva
w, h = img.size
font_file = subprocess.run(
    ["fc-match", "-f", "%{file}", "JetBrainsMono Nerd Font:bold"], capture_output=True, text=True
).stdout.strip()
accent, ice, steel = (82, 227, 255), (232, 247, 255), (143, 179, 196)
draw = ImageDraw.Draw(img, "RGBA")


def centered(text, y, size, fill):
    font = ImageFont.truetype(font_file, size)
    draw.text(((w - draw.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)
    return y + size


# Franja superior con el rótulo
band_top, band_h = int(h * 0.14), int(h * 0.20)
draw.rectangle((0, band_top, w, band_top + band_h), fill=(7, 13, 18, 215))
draw.line((0, band_top, w, band_top), fill=accent + (255,), width=2)
draw.line((0, band_top + band_h, w, band_top + band_h), fill=accent + (120,), width=1)
y = centered("\uf023", band_top + int(band_h * 0.12), max(22, h // 20), accent)
y = centered("S E S I Ó N   B L O Q U E A D A", y + int(band_h * 0.10), max(20, h // 24), ice)
centered("ALPHA-1 // GRID OS", y + int(band_h * 0.08), max(9, h // 70), steel)

# Franja inferior con la instrucción
hint_top, hint_h = int(h * 0.74), int(h * 0.09)
draw.rectangle((0, hint_top, w, hint_top + hint_h), fill=(7, 13, 18, 215))
draw.line((0, hint_top, w, hint_top), fill=accent + (120,), width=1)
size = max(12, h // 46)
centered("ESCRIBE TU CONTRASEÑA Y PULSA INTRO PARA DESBLOQUEAR", hint_top + (hint_h - size) // 2 - 2, size, accent)
img.save(path)
PY
    mv -f "$tmp" "$img"
}

if [ "${1:-}" = "--prepare" ]; then
    prepare
    exit $?
fi

locker="i3lock"
if [ "${ALPHA_LOCKER:-}" != "i3lock" ] && command -v xsecurelock >/dev/null 2>&1 \
        && [ -x "$HUD/widgets/saver_alpha.py" ]; then
    locker="xsecurelock"
fi
command -v "$locker" >/dev/null 2>&1 || exit 1
if pgrep -x i3lock >/dev/null 2>&1 || pgrep -x xsecurelock >/dev/null 2>&1; then
    exit 0   # ya está bloqueado
fi

prepare || true

run_locker() {
    if [ "$locker" = "xsecurelock" ]; then
        # El cuadro de contraseña es de xsecurelock: aquí solo se le da la
        # letra y los colores del tema. El resto lo pinta saver_alpha.py.
        XSECURELOCK_SAVER="$HUD/widgets/saver_alpha.py" \
        XSECURELOCK_FONT="JetBrainsMono Nerd Font:size=12" \
        XSECURELOCK_AUTH_BACKGROUND_COLOR="#070d12" \
        XSECURELOCK_AUTH_FOREGROUND_COLOR="#52e3ff" \
        XSECURELOCK_AUTH_WARNING_COLOR="#ff4d5e" \
        XSECURELOCK_BACKGROUND_COLOR="#070d12" \
        XSECURELOCK_PASSWORD_PROMPT="${XSECURELOCK_PASSWORD_PROMPT:-cursor}" \
        XSECURELOCK_SHOW_DATETIME=0 \
        XSECURELOCK_SHOW_HOSTNAME=0 \
        XSECURELOCK_SHOW_USERNAME=1 \
        XSECURELOCK_SHOW_KEYBOARD_LAYOUT=0 \
        XSECURELOCK_SAVER_RESET_ON_AUTH_CLOSE=0 \
        XSECURELOCK_COMPOSITE_OBSCURER=0 \
        XSECURELOCK_BLANK_TIMEOUT="${XSECURELOCK_BLANK_TIMEOUT:-300}" \
            xsecurelock
        return $?
    fi
    local args=(--nofork --ignore-empty-password --show-failed-attempts -c "$BG_COLOR")
    if [ -n "$size" ] && [ -f "$img" ]; then
        args+=(-i "$img")
    fi
    i3lock "${args[@]}"
}

# Mientras está bloqueado no se enseñan notificaciones (saldrían por encima
# de la pantalla de bloqueo, a la vista de cualquiera); se guardan y aparecen
# al desbloquear. Si «no molestar» ya estaba activo, se deja como estaba.
was_paused="true"
if command -v dunstctl >/dev/null 2>&1; then
    was_paused="$(dunstctl is-paused 2>/dev/null || echo true)"
    [ "$was_paused" = "false" ] && dunstctl set-paused true >/dev/null 2>&1
fi
# Cierra lo que quedaría flotando encima: abanico y paneles
"$HOME/.local/bin/alpha-launcher" close >/dev/null 2>&1 &
"$HOME/.local/bin/alpha-panel" close >/dev/null 2>&1 &

run_locker
status=$?
[ "$was_paused" = "false" ] && dunstctl set-paused false >/dev/null 2>&1
exit $status
