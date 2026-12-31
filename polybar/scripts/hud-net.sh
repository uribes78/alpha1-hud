#!/bin/sh
# ALPHA-1 HUD · módulo de red para Polybar
# Salida:  WIFI 192.168.1.23 · LAN 10.0.0.5 · SIN RED
iface=$(ip -4 route show default 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i=="dev") {print $(i+1); exit}}')
if [ -z "$iface" ]; then
    printf '%%{F#ff4d5e}SIN RED%%{F-}\n'
    exit 0
fi
addr=$(ip -4 -o addr show dev "$iface" 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | head -n1)
[ -z "$addr" ] && addr="0.0.0.0"
if [ -d "/sys/class/net/$iface/wireless" ]; then
    printf '%%{F#2b93ad} WIFI%%{F-} %%{F#e8f7ff}%s%%{F-}\n' "$addr"
else
    printf '%%{F#2b93ad} LAN%%{F-} %%{F#e8f7ff}%s%%{F-}\n' "$addr"
fi
