#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · install.sh
#  Instala el tema en el perfil del usuario con enlaces simbólicos:
#
#     ~/.config/alpha-hud            -> raíz de este repositorio
#     ~/.config/i3                   -> i3/
#     ~/.config/polybar              -> polybar/
#     ~/.config/picom                -> picom/
#     ~/.config/dunst                -> dunst/
#     ~/.config/rofi                 -> rofi/
#     ~/.config/kitty                -> kitty/
#     ~/.local/bin/alpha-launcher    -> bin/alpha-launcher
#     ~/.local/bin/alpha-panel       -> bin/alpha-panel
#
#  Lo que ya exista se guarda como <ruta>.bak-AAAAMMDD-HHMMSS (nunca se borra).
#  No usa sudo salvo con --deps (instala los paquetes base con apt).
#  También aplica un tema GTK oscuro (scripts/gtk-theme.sh); --no-gtk lo evita.
#
#  Uso:
#     ./install.sh              instala o actualiza los enlaces
#     ./install.sh --deps       instala paquetes con apt y luego el tema
#     ./install.sh --deps --no-qt   igual, sin Qt (el lanzador usará GTK 3)
#     ./install.sh --no-gtk     no toca el tema de las aplicaciones GTK
#     ./install.sh --uninstall  quita los enlaces y restaura el último backup
#     ./install.sh --help
# ═══════════════════════════════════════════════════════════════════════════
set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd -P)"
# i3/include usan rutas ~/.config/...; el instalador mantiene esa convención.
CONFIG_DIR="$HOME/.config"
HUD_DIR="$CONFIG_DIR/alpha-hud"
BIN_DIR="$HOME/.local/bin"
STAMP="$(date +%Y%m%d-%H%M%S)"

# Paquetes base para Linux Mint 22.x / Ubuntu 24.04 (noble).
# (La fuente JetBrainsMono Nerd Font y las apps de terceros van aparte; ver README.)
APT_PACKAGES=(
    i3
    i3lock
    xsecurelock
    xss-lock
    kitty
    polybar
    picom
    dunst
    rofi
    libnotify-bin
    libgtk-3-bin
    xclip
    xdotool
    wmctrl
    dex
    dconf-cli
    x11-xserver-utils
    x11-utils
    feh
    nitrogen
    maim
    slop
    ffmpeg
    power-profiles-daemon
    pamixer
    pulseaudio-utils
    brightnessctl
    playerctl
    papirus-icon-theme
    network-manager-gnome
    python3-pil
    python3-gi
    python3-gi-cairo
    gir1.2-gtk-3.0
)

# Lanzador con Qt 6 / QML. Es opcional: sin estos paquetes (--no-qt) el
# lanzador usa su interfaz GTK 3, que no necesita nada más que lo de arriba.
QT_PACKAGES=(
    python3-pyqt6
    python3-pyqt6.qtqml
    python3-pyqt6.qtquick
    qml6-module-qtquick
    qml6-module-qtquick-window
    qml6-module-qtqml
    qml6-module-qtqml-workerscript
)

say()  { printf '[..] %s\n' "$*"; }
ok()   { printf '[ok] %s\n' "$*"; }
warn() { printf '[!]  %s\n' "$*" >&2; }
err()  { printf '[x]  %s\n' "$*" >&2; }

usage() {
    cat <<EOF
ALPHA-1 HUD · instalador

Uso: $0 [opción]

  (sin opción)   Crea/actualiza los enlaces simbólicos del tema.
  --deps         Instala con apt los paquetes base (pide sudo) y luego instala.
  --no-qt        Con --deps: no instala Qt; el lanzador usará su interfaz GTK 3.
  --no-gtk       No cambia el tema de las aplicaciones GTK.
  --uninstall    Elimina los enlaces del tema y restaura el backup más reciente.
  --help         Muestra esta ayuda.

El repositorio debe quedarse donde está: los enlaces apuntan a él.
Los backups se guardan junto al destino como <ruta>.bak-<fecha>.
EOF
}

# ── Utilidades de instalación ──────────────────────────────────────────────
backup_target() {
    # Mueve el destino existente a un backup con marca de tiempo.
    local target="$1"
    [ -e "$target" ] || [ -L "$target" ] || return 0
    local backup="${target}.bak-${STAMP}"
    local n=1
    while [ -e "$backup" ] || [ -L "$backup" ]; do
        backup="${target}.bak-${STAMP}-${n}"
        n=$((n + 1))
    done
    mv -- "$target" "$backup"
    say "Backup: $target -> $backup"
}

