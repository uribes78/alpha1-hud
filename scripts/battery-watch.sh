#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · battery-watch.sh
#  Avisa cuando la batería está baja (una vez por umbral, no cada minuto):
#     ≤ 15 %  aviso normal        ≤ 7 %  aviso crítico (no se cierra solo)
#  Los avisos se rearman al enchufar el cargador. Lo arranca autostart.sh y
#  termina solo si el equipo no tiene batería.
# ═══════════════════════════════════════════════════════════════════════════
set -u
LOW="${ALPHA_BATTERY_LOW:-15}"
CRITICAL="${ALPHA_BATTERY_CRITICAL:-7}"
INTERVAL=60

bat=""
for d in /sys/class/power_supply/BAT* /sys/class/power_supply/battery; do
    if [ -r "$d/capacity" ]; then bat="$d"; break; fi
done
[ -n "$bat" ] || exit 0

level="ok"   # ok -> low -> critical
while :; do
    cap="$(cat "$bat/capacity" 2>/dev/null || echo 100)"
    status="$(cat "$bat/status" 2>/dev/null || echo Unknown)"
    case "$cap" in ''|*[!0-9]*) cap=100 ;; esac

    if [ "$status" != "Discharging" ]; then
        if [ "$level" != "ok" ]; then
            # Cierra el aviso crítico que seguía en pantalla
            notify-send -a "ALPHA-1" -i battery-good-charging -t 4000 \
                -h string:x-canonical-private-synchronous:alpha-battery \
                "BATERÍA" "Cargando · ${cap}%"
        fi
        level="ok"
    elif [ "$cap" -le "$CRITICAL" ] && [ "$level" != "critical" ]; then
        level="critical"
        notify-send -a "ALPHA-1" -u critical -i battery-empty \
            -h string:x-canonical-private-synchronous:alpha-battery \
            -h "int:value:${cap}" \
            "BATERÍA CRÍTICA" "${cap}% · conecta el cargador ya"
    elif [ "$cap" -le "$LOW" ] && [ "$level" = "ok" ]; then
        level="low"
        notify-send -a "ALPHA-1" -u normal -i battery-low -t 15000 \
            -h string:x-canonical-private-synchronous:alpha-battery \
            -h "int:value:${cap}" \
            "BATERÍA BAJA" "${cap}% · conecta el cargador"
    fi
    sleep "$INTERVAL"
done
