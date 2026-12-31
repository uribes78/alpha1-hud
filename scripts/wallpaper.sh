#!/usr/bin/env bash
# ALPHA-1 HUD · aplica el fondo de pantalla (feh > nitrogen > xwallpaper)
set -u
IMG="${XDG_CONFIG_HOME:-$HOME/.config}/alpha-hud/wallpaper/alpha1-hud-1920x1080.png"
[ -f "$IMG" ] || exit 0

if command -v feh >/dev/null 2>&1 && feh --no-fehbg --bg-fill "$IMG" >/dev/null 2>&1; then
    exit 0
fi
if command -v nitrogen >/dev/null 2>&1 && nitrogen --set-zoom-fill --save "$IMG" >/dev/null 2>&1; then
    exit 0
fi
if command -v xwallpaper >/dev/null 2>&1; then
    xwallpaper --zoom "$IMG" >/dev/null 2>&1 || true
fi
