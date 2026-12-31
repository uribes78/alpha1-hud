#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · gtk-theme.sh
#  Pone las aplicaciones GTK (Nemo, diálogos, ajustes…) en oscuro con acento
#  cian e iconos Papirus-Dark.
#
#  Uso: gtk-theme.sh apply     aplica (guarda antes lo que hubiera)
#       gtk-theme.sh restore   deja todo como estaba antes de «apply»
#
#  Qué toca:
#    · ~/.config/gtk-3.0/settings.ini  (lo leen las apps GTK 3 bajo i3)
#    · gsettings org.gnome.desktop.interface: gtk-theme, icon-theme,
#      color-scheme (apps GTK 4 / libadwaita)
#  Los valores anteriores se guardan en ~/.local/state/alpha-hud/.
#  No modifica los ajustes de Cinnamon.
# ═══════════════════════════════════════════════════════════════════════════
set -u

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/alpha-hud"
INI="$CONFIG_DIR/gtk-3.0/settings.ini"
SCHEMA="org.gnome.desktop.interface"
KEYS=(gtk-theme icon-theme color-scheme)

first_existing() {
    # $1 = carpeta base (themes|icons); resto = candidatos por orden de preferencia
    local kind="$1" name dir
    shift
    for name in "$@"; do
        for dir in "$HOME/.$kind" "${XDG_DATA_HOME:-$HOME/.local/share}/$kind" "/usr/share/$kind"; do
            if [ -d "$dir/$name" ]; then
                printf '%s\n' "$name"
                return 0
            fi
        done
    done
    return 1
}

have_gsettings() {
    command -v gsettings >/dev/null 2>&1 && gsettings list-keys "$SCHEMA" >/dev/null 2>&1
}

apply() {
    local theme icons cursor
    theme="$(first_existing themes Mint-Y-Dark-Aqua Mint-L-Dark-Aqua Mint-Y-Dark Adwaita-dark)" || theme="Adwaita"
    icons="$(first_existing icons Papirus-Dark Mint-Y-Aqua Mint-Y Adwaita)" || icons="Adwaita"
    cursor="$(first_existing icons Bibata-Modern-Ice DMZ-White Adwaita)" || cursor=""

    mkdir -p "$STATE_DIR" "$(dirname "$INI")"

    # Guarda el estado previo solo la primera vez (para no pisarlo al reaplicar)
    if [ ! -f "$STATE_DIR/gtk-applied" ]; then
        if [ -f "$INI" ]; then
            cp -p -- "$INI" "$STATE_DIR/settings.ini.orig"
        else
            : > "$STATE_DIR/settings.ini.absent"
        fi
        if have_gsettings; then
            : > "$STATE_DIR/gsettings.orig"
            local key
            for key in "${KEYS[@]}"; do
                printf '%s=%s\n' "$key" "$(gsettings get "$SCHEMA" "$key" 2>/dev/null)" >> "$STATE_DIR/gsettings.orig"
            done
        fi
        : > "$STATE_DIR/gtk-applied"
    fi

    {
        echo "# Generado por ALPHA-1 HUD (scripts/gtk-theme.sh). Se restaura con: gtk-theme.sh restore"
        echo "[Settings]"
        echo "gtk-theme-name=$theme"
        echo "gtk-icon-theme-name=$icons"
        [ -n "$cursor" ] && echo "gtk-cursor-theme-name=$cursor"
        echo "gtk-application-prefer-dark-theme=1"
    } > "$INI"

    if have_gsettings; then
        gsettings set "$SCHEMA" gtk-theme "$theme" 2>/dev/null || true
        gsettings set "$SCHEMA" icon-theme "$icons" 2>/dev/null || true
        gsettings set "$SCHEMA" color-scheme prefer-dark 2>/dev/null || true
    fi
    echo "Tema GTK: $theme · iconos: $icons${cursor:+ · cursor: $cursor}"
    echo "Las aplicaciones ya abiertas lo toman al reiniciarse."
}

restore() {
    if [ ! -f "$STATE_DIR/gtk-applied" ]; then
        echo "No hay nada que restaurar."
        return 0
    fi
    if [ -f "$STATE_DIR/settings.ini.orig" ]; then
        cp -p -- "$STATE_DIR/settings.ini.orig" "$INI"
    elif [ -f "$STATE_DIR/settings.ini.absent" ]; then
        rm -f -- "$INI"
    fi
    if [ -f "$STATE_DIR/gsettings.orig" ] && have_gsettings; then
        local key value
        while IFS='=' read -r key value; do
            [ -n "$key" ] && [ -n "$value" ] && gsettings set "$SCHEMA" "$key" "$value" 2>/dev/null
        done < "$STATE_DIR/gsettings.orig"
    fi
    rm -f -- "$STATE_DIR/settings.ini.orig" "$STATE_DIR/settings.ini.absent" \
             "$STATE_DIR/gsettings.orig" "$STATE_DIR/gtk-applied"
    echo "Ajustes GTK restaurados."
}

case "${1:-}" in
    apply)   apply ;;
    restore) restore ;;
    *) echo "Uso: $0 apply|restore" >&2; exit 2 ;;
esac
