#!/usr/bin/env bash
# ALPHA-1 HUD · menú de energía (rofi dmenu horizontal, 5 botones)
# Reiniciar, apagar y salir piden confirmación; «CANCELAR» es la opción
# seleccionada por defecto, así un Enter de más no apaga el equipo.
set -u
HUD="${XDG_CONFIG_HOME:-$HOME/.config}/alpha-hud"
THEME="${XDG_CONFIG_HOME:-$HOME/.config}/rofi/themes/power.rasi"

opts=(
    "  BLOQUEAR"
    "  SUSPENDER"
    "  REINICIAR"
    "  APAGAR"
    "  SALIR"
)

choice=$(printf '%s\n' "${opts[@]}" | rofi -dmenu -no-custom -i -theme "$THEME" -p "ALPHA-1 // SISTEMA" -selected-row 0)
[ -z "${choice:-}" ] && exit 0

confirm() {
    # $1 = pregunta. Devuelve 0 solo si se elige «SÍ».
    local answer
    answer=$(printf '%s\n' "  CANCELAR" "  SÍ" \
        | rofi -dmenu -no-custom -i -theme "$THEME" -p "$1" -selected-row 0 \
               -theme-str 'window { width: 420px; } listview { columns: 2; }')
    case "${answer:-}" in
        *SÍ*) return 0 ;;
        *)    return 1 ;;
    esac
}

case "$choice" in
    *BLOQUEAR*)  "$HUD/scripts/lock.sh" ;;
    *SUSPENDER*) systemctl suspend ;;
    *REINICIAR*) confirm "¿REINICIAR EL EQUIPO?" && systemctl reboot ;;
    *APAGAR*)    confirm "¿APAGAR EL EQUIPO?" && systemctl poweroff ;;
    *SALIR*)     confirm "¿CERRAR LA SESIÓN?" && i3-msg exit ;;
esac
exit 0
