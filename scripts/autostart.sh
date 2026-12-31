#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · autostart.sh
#  Lo invoca i3 al iniciar (i3/conf.d/30-autostart.conf). Es idempotente:
#  se puede ejecutar varias veces sin duplicar procesos.
#  Logs: ~/.cache/alpha-hud/*.log
# ═══════════════════════════════════════════════════════════════════════════
set -u

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
HUD="$CONFIG_DIR/alpha-hud"
LOG_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/alpha-hud"
mkdir -p "$LOG_DIR"

# 1) Fondo de pantalla HUD
"$HUD/scripts/wallpaper.sh" >/dev/null 2>&1 &
# Lecturas reales en el escritorio (hora, CPU, memoria, batería, red) en lugar
# de las de adorno del fondo. Comenta la línea para dejar el fondo fijo.
"$HUD/widgets/alpha_desktop.py" >"$LOG_DIR/desktop.log" 2>&1 &

# 2) Compositor: esquinas redondeadas, blur, sombras y fading
if command -v picom >/dev/null 2>&1 && ! pgrep -x picom >/dev/null 2>&1; then
    picom --config "$CONFIG_DIR/picom/picom.conf" --daemon >"$LOG_DIR/picom.log" 2>&1
fi

# 3) Barra de estado Polybar
if command -v polybar >/dev/null 2>&1; then
    "$CONFIG_DIR/polybar/launch.sh" >"$LOG_DIR/polybar.log" 2>&1 &
fi

# 3b) Iconos de la bandeja (necesitan la barra ya en marcha)
(
    sleep 2
    if command -v nm-applet >/dev/null 2>&1 && ! pgrep -x nm-applet >/dev/null 2>&1; then
        nm-applet >/dev/null 2>&1 &
    fi
    if command -v blueman-applet >/dev/null 2>&1 && ! pgrep -x blueman-applet >/dev/null 2>&1; then
        blueman-applet >/dev/null 2>&1 &
    fi
) &

# 4) Notificaciones Dunst
if command -v dunst >/dev/null 2>&1 && ! pgrep -x dunst >/dev/null 2>&1; then
    dunst -config "$CONFIG_DIR/dunst/dunstrc" >"$LOG_DIR/dunst.log" 2>&1 &
fi

# 5) Lanzador HUD en abanico (proceso persistente; se muestra con Super+Espacio)
# «daemon» se desacopla solo y escribe su log en ~/.cache/alpha-hud/launcher.log
# (no bloquea el autostart).
if [ -x "$HOME/.local/bin/alpha-launcher" ]; then
    "$HOME/.local/bin/alpha-launcher" daemon >/dev/null 2>&1 || true
fi

# 6) Agente de autenticación polkit (diálogos de contraseña de las apps)
if ! pgrep -f 'polkit-.*-agent' >/dev/null 2>&1; then
    for agent in \
        /usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1 \
        /usr/libexec/polkit-gnome-authentication-agent-1 \
        /usr/libexec/polkit-mate-authentication-agent-1 \
        /usr/lib/x86_64-linux-gnu/polkit-mate/polkit-mate-authentication-agent-1 \
        /usr/bin/lxpolkit; do
        if [ -x "$agent" ]; then
            "$agent" >/dev/null 2>&1 &
            break
        fi
    done
fi

# 7) Bloqueo de pantalla: al suspender, al cerrar la tapa y tras 10 minutos
#    de inactividad (la pantalla se apaga 5 minutos después).
#    Cambia los tiempos aquí; `xset s off -dpms` lo desactiva.
"$HUD/scripts/lock.sh" --prepare >/dev/null 2>&1 &
if command -v xss-lock >/dev/null 2>&1 && command -v i3lock >/dev/null 2>&1; then
    # 570 s sin actividad -> aviso; 30 s después -> bloqueo
    xset s 570 30 2>/dev/null || true
    xset dpms 0 0 900 2>/dev/null || true
    if ! pgrep -x xss-lock >/dev/null 2>&1; then
        xss-lock -n "$HUD/scripts/lock-warn.sh" --transfer-sleep-lock -- "$HUD/scripts/lock.sh" >/dev/null 2>&1 &
    fi
fi

# 7b) Portátil: touchpad (tocar para hacer clic) y aviso de batería baja
"$HUD/scripts/touchpad.sh" >/dev/null 2>&1 &
if ! pgrep -f 'scripts/battery-watch\.sh' >/dev/null 2>&1; then
    "$HUD/scripts/battery-watch.sh" >/dev/null 2>&1 &
fi

# 7c) Mosaico automático (Super+T lo activa o desactiva) e historial del
#     portapapeles (Super+Shift+V). Comenta la línea de lo que no quieras.
"$HUD/scripts/autotile.py" >/dev/null 2>&1 &
"$HUD/scripts/hudtool.py" clip-daemon >/dev/null 2>&1 &

# 8) Ajustes X11
xset r rate 320 40 2>/dev/null || true
xsetroot -cursor_name left_ptr 2>/dev/null || true

# 9) (Opcional) aplicaciones autostart del sistema (Telegram, mintupdate…)
# if command -v dex >/dev/null 2>&1; then dex -a -e i3 >/dev/null 2>&1 || true; fi

# Luz nocturna: si se dejó encendida en el centro de control, se vuelve a
# aplicar (el servidor X arranca siempre con la gama normal).
if [ -f "${XDG_CACHE_HOME:-$HOME/.cache}/alpha-hud/nightlight" ]; then
    xrandr --query | awk '/ connected/{print $1}' | while read -r out; do
        xrandr --output "$out" --gamma 1.0:0.86:0.68
    done
fi
