#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · Polybar launcher
#  Uso: launch.sh [restart|stop]
#  Lanza una barra por cada monitor conectado (detectado con xrandr).
# ═══════════════════════════════════════════════════════════════════════════
set -u

# BAR_CONFIG=config.classic.ini usa la barra clásica de ancho completo.
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/polybar/${BAR_CONFIG:-config.ini}"
BAR="alpha"

# Cierra solo las barras de ESTA pantalla X (no las de otra sesión, p. ej.
# una anidada de pruebas o la de otro usuario).
stop_bars() {
    local pid
    for pid in $(pgrep -x -u "$(id -u)" polybar 2>/dev/null); do
        if tr '\0' '\n' <"/proc/$pid/environ" 2>/dev/null | grep -qx "DISPLAY=${DISPLAY:-}"; then
            kill "$pid" 2>/dev/null || true
        fi
    done
}

if [ "${1:-restart}" = "stop" ]; then
    stop_bars
    exit 0
fi

if ! command -v polybar >/dev/null 2>&1; then
    echo "polybar no está instalado" >&2
    exit 1
fi

# Reinicio limpio
stop_bars
sleep 0.3

mapfile -t monitors < <(xrandr --query 2>/dev/null | awk '/ connected/{print $1}')
if [ "${#monitors[@]}" -eq 0 ]; then
    monitors=("")
fi

for mon in "${monitors[@]}"; do
    if [ -n "$mon" ]; then
        MONITOR="$mon" polybar "$BAR" -c "$CONFIG" &
    else
        polybar "$BAR" -c "$CONFIG" &
    fi
done
