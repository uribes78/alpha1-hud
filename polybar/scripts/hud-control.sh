#!/bin/sh
# ALPHA-1 HUD · botón del centro de control para Polybar
# Campana con el número de notificaciones guardadas (ámbar y tachada si
# «no molestar» está activo) + icono de controles.
count=0
paused=false
if command -v dunstctl >/dev/null 2>&1; then
    count=$(dunstctl count history 2>/dev/null || echo 0)
    paused=$(dunstctl is-paused 2>/dev/null || echo false)
fi
case "$count" in ''|*[!0-9]*) count=0 ;; esac
if [ "$paused" = "true" ]; then
    printf '%%{F#ffb454}%%{F-}'
elif [ "$count" -gt 0 ]; then
    printf '%%{F#52e3ff}%%{F-} %%{F#e8f7ff}%s%%{F-}' "$count"
else
    printf '%%{F#567383}%%{F-}'
fi
printf '  %%{F#52e3ff}%%{F-}\n'
