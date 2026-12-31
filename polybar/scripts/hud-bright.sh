#!/bin/sh
# ALPHA-1 HUD · módulo de brillo para Polybar
# Si no hay retroiluminación (equipo de sobremesa) imprime una línea vacía y
# Polybar oculta el módulo.
bl=""
for d in /sys/class/backlight/*; do
    if [ -r "$d/brightness" ] && [ -r "$d/max_brightness" ]; then bl="$d"; break; fi
done
if [ -z "$bl" ]; then
    printf '\n'
    exit 0
fi
cur=$(cat "$bl/brightness" 2>/dev/null || echo 0)
max=$(cat "$bl/max_brightness" 2>/dev/null || echo 1)
case "$cur" in ''|*[!0-9]*) cur=0 ;; esac
case "$max" in ''|*[!0-9]*|0) max=1 ;; esac
pct=$(( (cur * 100 + max / 2) / max ))
printf '%%{F#2b93ad}%%{F-} %%{F#e8f7ff}%s%%%%{F-}\n' "$pct"
