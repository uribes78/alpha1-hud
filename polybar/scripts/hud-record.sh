#!/bin/sh
# ALPHA-1 HUD · indicador de grabación para Polybar.
# Sin grabación no imprime nada y el módulo desaparece de la barra.
t="$("$HOME/.config/alpha-hud/scripts/record.sh" status 2>/dev/null)"
[ -n "$t" ] && printf '%%{F#ff4d5e}\357\204\221 REC %s%%{F-}\n' "$t" || echo ""
