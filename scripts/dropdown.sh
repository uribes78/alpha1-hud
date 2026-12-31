#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · terminal desplegable (Super+F12)
#  Una terminal que baja desde la barra y se esconde con la misma tecla, sin
#  cambiar de escritorio. Vive en el scratchpad de i3: lo que tengas abierto
#  dentro sigue ahí la próxima vez.
#  Tamaño: ALPHA_DROPDOWN_WIDTH / ALPHA_DROPDOWN_HEIGHT (en % de la pantalla).
# ═══════════════════════════════════════════════════════════════════════════
set -u

NAME="alpha-dropdown"
W="${ALPHA_DROPDOWN_WIDTH:-86}"
H="${ALPHA_DROPDOWN_HEIGHT:-55}"
X=$(( (100 - W) / 2 ))
# kitty/alacritty marcan la ventana con la instancia; gnome-terminal con el rol
PLACE="resize set $W ppt $H ppt, move position $X ppt 0 ppt, move down 50 px"

exists() {
    i3-msg -t get_tree | grep -Eq "\"(instance|window_role)\":\"$NAME\""
}

show() {
    i3-msg -q "[instance=\"^$NAME\$\"] scratchpad show, $PLACE" 2>/dev/null
    i3-msg -q "[window_role=\"^$NAME\$\"] scratchpad show, $PLACE" 2>/dev/null
}

if exists; then
    show
    exit 0
fi

launch() {
    for t in "${TERMINAL:-}" kitty alacritty wezterm gnome-terminal xterm; do
        [ -n "$t" ] && command -v "$t" >/dev/null 2>&1 || continue
        case "$(basename "$t")" in
            kitty)          "$t" --class "$NAME" --name "$NAME" & ;;
            alacritty)      "$t" --class "$NAME,$NAME" & ;;
            wezterm)        "$t" start --class "$NAME" & ;;
            gnome-terminal) "$t" --role "$NAME" & ;;
            xterm)          "$t" -name "$NAME" & ;;
            *)              continue ;;
        esac
        return 0
    done
    return 1
}

if ! launch; then
    notify-send -a "ALPHA-1" "TERMINAL DESPLEGABLE" "No hay una terminal compatible (kitty, alacritty, gnome-terminal, xterm)"
    exit 1
fi

# La regla de i3 la manda al scratchpad al aparecer; aquí se espera y se enseña
for _ in $(seq 1 40); do
    sleep 0.1
    if exists; then
        sleep 0.15
        show
        exit 0
    fi
done
exit 1
