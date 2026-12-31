#!/usr/bin/env bash
# ALPHA-1 HUD · brillo de pantalla con OSD (brightnessctl o logind + dunst)
# Uso: brightness.sh up|down [paso]
set -u
cmd="${1:-}"
step="${2:-5}"

# Dos vías, por orden:
#   1) brightnessctl (necesita permiso de escritura: grupo «video»)
#   2) systemd-logind por D-Bus: funciona para la sesión activa sin permisos
#      extra, que es lo normal en Mint/Ubuntu si no estás en el grupo «video».
bl=""
for d in /sys/class/backlight/*; do
    if [ -r "$d/brightness" ] && [ -r "$d/max_brightness" ]; then bl="$d"; break; fi
done

set_logind() {
    # $1 = up|down. Cambia el brillo en pasos de $step % del máximo.
    [ -n "$bl" ] && command -v busctl >/dev/null 2>&1 || return 1
    local cur max delta new min
    cur=$(cat "$bl/brightness") || return 1
    max=$(cat "$bl/max_brightness") || return 1
    delta=$(( max * step / 100 )); [ "$delta" -ge 1 ] || delta=1
    min=$(( max / 100 )); [ "$min" -ge 1 ] || min=1   # nunca apaga del todo la pantalla
    if [ "$1" = "up" ]; then new=$(( cur + delta )); else new=$(( cur - delta )); fi
    [ "$new" -gt "$max" ] && new=$max
    [ "$new" -lt "$min" ] && new=$min
    busctl call org.freedesktop.login1 /org/freedesktop/login1/session/auto \
        org.freedesktop.login1.Session SetBrightness ssu backlight "$(basename "$bl")" "$new" >/dev/null 2>&1
}

set_brightnessctl() {
    command -v brightnessctl >/dev/null 2>&1 || return 1
    if [ "$1" = "up" ]; then
        brightnessctl set "${step}%+" >/dev/null 2>&1
    else
        brightnessctl set "${step}%-" >/dev/null 2>&1
    fi
}

case "$cmd" in
    up|down) ;;
    *) exit 0 ;;
esac
case "$step" in ''|*[!0-9]*) step=5 ;; esac

if ! set_brightnessctl "$cmd" && ! set_logind "$cmd"; then
    notify-send -a "ALPHA-1" "BRILLO" "No se pudo cambiar el brillo (sin retroiluminación o sin permisos)"
    exit 1
fi

pct=0
if [ -n "$bl" ]; then
    cur=$(cat "$bl/brightness" 2>/dev/null || echo 0)
    max=$(cat "$bl/max_brightness" 2>/dev/null || echo 1)
    [ "$max" -gt 0 ] 2>/dev/null || max=1
    pct=$(( (cur * 100 + max / 2) / max ))
fi

bars=$(( pct / 10 )); [ "$bars" -gt 10 ] && bars=10
fill=""
for ((i = 0; i < 10; i++)); do
    if [ "$i" -lt "$bars" ]; then fill+="█"; else fill+="░"; fi
done

notify-send -a "ALPHA-1" -i "display-brightness" \
    -h string:x-canonical-private-synchronous:alpha-brightness \
    -h "int:value:${pct}" \
    "BRILLO" "${pct}%  ${fill}"
