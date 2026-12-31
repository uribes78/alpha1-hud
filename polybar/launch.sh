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

if [ "${1:-restart}" = "stop" ]; then
    pkill -x polybar 2>/dev/null || true
    exit 0
fi

if ! command -v polybar >/dev/null 2>&1; then
    echo "polybar no está instalado" >&2
    exit 1
fi

# Reinicio limpio
pkill -x polybar 2>/dev/null || true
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
