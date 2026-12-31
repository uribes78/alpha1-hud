#!/bin/sh
# ALPHA-1 HUD · módulo de batería para Polybar
# Si no hay batería imprime una línea vacía y Polybar oculta el módulo.
bat=""
for d in /sys/class/power_supply/BAT* /sys/class/power_supply/battery; do
    if [ -d "$d" ]; then bat="$d"; break; fi
done
if [ -z "$bat" ]; then
    printf '\n'
    exit 0
fi
cap=$(cat "$bat/capacity" 2>/dev/null || echo 0)
status=$(cat "$bat/status" 2>/dev/null || echo Unknown)
icon=''
color="#ff4d5e"
case "$cap" in ''|*[!0-9]*) cap=0 ;; esac
if [ "$status" = "Charging" ] || [ "$status" = "Full" ]; then
    icon=''; color="#58f5b0"
elif [ "$cap" -ge 85 ]; then
    icon=''; color="#52e3ff"
elif [ "$cap" -ge 60 ]; then
    icon=''; color="#52e3ff"
elif [ "$cap" -ge 35 ]; then
    icon=''; color="#8fb3c4"
elif [ "$cap" -ge 15 ]; then
    icon=''; color="#ffb454"
fi
printf '%%{F%s}%s%%{F-} %%{F#e8f7ff}%s%%%%{F-}\n' "$color" "$icon" "$cap"
