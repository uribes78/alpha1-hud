#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · login-theme.sh — pantalla de inicio de sesión con el tema
#
#  Aplica el aspecto del HUD a la pantalla de acceso de Linux Mint (LightDM
#  con slick-greeter): fondo ALPHA-1, tema oscuro, letra JetBrains Mono y sin
#  la rejilla de puntos. La disposición (lista de usuarios y cuadro de
#  contraseña) es la de slick-greeter y no se puede cambiar.
#
#     sudo login-theme.sh apply      aplica el tema
#     sudo login-theme.sh restore    lo deja como estaba
#          login-theme.sh status     dice qué hay aplicado (sin sudo)
#
#  Qué toca (y nada más):
#     /etc/lightdm/slick-greeter.conf        ajustes de la pantalla de acceso
#     /usr/share/backgrounds/alpha1/         copia del fondo
#     /usr/local/share/fonts/alpha1/         copia de la fuente
#  El fondo y la fuente se copian porque la pantalla de acceso no puede leer
#  tu carpeta personal antes de que inicies sesión (y menos si está cifrada).
#  Si ya había un slick-greeter.conf (p. ej. de «Ventana de inicio de sesión»
#  de Mint) se guarda al lado como .alpha1-backup y «restore» lo devuelve.
#
#  El cambio se ve al cerrar sesión. Para verlo sin cerrarla:
#     dm-tool add-nested-seat          (abre la pantalla de acceso en una ventana)
#  Tras cambiar el color de acento (accent.py), vuelve a ejecutar «apply» para
#  que el fondo de la pantalla de acceso tome el color nuevo.
# ═══════════════════════════════════════════════════════════════════════════
set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")/.." && pwd)"
# ALPHA_LOGIN_ROOT: prefijo para pruebas (escribe ahí en vez de en / y no pide root)
ROOT="${ALPHA_LOGIN_ROOT:-}"
CONF="$ROOT/etc/lightdm/slick-greeter.conf"
BACKUP="$CONF.alpha1-backup"
BG_DIR="$ROOT/usr/share/backgrounds/alpha1"
FONT_DIR="$ROOT/usr/local/share/fonts/alpha1"
MARK="# ALPHA-1 HUD · generado por login-theme.sh (restore lo quita)"
BG_COLOR="#070d12"

say()  { printf '  %s\n' "$*"; }
die()  { printf 'login-theme: %s\n' "$*" >&2; exit 1; }

need_root() {
    [ -n "$ROOT" ] && return 0
    [ "$(id -u)" -eq 0 ] || die "hace falta sudo:  sudo $0 ${1:-apply}"
}

is_ours() { [ -f "$CONF" ] && grep -qF "$MARK" "$CONF"; }

# Carpeta personal de quien llamó a sudo (ahí están el fondo y la fuente)
user_home() {
    local user="${SUDO_USER:-${USER:-}}"
    local home
    home="$(getent passwd "$user" 2>/dev/null | cut -d: -f6)"
    printf '%s' "${home:-$HOME}"
}

find_wallpaper() {
    local f
    for f in "$REPO_DIR"/wallpaper/alpha1-hud-*.png; do
        [ -f "$f" ] && { printf '%s' "$f"; return 0; }
    done
    return 1
}

find_fonts() {
    local home
    home="$(user_home)"
    find "$home/.local/share/fonts" "$home/.fonts" -maxdepth 3 -type f \
        \( -iname 'JetBrains*Mono*Nerd*.ttf' -o -iname 'JetBrainsMonoNerdFont-*.ttf' \) 2>/dev/null | head -8
}

pick_theme() {
    local t
    for t in Mint-Y-Dark-Aqua Mint-Y-Dark Mint-L-Dark-Aqua Mint-L-Dark Adwaita-dark; do
        [ -d "/usr/share/themes/$t" ] && { printf '%s' "$t"; return 0; }
    done
    printf 'Adwaita'
}

check_greeter() {
    [ -n "$ROOT" ] && return 0
    command -v slick-greeter >/dev/null 2>&1 \
        || die "no está slick-greeter: este script solo sirve para la pantalla de acceso de Linux Mint (LightDM + slick-greeter)"
}