link_path() {
    # Enlaza src -> dst; si dst ya apunta al mismo sitio, no hace nada.
    local src="$1" dst="$2"
    if [ "$src" = "$dst" ]; then
        ok "Ya está en su sitio: $dst"
        return 0
    fi
    if [ -L "$dst" ] && [ "$(readlink -- "$dst")" = "$src" ]; then
        ok "Ya enlazado: $dst"
        return 0
    fi
    mkdir -p -- "$(dirname -- "$dst")"
    backup_target "$dst"
    ln -s -- "$src" "$dst"
    ok "Enlace: $dst -> $src"
}

restore_latest_backup() {
    # Si existe algún <target>.bak-*, restaura el más reciente.
    local target="$1"
    local latest=""
    latest="$(ls -1dt -- "${target}".bak-* 2>/dev/null | head -n 1 || true)"
    if [ -n "$latest" ] && { [ -e "$latest" ] || [ -L "$latest" ]; }; then
        mv -- "$latest" "$target"
        ok "Backup restaurado: $latest -> $target"
    fi
}

# ── Comprobación de dependencias ───────────────────────────────────────────
check_deps() {
    local missing=() optional_missing=()
    local cmd

    for cmd in i3 polybar picom dunst rofi python3 notify-send; do
        command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
    done

    # gtk-launch (o gio) para abrir los .desktop del abanico
    if ! command -v gtk-launch >/dev/null 2>&1 && ! command -v gio >/dev/null 2>&1; then
        missing+=("gtk-launch")
    fi

    # Lanzador: vale Qt 6 + QML (PyQt6/PySide6) o GTK 3 (PyGObject)
    local py=/usr/bin/python3 qt_ok=0 gtk_ok=0 mod base found
    [ -x "$py" ] || py="$(command -v python3 || true)"
    if [ -n "$py" ]; then
        if "$py" -c 'import PyQt6.QtCore, PyQt6.QtQml' >/dev/null 2>&1 \
           || "$py" -c 'import PySide6.QtCore, PySide6.QtQml' >/dev/null 2>&1; then
            qt_ok=1
            # Módulos QML de Qt 6 (QtQuick, QtQuick.Window, QtQml, WorkerScript)
            for mod in QtQuick QtQuick/Window QtQml QtQml/WorkerScript; do
                found=0
                for base in \
                    /usr/lib/x86_64-linux-gnu/qt6/qml \
                    /usr/lib/aarch64-linux-gnu/qt6/qml \
                    /usr/lib/qt6/qml \
                    /usr/lib64/qt6/qml; do
                    if [ -d "$base/$mod" ]; then
                        found=1
                        break
                    fi
                done
                [ "$found" = 1 ] || qt_ok=0
            done
        fi
        if "$py" -c 'import gi, cairo; gi.require_version("Gtk", "3.0"); gi.require_version("PangoCairo", "1.0"); from gi.repository import Gtk, PangoCairo' >/dev/null 2>&1; then
            gtk_ok=1
        fi
    fi
    if [ "$qt_ok" = 1 ]; then
        ok "Lanzador: usará Qt 6 / QML ($py)"
    elif [ "$gtk_ok" = 1 ]; then
        ok "Lanzador: usará GTK 3 ($py); Qt no está instalado (opcional)"
    else
        missing+=("lanzador: GTK 3 (python3-gi, python3-gi-cairo, gir1.2-gtk-3.0) o Qt 6 (python3-pyqt6*, qml6-module-*)")
    fi

    # Fuente con iconos
    if command -v fc-list >/dev/null 2>&1 \
       && fc-list : family 2>/dev/null | grep -i 'JetBrainsMono Nerd Font' >/dev/null; then
        ok "Fuente JetBrainsMono Nerd Font instalada"
    else
        warn "Falta la fuente 'JetBrainsMono Nerd Font' (iconos y tipografía del HUD)."
        warn "Descárgala de https://www.nerdfonts.com/font-downloads y copia el .ttf a ~/.local/share/fonts; luego: fc-cache -f"
    fi

    # Herramientas opcionales (solo informativo)
    for cmd in kitty maim slop pamixer pactl brightnessctl playerctl xclip xdotool xrandr nmcli \
               xss-lock xsecurelock ffmpeg powerprofilesctl; do
        command -v "$cmd" >/dev/null 2>&1 || optional_missing+=("$cmd")
    done
    # Para el fondo basta con uno de estos
    if ! command -v feh >/dev/null 2>&1 && ! command -v nitrogen >/dev/null 2>&1 \
            && ! command -v xwallpaper >/dev/null 2>&1; then
        optional_missing+=("feh")
    fi
    # Los paneles, el escritorio vivo y las utilidades son GTK 3 en Python
    if ! python3 -c 'import gi; gi.require_version("Gtk", "3.0")' >/dev/null 2>&1; then
        optional_missing+=("python3-gi/gir1.2-gtk-3.0")
    fi

    if [ "${#missing[@]}" -gt 0 ]; then
        warn "Faltan componentes obligatorios: ${missing[*]}"
        warn "Puedes instalarlos con:  ./install.sh --deps"
    else
        ok "Dependencias obligatorias presentes"
    fi
    if [ "${#optional_missing[@]}" -gt 0 ]; then
        say "Opcionales no encontrados: ${optional_missing[*]}"
        say "  (la mayoría están en el comando apt del README; las apps del abanico dependen de lo que tengas instalado)"
    fi
}

