#!/usr/bin/env bash
# ALPHA-1 HUD · aviso previo al bloqueo por inactividad.
# xss-lock lo lanza 30 s antes de bloquear y lo mata en cuanto hay actividad
# (mover el ratón o pulsar una tecla cancela el bloqueo y quita el aviso).
ID=991917
notify-send -a "ALPHA-1" -u critical -r "$ID" -t 30000 \
    "BLOQUEO EN 30 SEGUNDOS" "Mueve el ratón o pulsa una tecla para seguir" 2>/dev/null
trap 'dunstify -C "$ID" 2>/dev/null || notify-send -a "ALPHA-1" -r "$ID" -t 1 " " 2>/dev/null; exit 0' TERM INT HUP
sleep 60 &
wait $!
