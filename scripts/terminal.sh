#!/usr/bin/env bash
# ALPHA-1 HUD · abre la terminal del tema.
# Prefiere kitty (la que usa el tema); si no está, cae a la primera disponible
# para que Super+Enter nunca se quede sin terminal.
# Se puede forzar otra con la variable de entorno TERMINAL.
set -u

for t in "${TERMINAL:-}" kitty alacritty wezterm gnome-terminal x-terminal-emulator; do
    if [ -n "$t" ] && command -v "$t" >/dev/null 2>&1; then
        exec "$t" "$@"
    fi
done
exec i3-sensible-terminal "$@"
