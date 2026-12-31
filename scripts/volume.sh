#!/usr/bin/env bash
# ALPHA-1 HUD · volumen con OSD (notificación dunst con barra de progreso)
# Uso: volume.sh up|down|mute [paso]
set -u
cmd="${1:-}"
step="${2:-5}"
vol=0
muted=0

if command -v pamixer >/dev/null 2>&1; then
    case "$cmd" in
        up)   pamixer -i "$step" --allow-boost >/dev/null 2>&1 || pamixer -i "$step" >/dev/null 2>&1 ;;
        down) pamixer -d "$step" >/dev/null 2>&1 ;;
        mute) pamixer -t >/dev/null 2>&1 ;;
    esac
    vol=$(pamixer --get-volume 2>/dev/null || echo 0)
    if [ "$(pamixer --get-mute 2>/dev/null)" = "true" ]; then muted=1; fi
elif command -v pactl >/dev/null 2>&1; then
    case "$cmd" in
        up)   pactl set-sink-volume @DEFAULT_SINK@ "+${step}%" ;;
        down) pactl set-sink-volume @DEFAULT_SINK@ "-${step}%" ;;
        mute) pactl set-sink-mute @DEFAULT_SINK@ toggle ;;
    esac
    vol=$(pactl get-sink-volume @DEFAULT_SINK@ 2>/dev/null | grep -oE '[0-9]+%' | head -n1 | tr -d '%')
    vol=${vol:-0}
    if pactl get-sink-mute @DEFAULT_SINK@ 2>/dev/null | grep -q "yes"; then muted=1; fi
else
    notify-send -a "ALPHA-1" "AUDIO" "Instala pamixer (o pulsaudio-utils) para controlar el volumen"
    exit 0
fi

bars=$(( vol / 10 )); [ "$bars" -gt 10 ] && bars=10
fill=""
for ((i = 0; i < 10; i++)); do
    if [ "$i" -lt "$bars" ]; then fill+="█"; else fill+="░"; fi
done

if [ "$muted" = "1" ]; then
    msg="SILENCIO  ${fill}"
    icon="audio-volume-muted"
else
    msg="${vol}%  ${fill}"
    if [ "$bars" -le 3 ]; then icon="audio-volume-low"
    elif [ "$bars" -le 6 ]; then icon="audio-volume-medium"
    else icon="audio-volume-high"; fi
fi

notify-send -a "ALPHA-1" -i "$icon" \
    -h string:x-canonical-private-synchronous:alpha-volume \
    -h "int:value:${vol}" \
    "VOLUMEN" "$msg"
