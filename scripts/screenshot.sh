#!/usr/bin/env bash
# ALPHA-1 HUD · capturas de pantalla (maim + slop + xclip)
# Uso: screenshot.sh [full|area|window]
set -u
mode="${1:-full}"
pics="${XDG_PICTURES_DIR:-}"
if [ -z "$pics" ] && command -v xdg-user-dir >/dev/null 2>&1; then
    pics="$(xdg-user-dir PICTURES 2>/dev/null || true)"
fi
# xdg-user-dir devuelve $HOME si la carpeta no está definida
if [ -z "$pics" ] || [ "$pics" = "$HOME" ]; then pics="$HOME/Pictures"; fi
dir="$pics/Screenshots"
mkdir -p "$dir"
file="$dir/alpha1-$(date +%Y%m%d-%H%M%S).png"

if ! command -v maim >/dev/null 2>&1; then
    notify-send -a "ALPHA-1" -u critical "CAPTURA" "Instala maim (y slop para selección) para capturar pantalla"
    exit 1
fi

case "$mode" in
    area)
        maim -s "$file" || exit 1
        ;;
    window)
        if ! command -v xdotool >/dev/null 2>&1; then
            notify-send -a "ALPHA-1" -u critical "CAPTURA" "Instala xdotool para capturar la ventana activa"
            exit 1
        fi
        wid=$(xdotool getactivewindow 2>/dev/null) || exit 1
        maim -i "$wid" "$file" || exit 1
        ;;
    *)
        maim "$file" || exit 1
        ;;
esac

# Copia también al portapapeles
if command -v xclip >/dev/null 2>&1; then
    xclip -selection clipboard -t image/png -i "$file" 2>/dev/null || true
fi
notify-send -a "ALPHA-1" -i camera-photo "CAPTURA GUARDADA" "$file"