# ── Instalación de paquetes (--deps) ───────────────────────────────────────
install_deps() {
    if ! command -v apt-get >/dev/null 2>&1; then
        err "apt-get no está disponible en este sistema; instala a mano los paquetes del README."
        return 1
    fi
    local sudo_cmd=()
    if [ "$(id -u)" -ne 0 ]; then
        if command -v sudo >/dev/null 2>&1; then
            sudo_cmd=(sudo)
        else
            err "Se necesita sudo para instalar paquetes (o ejecuta como root)."
            return 1
        fi
    fi
    local packages=("${APT_PACKAGES[@]}")
    if [ "$WITH_QT" = 1 ]; then
        packages+=("${QT_PACKAGES[@]}")
    fi
    say "Instalando paquetes base con apt (pide contraseña de sudo si hace falta)..."
    "${sudo_cmd[@]}" apt-get update
    "${sudo_cmd[@]}" env DEBIAN_FRONTEND=noninteractive \
        apt-get install -y "${packages[@]}"
    ok "Paquetes base instalados"
}

# ── Instalación del tema ───────────────────────────────────────────────────
install_theme() {
    say "ALPHA-1 HUD · instalando desde $REPO_DIR"

    # Permisos de ejecución por si el repo se copió sin ellos
    chmod +x -- \
        "$REPO_DIR/bin/alpha-launcher" \
        "$REPO_DIR/bin/alpha-panel" \
        "$REPO_DIR/widgets/"*.py \
        "$REPO_DIR/scripts/"*.py \
        "$REPO_DIR/polybar/scripts/"*.py \
        "$REPO_DIR/scripts/"*.sh \
        "$REPO_DIR/polybar/launch.sh" \
        "$REPO_DIR/polybar/scripts/"*.sh \
        "$REPO_DIR/launcher/alpha_launcher.py" \
        "$REPO_DIR/wallpaper/generate_wallpaper.py" 2>/dev/null || true

    if [ ! -f "$REPO_DIR/wallpaper/alpha1-hud-1920x1080.png" ] \
       && command -v python3 >/dev/null 2>&1; then
        say "No hay fondo pregenerado; generando wallpaper/alpha1-hud-1920x1080.png..."
        python3 "$REPO_DIR/wallpaper/generate_wallpaper.py" \
            --out "$REPO_DIR/wallpaper/alpha1-hud-1920x1080.png" >/dev/null 2>&1 \
            || warn "No se pudo generar el fondo (¿falta Pillow? python3-pil)."
    fi

    link_path "$REPO_DIR/i3"                     "$CONFIG_DIR/i3"
    link_path "$REPO_DIR/polybar"                "$CONFIG_DIR/polybar"
    link_path "$REPO_DIR/picom"                  "$CONFIG_DIR/picom"
    link_path "$REPO_DIR/dunst"                  "$CONFIG_DIR/dunst"
    link_path "$REPO_DIR/rofi"                   "$CONFIG_DIR/rofi"
    link_path "$REPO_DIR/kitty"                  "$CONFIG_DIR/kitty"
    link_path "$REPO_DIR"                        "$HUD_DIR"
    link_path "$REPO_DIR/bin/alpha-launcher"     "$BIN_DIR/alpha-launcher"
    link_path "$REPO_DIR/bin/alpha-panel"        "$BIN_DIR/alpha-panel"

    if [ "$WITH_GTK_THEME" = 1 ]; then
        echo
        "$REPO_DIR/scripts/gtk-theme.sh" apply || warn "No se pudo aplicar el tema GTK"
    fi

    echo
    check_deps
    echo
    if command -v i3 >/dev/null 2>&1; then
        if HOME="$HOME" i3 -C -c "$CONFIG_DIR/i3/config" >/dev/null 2>&1; then
            ok "Configuración de i3 válida (i3 -C)"
        else
            warn "i3 -C ha informado de algún problema en $CONFIG_DIR/i3/config"
        fi
    fi
    case ":$PATH:" in
        *":$BIN_DIR:"*) ;;
        *)
            warn "$BIN_DIR no está en tu PATH actual."
            warn "Abre una sesión nueva o añade:  export PATH=\"\$HOME/.local/bin:\$PATH\""
            ;;
    esac

    cat <<EOF

