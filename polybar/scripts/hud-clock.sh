#!/bin/sh
# ALPHA-1 HUD · reloj para Polybar (día/mes en mayúsculas + hora en cian)
day=$(LC_TIME=C date '+%a %d %b' | tr '[:lower:]' '[:upper:]')
time=$(date '+%H:%M')
printf '%%{F#2b93ad}%%{F-} %%{F#e8f7ff}%s%%{F-} %%{F#52e3ff}%s%%{F-}\n' "$day" "$time"
