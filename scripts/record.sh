#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · record.sh — grabar la pantalla en vídeo
#
#     record.sh full      toda la pantalla          (Ctrl+Impr)
#     record.sh area      una zona que eliges        (Ctrl+Shift+Impr)
#     record.sh window    la ventana activa          (Super+Ctrl+Impr)
#     record.sh stop      detiene la grabación
#     record.sh status    «mm:ss» si se está grabando (lo usa la barra)
#
#  La misma tecla que empieza una grabación la detiene. Mientras se graba, la
#  barra muestra «● REC mm:ss» en rojo (clic: detener). El vídeo (MP4, H.264)
#  queda en Vídeos/Grabaciones y su ruta se copia al portapapeles.
#
#  Opciones por variables de entorno:
#     ALPHA_RECORD_AUDIO=1     graba también el sonido del sistema
#     ALPHA_RECORD_FPS=30      fotogramas por segundo
#  Necesita ffmpeg (y slop para «area», xdotool para «window»).
# ═══════════════════════════════════════════════════════════════════════════
set -u

RUNTIME="${XDG_RUNTIME_DIR:-/tmp/alpha-hud-$(id -u)}/alpha-hud"
PIDFILE="$RUNTIME/record.pid"
INFO="$RUNTIME/record.info"       # línea 1: inicio (epoch) · línea 2: archivo
FPS="${ALPHA_RECORD_FPS:-30}"
mode="${1:-full}"

say() { notify-send -a "ALPHA-1" -h string:x-dunst-stack-tag:alpha-record "$@" 2>/dev/null || true; }

running_pid() {
    local pid
    pid="$(cat "$PIDFILE" 2>/dev/null)" || return 1
    [ -n "$pid" ] && [ -d "/proc/$pid" ] && grep -qa ffmpeg "/proc/$pid/cmdline" 2>/dev/null || return 1
    printf '%s' "$pid"
}

stop_recording() {
    local pid file
    pid="$(running_pid)" || return 1
    file="$(sed -n 2p "$INFO" 2>/dev/null)"
    kill -INT "$pid" 2>/dev/null          # ffmpeg cierra bien el archivo con SIGINT
    for _ in $(seq 1 50); do
        [ -d "/proc/$pid" ] || break
        sleep 0.1
    done
    [ -d "/proc/$pid" ] && kill -TERM "$pid" 2>/dev/null
    rm -f "$PIDFILE" "$INFO"
    if [ -s "$file" ]; then
        command -v xclip >/dev/null 2>&1 && printf '%s' "$file" | xclip -selection clipboard 2>/dev/null
        say -i video-x-generic "GRABACIÓN GUARDADA" "$file"
    else
        say -u critical "GRABACIÓN" "No se pudo guardar el vídeo"
    fi
    return 0
}

case "$mode" in
    status)
        if running_pid >/dev/null; then
            start="$(sed -n 1p "$INFO" 2>/dev/null)"
            secs=$(( $(date +%s) - ${start:-$(date +%s)} ))
            printf '%02d:%02d\n' $((secs / 60)) $((secs % 60))
        fi
        exit 0 ;;
    stop)
        stop_recording || true
        exit 0 ;;
esac

# Si ya se está grabando, cualquier tecla de grabación la detiene
if running_pid >/dev/null; then
    stop_recording
    exit 0
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
    say -u critical "GRABACIÓN" "Instala ffmpeg para grabar la pantalla"
    exit 1
fi

