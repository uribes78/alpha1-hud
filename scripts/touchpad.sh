#!/usr/bin/env bash
# ALPHA-1 HUD · touchpad: activa «tocar para hacer clic» y «desactivar al
# escribir» en todos los touchpads (libinput). Lo ejecuta autostart.sh.
# No toca el sentido del desplazamiento. No hace nada si no hay touchpad.
set -u
command -v xinput >/dev/null 2>&1 || exit 0

for id in $(xinput list --id-only 2>/dev/null); do
    props="$(xinput list-props "$id" 2>/dev/null)" || continue
    case "$props" in
        *"libinput Tapping Enabled ("*)
            xinput set-prop "$id" "libinput Tapping Enabled" 1 2>/dev/null || true
            case "$props" in
                *"libinput Disable While Typing Enabled ("*)
                    xinput set-prop "$id" "libinput Disable While Typing Enabled" 1 2>/dev/null || true ;;
            esac
            ;;
    esac
done
exit 0
