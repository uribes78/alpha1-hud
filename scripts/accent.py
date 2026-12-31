#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · accent.py — cambia el color de acento de todo el tema
#
#     accent.py                 muestra el acento actual y los disponibles
#     accent.py amber           cian -> ámbar en barra, abanico, paneles, rofi,
#                               notificaciones, bordes de i3, terminal y fondo
#     accent.py cyan            vuelve al original
#     accent.py '#ff8fd0'       cualquier color (#RRGGBB)
#     accent.py amber --no-reload    solo cambia los archivos
#
#  Cómo funciona: el acento son tres tonos (principal, apagado y profundo)
#  escritos en los archivos del tema. El script sustituye los tres en todos
#  ellos, regenera el fondo y recarga i3, la barra, dunst y el lanzador. El
#  acento en uso se guarda en accent.json; los demás colores (texto, ámbar de
#  aviso, rojo, verde) no se tocan. El cambio es reversible.
# ═══════════════════════════════════════════════════════════════════════════
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STATE = REPO / "accent.json"
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "alpha-hud"

# nombre: (principal, apagado, profundo). Ninguno coincide con otro color de
# la paleta (p. ej. el ámbar de aviso es #ffb454), o el cambio no sería reversible.
PRESETS = {
    "cyan":   ("#52e3ff", "#2b93ad", "#164c5c"),
    "amber":  ("#ffc24d", "#b3832b", "#5c4316"),
    "green":  ("#4dffa6", "#2bad6f", "#165c3a"),
    "red":    ("#ff5d6c", "#ad2b3a", "#5c161e"),
    "violet": ("#b890ff", "#7556b8", "#3b2c5c"),
    "ice":    ("#9fd0ff", "#5a86ad", "#2c435c"),
}
ALIASES = {"cian": "cyan", "ambar": "amber", "ámbar": "amber", "verde": "green", "rojo": "red",
           "violeta": "violet", "hielo": "ice"}
# Resto de la paleta: un acento no puede coincidir con ninguno de estos
RESERVED = {"#070d12", "#0b141b", "#0f1d27", "#1c3340", "#e8f7ff", "#8fb3c4", "#567383",
            "#ffb454", "#ff4d5e", "#58f5b0", "#000000", "#ffffff"}
SUFFIXES = {".ini", ".conf", ".rasi", ".py", ".qml", ".sh", ".json", ".css"}
NAMES = {"config", "dunstrc"}
SKIP_FILES = {"accent.py", "accent.json", "README.md"}
SKIP_DIRS = {".git", "__pycache__", "node_modules"}


def rgb(hex6: str) -> tuple[int, int, int]:
    h = hex6.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def shade(hex6: str, factor: float) -> str:
    return "#" + "".join(f"{round(c * factor):02x}" for c in rgb(hex6))


def current() -> dict:
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
        if all(re.fullmatch(r"#[0-9a-f]{6}", data.get(k, "")) for k in ("primary", "dim", "deep")):
            return data
    except (OSError, ValueError):
        pass
    p, d, e = PRESETS["cyan"]
    return {"name": "cyan", "primary": p, "dim": d, "deep": e}


def theme_files() -> list[Path]:
    files = []
    for path in sorted(REPO.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts) or not path.is_file() or path.is_symlink():
            continue
        if path.name in SKIP_FILES:
            continue
        if path.suffix in SUFFIXES or path.name in NAMES:
            files.append(path)
    return files


def patterns(old: str, new: str):
    """Sustituciones para un tono: hexadecimal (con cualquier prefijo/sufijo alfa) y tripleta RGB."""
    o, n = old.lstrip("#"), new.lstrip("#")
    r, g, b = rgb(old)
    nr, ng, nb = rgb(new)
    triple = re.compile(rf"(?<![\d.]){r}(\s*,\s*){g}(\s*,\s*){b}(?![\d.])")
    return (re.compile(re.escape(o), re.IGNORECASE),
            lambda m: n.upper() if m.group(0).isupper() and not m.group(0).isdigit() else n,
            triple, lambda m: f"{nr}{m.group(1)}{ng}{m.group(2)}{nb}")


def apply(old: dict, new: dict) -> int:
    """Reescribe los archivos. Dos pasadas con marcadores para que los tonos no se pisen."""
    keys = ("primary", "dim", "deep")
    changed = 0
    for path in theme_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        out = text
        for i, key in enumerate(keys):                      # 1) viejo -> marcador
            hex_rx, _hex_fn, tri_rx, _tri_fn = patterns(old[key], new[key])
            out = hex_rx.sub(lambda m, i=i: f"\x00H{i}{'U' if m.group(0).isupper() and not m.group(0).isdigit() else 'L'}\x00", out)
            out = tri_rx.sub(lambda m, i=i: f"\x00T{i}\x01{m.group(1)}\x01{m.group(2)}\x00", out)
        for i, key in enumerate(keys):                      # 2) marcador -> nuevo
            n = new[key].lstrip("#")
            nr, ng, nb = rgb(new[key])
            out = out.replace(f"\x00H{i}U\x00", n.upper()).replace(f"\x00H{i}L\x00", n)
            out = re.sub(rf"\x00T{i}\x01([^\x01]*)\x01([^\x00]*)\x00",
                         lambda m: f"{nr}{m.group(1)}{ng}{m.group(2)}{nb}", out)
        if out != text:
            path.write_text(out, encoding="utf-8")
            changed += 1
    return changed