Listo. Siguientes pasos:
  1) Cierra sesión y elige la sesión «i3» en el gestor de inicio (o reinicia i3 si ya estás dentro).
  2) Al entrar, scripts/autostart.sh arranca Polybar, Picom, Dunst, el fondo y el lanzador.
  3) Pulsa Super+Espacio (o el botón GRID / el botón flotante) para abrir el abanico.
  4) Super+N abre el centro de control y Super+F1 la chuleta de atajos.

Tras editar launcher/config.json:  alpha-launcher restart
Logs:      ~/.cache/alpha-hud/*.log
Atajos:    ver README.md
Deshacer:  $0 --uninstall
EOF
}

# ── Desinstalación ─────────────────────────────────────────────────────────
uninstall_theme() {
    say "ALPHA-1 HUD · desinstalando"
    "$REPO_DIR/scripts/gtk-theme.sh" restore || true
    if [ -x "$BIN_DIR/alpha-launcher" ] && "$BIN_DIR/alpha-launcher" status >/dev/null 2>&1; then
        "$BIN_DIR/alpha-launcher" quit >/dev/null 2>&1 || true
        say "Daemon del lanzador detenido"
    fi

    local targets=(
        "$CONFIG_DIR/i3"
        "$CONFIG_DIR/polybar"
        "$CONFIG_DIR/picom"
        "$CONFIG_DIR/dunst"
        "$CONFIG_DIR/rofi"
        "$CONFIG_DIR/kitty"
        "$HUD_DIR"
        "$BIN_DIR/alpha-launcher"
        "$BIN_DIR/alpha-panel"
    )
    local t
    for t in "${targets[@]}"; do
        if [ -L "$t" ]; then
            rm -- "$t"
            ok "Enlace eliminado: $t"
            restore_latest_backup "$t"
        elif [ -e "$t" ]; then
            warn "No es un enlace simbólico; se deja intacto: $t"
        fi
    done

    echo
    ok "Desinstalación terminada. Los logs y backups (.bak-*) se conservan."
    say "Si quieres borrar también los logs: rm -rf ~/.cache/alpha-hud"
}

# ── Punto de entrada ───────────────────────────────────────────────────────
MODE="install"
WITH_QT=1
WITH_GTK_THEME=1
for arg in "$@"; do
    case "$arg" in
        --deps)       MODE="deps" ;;
        --no-qt)      WITH_QT=0 ;;
        --no-gtk)     WITH_GTK_THEME=0 ;;
        --uninstall)  MODE="uninstall" ;;
        -h|--help)    usage; exit 0 ;;
        *)
            err "Opción desconocida: $arg"
            echo
            usage
            exit 2
            ;;
    esac
done

case "$MODE" in
    install)
        install_theme
        ;;
    deps)
        install_deps
        echo
        install_theme
        ;;
    uninstall)
        uninstall_theme
        ;;
esac