# ── Zona a grabar: X Y ANCHO ALTO ──────────────────────────────────────────
case "$mode" in
    area)
        command -v slop >/dev/null 2>&1 || { say -u critical "GRABACIÓN" "Instala slop para elegir una zona"; exit 1; }
        geo="$(slop -f '%x %y %w %h' 2>/dev/null)" || exit 0      # Esc: cancelar
        ;;
    window)
        command -v xdotool >/dev/null 2>&1 || { say -u critical "GRABACIÓN" "Instala xdotool para grabar la ventana activa"; exit 1; }
        wid="$(xdotool getactivewindow 2>/dev/null)" || { say "GRABACIÓN" "No hay ninguna ventana activa"; exit 1; }
        # El botón del abanico o un panel del HUD no cuentan como «ventana activa»
        case "$(xdotool getwindowclassname "$wid" 2>/dev/null)" in
            alpha-launcher|alpha-panel|alpha-desktop|Polybar)
                say "GRABACIÓN" "No hay ninguna ventana de aplicación activa"; exit 1 ;;
        esac
        eval "$(xdotool getwindowgeometry --shell "$wid" 2>/dev/null)"
        geo="${X:-0} ${Y:-0} ${WIDTH:-0} ${HEIGHT:-0}"
        ;;
    full)
        # Monitor principal (o el primero); sin xrandr, toda la pantalla X
        geo="$(xrandr --query 2>/dev/null | awk '
            / connected/ { for (i = 1; i <= NF; i++) if ($i ~ /^[0-9]+x[0-9]+\+[0-9]+\+[0-9]+$/) {
                               split($i, a, /[x+]/); line = a[3] " " a[4] " " a[1] " " a[2]
                               if ($0 ~ / primary /) { print line; found = 1; exit }
                               if (first == "") first = line } }
            END { if (!found && first != "") print first }')"
        [ -n "$geo" ] || geo="0 0 $(xdpyinfo | awk '/dimensions:/ {split($2, d, "x"); print d[1], d[2]; exit}')"
        ;;
    *)
        echo "uso: record.sh full | area | window | stop | status" >&2
        exit 2 ;;
esac

read -r x y w h <<<"$geo"
# Dentro de la pantalla y con medidas pares (lo exige el formato del vídeo)
read -r sw sh <<<"$(xdpyinfo 2>/dev/null | awk '/dimensions:/ {split($2, d, "x"); print d[1], d[2]; exit}')"
[ "$x" -lt 0 ] && { w=$((w + x)); x=0; }
[ "$y" -lt 0 ] && { h=$((h + y)); y=0; }
[ -n "${sw:-}" ] && [ $((x + w)) -gt "$sw" ] && w=$((sw - x))
[ -n "${sh:-}" ] && [ $((y + h)) -gt "$sh" ] && h=$((sh - y))
w=$((w / 2 * 2)); h=$((h / 2 * 2))
if [ "$w" -lt 16 ] || [ "$h" -lt 16 ]; then
    say "GRABACIÓN" "La zona elegida es demasiado pequeña"
    exit 1
fi

videos="${XDG_VIDEOS_DIR:-}"
if [ -z "$videos" ] && command -v xdg-user-dir >/dev/null 2>&1; then
    videos="$(xdg-user-dir VIDEOS 2>/dev/null || true)"
fi
if [ -z "$videos" ] || [ "$videos" = "$HOME" ]; then videos="$HOME/Videos"; fi
dir="$videos/Grabaciones"
mkdir -p "$dir" "$RUNTIME"
file="$dir/alpha1-$(date +%Y%m%d-%H%M%S).mp4"

audio=()
if [ "${ALPHA_RECORD_AUDIO:-0}" = "1" ] && command -v pactl >/dev/null 2>&1; then
    sink="$(pactl get-default-sink 2>/dev/null)"
    [ -n "$sink" ] && audio=(-f pulse -i "$sink.monitor" -c:a aac -b:a 160k)
fi

say -t 1500 "GRABANDO" "Pulsa la misma tecla para parar"
sleep 0.4          # que el aviso de zona/tecla no salga en el primer fotograma
setsid ffmpeg -loglevel error -y \
    -f x11grab -draw_mouse 1 -framerate "$FPS" -video_size "${w}x${h}" -i "${DISPLAY:-:0}+${x},${y}" \
    "${audio[@]}" \
    -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p -movflags +faststart \
    "$file" </dev/null >"$RUNTIME/record.log" 2>&1 &
pid=$!
printf '%s\n' "$pid" >"$PIDFILE"
printf '%s\n%s\n' "$(date +%s)" "$file" >"$INFO"
sleep 0.8
if ! running_pid >/dev/null; then
    rm -f "$PIDFILE" "$INFO"
    say -u critical "GRABACIÓN" "ffmpeg no pudo empezar: $(tail -n 1 "$RUNTIME/record.log" 2>/dev/null)"
    exit 1
fi