def collisions(old: dict, new: dict) -> list[str]:
    """Tonos nuevos que ya aparecen en el tema con otro significado (romperían la vuelta atrás)."""
    old_set = {old[k] for k in ("primary", "dim", "deep")}
    wanted = [new[k] for k in ("primary", "dim", "deep")]
    bad = [c for c in wanted if c in RESERVED]
    if len(set(wanted)) < 3:
        bad.append("los tres tonos deben ser distintos")
    fresh = [c for c in wanted if c not in old_set]
    for path in theme_files():
        try:
            text = path.read_text(encoding="utf-8").lower()
        except (OSError, UnicodeDecodeError):
            continue
        for c in fresh:
            if c.lstrip("#") in text and c not in bad:
                bad.append(f"{c} ya se usa en {path.relative_to(REPO)}")
    return bad


def run(cmd, **kw) -> None:
    try:
        subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, **kw)
    except (OSError, subprocess.SubprocessError):
        pass


def background(cmd) -> None:
    try:
        subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def regenerate() -> None:
    print("  · regenerando el fondo…")
    run([sys.executable, str(REPO / "wallpaper" / "generate_wallpaper.py")])
    for pattern in ("lock-*.png", "lockbg-*.png", "desktop-*.png", "desktop-*.json"):   # se rehacen solos con el color nuevo
        for path in CACHE.glob(pattern):
            try:
                path.unlink()
            except OSError:
                pass


def reload_session() -> None:
    if not os.environ.get("DISPLAY"):
        return
    print("  · recargando i3, barra, notificaciones y lanzador…")
    env = {k: v for k, v in os.environ.items() if k not in ("ALPHA_LAUNCHER_DAEMON", "GDK_BACKEND")}
    run(["i3-msg", "reload"])
    desktop = REPO / "widgets" / "alpha_desktop.py"
    live = subprocess.run(["pgrep", "-f", "alpha_desktop.py"], capture_output=True).returncode == 0
    if live:
        run([sys.executable, str(desktop), "stop"])
        import time
        time.sleep(1.0)
        background([sys.executable, str(desktop)])
    else:
        run([str(REPO / "scripts" / "wallpaper.sh")])
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    background([str(config / "polybar" / "launch.sh")])
    if subprocess.run(["pgrep", "-x", "dunst"], capture_output=True).returncode == 0:
        run(["pkill", "-x", "dunst"])
        background(["dunst", "-config", str(config / "dunst" / "dunstrc")])
    try:
        subprocess.run([str(REPO / "bin" / "alpha-launcher"), "restart"], env=env, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except (OSError, subprocess.SubprocessError):
        pass
    run([str(REPO / "scripts" / "lock.sh"), "--prepare"])


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    reload_wanted = "--no-reload" not in sys.argv
    now = current()
    if not args:
        print(f"Acento actual: {now['name']} ({now['primary']})")
        print("Disponibles:   " + "  ".join(PRESETS) + "   o un color '#RRGGBB'")
        return 0
    want = ALIASES.get(args[0].lower(), args[0].lower())
    if want in PRESETS:
        p, d, e = PRESETS[want]
        new = {"name": want, "primary": p, "dim": d, "deep": e}
    elif re.fullmatch(r"#?[0-9a-f]{6}", want):
        p = "#" + want.lstrip("#")
        new = {"name": p, "primary": p, "dim": shade(p, 0.66), "deep": shade(p, 0.34)}
    else:
        sys.stderr.write(f"No conozco el acento «{args[0]}». Usa: {', '.join(PRESETS)} o '#RRGGBB'.\n")
        return 2
    if all(new[k] == now[k] for k in ("primary", "dim", "deep")):
        print(f"El acento ya es {new['name']}.")
        return 0
    bad = collisions(now, new)
    if bad:
        sys.stderr.write("No se puede usar ese color:\n  " + "\n  ".join(bad) + "\n"
                         "Prueba un tono ligeramente distinto.\n")
        return 1
    count = apply(now, new)
    STATE.write_text(json.dumps(new, indent=2) + "\n", encoding="utf-8")
    print(f"Acento: {now['name']} -> {new['name']} ({new['primary']}), {count} archivos cambiados")
    regenerate()
    if reload_wanted:
        reload_session()
    print("Hecho. Las terminales abiertas toman el color nuevo al abrirlas otra vez.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
