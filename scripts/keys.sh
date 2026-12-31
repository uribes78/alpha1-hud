#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · keys.sh
#  Chuleta de atajos en rofi (Super+F1). Se puede escribir para filtrar;
#  Enter o Esc la cierran.
#
#  La lista está escrita a mano para que se lea bien: si cambias un atajo en
#  i3/conf.d/10-keybindings.conf, cámbialo también aquí.
# ═══════════════════════════════════════════════════════════════════════════
set -u
THEME="${XDG_CONFIG_HOME:-$HOME/.config}/rofi/themes/hud.rasi"

row()  { printf '  %-26s %s\n' "$1" "$2"; }
head() { printf '── %s\n' "$1"; }

{
    head "LANZAR"
    row "Super + Enter"            "Terminal"
    row "Super + Espacio"          "Abanico de aplicaciones"
    row "Super + D"                "Buscar aplicación"
    row "Super + Shift + D"        "Ejecutar una orden"
    row "Super + Tab"              "Cambiar de ventana"
    row "Super + N"                "Centro de control y notificaciones"
    row "Super + C"                "Reloj y calendario"
    row "Super + O"                "Salida y entrada de sonido"
    row "Super + P"                "Pantallas: portátil / externa / extender / duplicar"
    row "Super + Shift + P"        "Solo la pantalla del portátil (emergencia)"
    row "Super + F12"              "Terminal desplegable"
    row "Super + X"                "Calculadora"
    row "Super + ."                "Emojis"
    row "Super + I"                "Redes Wi-Fi"
    row "Super + Shift + V"        "Historial del portapapeles"
    row "Super + T"                "Mosaico automático sí / no"
    row "Super + F1"               "Esta chuleta"
    head "SISTEMA"
    row "Super + Shift + E"        "Menú de energía"
    row "Super + Shift + X"        "Bloquear pantalla"
    row "Super + Shift + C"        "Recargar la configuración de i3"
    row "Super + Shift + R"        "Reiniciar i3"
    row "Impr"                     "Captura de pantalla completa"
    row "Shift + Impr"             "Captura de un área"
    row "Super + Impr"             "Captura de la ventana activa"
    row "Ctrl + Impr"              "Grabar la pantalla (otra vez: parar)"
    row "Ctrl + Shift + Impr"      "Grabar un área"
    row "Super + Ctrl + Impr"      "Grabar la ventana activa"
    head "VENTANAS"
    row "Super + Shift + Q"        "Cerrar ventana"
    row "Super + H J K L / flechas"  "Mover el foco"
    row "Super + Shift + H J K L"  "Mover la ventana"
    row "Super + F"                "Pantalla completa"
    row "Super + Shift + Espacio"  "Flotante / mosaico"
    row "Super + clic y arrastrar" "Mover ventana (clic derecho: tamaño)"
    row "Super + R"                "Modo redimensionar (Esc para salir)"
    row "Super + A"                "Foco al contenedor padre"
    row "Super + Shift + A"        "Foco al contenedor hijo"
    head "DISPOSICIÓN"
    row "Super + B"                "Dividir en horizontal"
    row "Super + V"                "Dividir en vertical"
    row "Super + E"                "Mosaico (alternar sentido)"
    row "Super + S"                "Apilado"
    row "Super + W"                "Pestañas"
    head "ESCRITORIOS"
    row "Super + 1 … 0"            "Ir al escritorio 01 … 10"
    row "Super + Shift + 1 … 0"    "Llevar la ventana al escritorio"
    row "Rueda sobre la barra"     "Escritorio anterior / siguiente"
    row "Super + -"                "Mostrar el scratchpad"
    row "Super + Shift + -"        "Enviar la ventana al scratchpad"
    head "DENTRO DEL ABANICO"
    row "← →"                      "Navegar"
    row "Enter / ↓"                "Abrir categoría · lanzar aplicación"
    row "1 … 9"                    "Abrir categoría por número"
    row "↑ / Retroceso"            "Volver a las categorías"
    row "Esc"                      "Volver / cerrar"
    head "MULTIMEDIA"
    row "Teclas de volumen"        "Subir, bajar, silenciar (y micrófono)"
    row "Teclas de brillo"         "Brillo de pantalla"
    row "Play / Siguiente / Anterior" "Control del reproductor"
} | rofi -dmenu -i -no-custom -p "▸ ATAJOS" -theme "$THEME" \
        -theme-str 'window { width: 720px; } listview { columns: 1; lines: 16; spacing: 2px; } element { padding: 6px 12px; children: [ element-text ]; } entry { placeholder: "filtrar…"; }' \
        >/dev/null
exit 0