apply() {
    need_root apply
    check_greeter
    local wall
    wall="$(find_wallpaper)" || die "no encuentro el fondo en $REPO_DIR/wallpaper (genera uno con generate_wallpaper.py)"

    echo "ALPHA-1 · pantalla de inicio de sesión"
    install -d -m 755 "$BG_DIR"
    install -m 644 "$wall" "$BG_DIR/alpha1-login.png"
    say "fondo     -> $BG_DIR/alpha1-login.png"

    local font_name="Ubuntu 11" fonts count=0
    fonts="$(find_fonts || true)"
    if [ -n "$fonts" ]; then
        install -d -m 755 "$FONT_DIR"
        while IFS= read -r f; do
            [ -n "$f" ] || continue
            install -m 644 "$f" "$FONT_DIR/"
            count=$((count + 1))
        done <<<"$fonts"
        [ -z "$ROOT" ] && fc-cache -f "$FONT_DIR" >/dev/null 2>&1 || true
        font_name="JetBrainsMono Nerd Font 11"
        say "fuente    -> $FONT_DIR ($count archivo(s))"
    elif fc-list 2>/dev/null | grep -qi '^/usr.*JetBrains.*Mono'; then
        font_name="JetBrainsMono Nerd Font 11"
        say "fuente    -> ya está instalada para todo el sistema"
    else
        say "fuente    -> no encontré JetBrains Mono Nerd Font en tu carpeta; se usa la de Mint"
    fi

    local theme
    theme="$(pick_theme)"
    install -d -m 755 "$(dirname "$CONF")"
    if [ -f "$CONF" ] && ! is_ours && [ ! -f "$BACKUP" ]; then
        cp -p "$CONF" "$BACKUP"
        say "copia     -> $BACKUP (ajustes que había)"
    fi
    cat >"$CONF.tmp" <<CONF_EOF
$MARK
[Greeter]
background=${BG_DIR#"$ROOT"}/alpha1-login.png
background-color=$BG_COLOR
draw-user-backgrounds=false
draw-grid=false
theme-name=$theme
font-name=$font_name
show-hostname=true
show-clock=true
clock-format=%H:%M
CONF_EOF
    chmod 644 "$CONF.tmp"
    mv -f "$CONF.tmp" "$CONF"
    say "ajustes   -> $CONF (tema $theme, letra $font_name)"
    echo "Hecho. Se ve al cerrar sesión; para verlo ya:  dm-tool add-nested-seat"
    echo "Para deshacerlo:  sudo $0 restore"
}

restore() {
    need_root restore
    echo "ALPHA-1 · restaurar la pantalla de inicio de sesión"
    if is_ours; then
        if [ -f "$BACKUP" ]; then
            mv -f "$BACKUP" "$CONF"
            say "ajustes   -> devueltos los que había ($CONF)"
        else
            rm -f "$CONF"
            say "ajustes   -> quitado $CONF (vuelve el aspecto de Mint)"
        fi
    elif [ -f "$CONF" ]; then
        say "ajustes   -> $CONF no es de este script: no se toca"
    else
        say "ajustes   -> no había nada aplicado"
    fi
    # Solo se borran los archivos que este script copia, y la carpeta si queda vacía
    if [ -d "$BG_DIR" ]; then
        rm -f "$BG_DIR/alpha1-login.png"
        rmdir "$BG_DIR" 2>/dev/null || true
        say "fondo     -> quitado"
    fi
    if [ -d "$FONT_DIR" ]; then
        find "$FONT_DIR" -maxdepth 1 -type f -iname 'JetBrains*Mono*.ttf' -delete
        rmdir "$FONT_DIR" 2>/dev/null || true
        [ -z "$ROOT" ] && fc-cache -f >/dev/null 2>&1 || true
        say "fuente    -> quitada"
    fi
    echo "Hecho."
}

status() {
    if is_ours; then
        echo "Tema ALPHA-1 aplicado en la pantalla de inicio de sesión:"
        grep -v '^#' "$CONF" | sed 's/^/  /'
        [ -f "$BG_DIR/alpha1-login.png" ] || echo "  AVISO: falta el fondo en $BG_DIR (ejecuta apply otra vez)"
        [ -f "$BACKUP" ] && echo "  (hay copia de los ajustes anteriores: $BACKUP)"
    elif [ -f "$CONF" ]; then
        echo "Hay un $CONF que no es de este script (ajustes propios o de Mint)."
    else
        echo "Sin tema aplicado: la pantalla de inicio de sesión es la de Mint."
    fi
    return 0
}

case "${1:-status}" in
    apply)   apply ;;
    restore) restore ;;
    status)  status ;;
    *)       echo "uso: sudo $0 apply | restore      ·      $0 status" >&2; exit 2 ;;
esac
