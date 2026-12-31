#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════════════════
#  ALPHA-1 HUD · hudtool.py — utilidades rápidas sobre rofi
#
#     hudtool.py calc          calculadora (Super+X)
#     hudtool.py emoji         selector de emojis en español (Super+.)
#     hudtool.py wifi          redes Wi-Fi (Super+I)
#     hudtool.py clip          historial del portapapeles (Super+Shift+V)
#     hudtool.py clip-daemon   vigila el portapapeles (lo lanza autostart.sh)
#     hudtool.py clip-clear    borra el historial
#     hudtool.py audio         elegir salida y entrada de sonido (Super+O)
#     hudtool.py display       pantallas: portátil / externa / extender / duplicar (Super+P)
#     hudtool.py display internal    solo la del portátil, sin preguntar (Super+Shift+P)
#     hudtool.py night [on|off|toggle|menu|status]   luz nocturna y su horario
#     hudtool.py night daemon  aplica el horario (lo lanza autostart.sh)
#     hudtool.py power [perfil]      perfil de energía (ahorro / equilibrado / rendimiento)
#
#  Todo usa el tema rofi/themes/hud.rasi. El resultado elegido se copia al
#  portapapeles (necesita xclip).
#
#  Portapapeles y privacidad: el historial guarda solo texto, como mucho
#  CLIP_MAX entradas, en $XDG_RUNTIME_DIR (memoria: se borra al cerrar la
#  sesión, nunca llega al disco) y con permisos 600. Lo que copian los
#  gestores de contraseñas que lo señalan (KeePassXC…) no se guarda. Para no
#  tener historial, comenta la línea «clip-daemon» de scripts/autostart.sh.
# ═══════════════════════════════════════════════════════════════════════════
import ast
import json
import math
import operator
import os
import subprocess
import sys
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "alpha-hud"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/alpha-hud-{os.getuid()}") / "alpha-hud"
THEME = CONFIG / "rofi" / "themes" / "hud.rasi"
CLIP_FILE = RUNTIME / "clipboard.json"
CLIP_MAX = 50
CLIP_MAX_CHARS = 20000


# ── comunes ────────────────────────────────────────────────────────────────
def rofi(lines, prompt, *extra, mesg=None, width="46%", timeout=None):
    """Devuelve (código de salida, texto elegido)."""
    cmd = ["rofi", "-dmenu", "-i", "-p", prompt, "-theme", str(THEME),
           "-theme-str", f"window {{ width: {width}; }} listview {{ columns: 1; lines: 9; }} "
                         "element-icon { enabled: false; }"]
    if mesg:
        cmd += ["-mesg", mesg]
    cmd += list(extra)
    try:
        out = subprocess.run(cmd, input="\n".join(lines), capture_output=True, text=True, timeout=timeout)
    except OSError:
        return 1, ""
    return out.returncode, out.stdout.rstrip("\n")


def copy(text):
    try:
        subprocess.run(["xclip", "-selection", "clipboard"], input=text, text=True, check=True, timeout=3)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def notify(title, body="", ms=2200):
    subprocess.run(["notify-send", "-a", "ALPHA-1", "-t", str(ms),
                    "-h", "string:x-dunst-stack-tag:alpha-tool", title, body], check=False)


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ── calculadora ────────────────────────────────────────────────────────────
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
       ast.USub: operator.neg, ast.UAdd: operator.pos}
NAMES = {"pi": math.pi, "e": math.e, "tau": math.tau}
FUNCS = {n: getattr(math, n) for n in ("sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "log", "log2",
                                       "log10", "exp", "floor", "ceil", "radians", "degrees", "factorial")}
FUNCS.update({"abs": abs, "round": round, "min": min, "max": max, "raiz": math.sqrt, "ln": math.log})


def evaluate(expr):
    """Evalúa aritmética sin ejecutar código: solo números, operadores y funciones de la lista."""
    expr = expr.strip().replace("^", "**").replace("×", "*").replace("÷", "/").replace("%", "/100")
    if "," in expr and "(" not in expr:
        expr = expr.replace(",", ".")          # coma decimal

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 4096 or abs(left) > 1e150):
                raise ValueError("exponente demasiado grande")
            return OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.operand))
        if isinstance(node, ast.Name) and node.id in NAMES:
            return NAMES[node.id]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCS and not node.keywords:
            return FUNCS[node.func.id](*[walk(a) for a in node.args])
        raise ValueError("expresión no válida")

    return walk(ast.parse(expr, mode="eval"))


def fmt_number(value):
    if isinstance(value, float):
        if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        return f"{value:.10g}"
    return str(value)


def cmd_calc():
    history = []
    mesg = "Escribe una operación:  <b>1250*1.16</b>   <b>sqrt(2)</b>   <b>15% * 480</b>   <b>2^10</b>"
    while True:
        code, text = rofi(history, "▸ CALC", "-markup-rows", mesg=mesg)
        if code != 0 or not text.strip():
            return 0
        if text in history:                      # elegir una línea anterior la copia
            result = text.rsplit("= ", 1)[-1].replace("<b>", "").replace("</b>", "")
            if copy(result):
                notify("COPIADO", result)
            return 0
        try:
            result = fmt_number(evaluate(text))
        except ZeroDivisionError:
            mesg = f"<span foreground='#ff4d5e'>{esc(text)}: división entre cero</span>"
            continue
        except (ValueError, SyntaxError, TypeError, OverflowError, ArithmeticError):
            mesg = f"<span foreground='#ff4d5e'>No entiendo «{esc(text)}»</span>"
            continue
        copied = copy(result)
        history.insert(0, f"{esc(text)} = <b>{esc(result)}</b>")
        mesg = f"{esc(text)} = <b>{esc(result)}</b>" + ("   ·   copiado" if copied else "")


# ── emojis ─────────────────────────────────────────────────────────────────
def emoji_list():
    cache = CACHE / "emoji.txt"
    if cache.exists() and cache.stat().st_size > 1000:
        return cache.read_text(encoding="utf-8").splitlines()
    lines = []
    try:
        from gi.repository import Gio, GLib
        lang = (os.environ.get("LANG") or "es")[:2]
        base = Path("/usr/share/gtk-3.0/emoji")
        path = next(p for p in (base / f"{lang}.gresource", base / "es.gresource") if p.exists())
        res = Gio.Resource.load(str(path))
        data = res.lookup_data(f"/org/gtk/libgtk/emoji/{path.stem}.data", 0)
        table = GLib.Variant.new_from_bytes(GLib.VariantType("a(ausasu)"), data, False)
        if not table.is_normal_form():
            raise ValueError("formato desconocido")
        for codes, name, keywords, _group in table.unpack():
            glyph = "".join(chr(c) for c in codes if c)     # 0 = hueco del tono de piel
            extra = " ".join(k for k in keywords if k not in name)
            lines.append(f"{glyph}  {name}" + (f"  · {extra}" if extra else ""))
    except Exception:  # noqa: BLE001 - sin datos de GTK: nombres Unicode en inglés
        import unicodedata
        for start, end in ((0x1F600, 0x1F64F), (0x1F300, 0x1F5FF), (0x1F680, 0x1F6FF), (0x1F900, 0x1F9FF),
                           (0x2600, 0x26FF), (0x2700, 0x27BF)):
            for cp in range(start, end + 1):
                name = unicodedata.name(chr(cp), "")
                if name:
                    lines.append(f"{chr(cp)}  {name.lower()}")
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        cache.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        pass
    return lines


def cmd_emoji():
    code, text = rofi(emoji_list(), "▸ EMOJI", "-no-custom", mesg="Escribe para buscar · Intro lo copia al portapapeles")
    if code != 0 or not text:
        return 0
    glyph = text.split("  ", 1)[0]
    if copy(glyph):
        notify("COPIADO", f"{glyph}   pégalo con Ctrl+V")
    return 0


# ── Wi-Fi ──────────────────────────────────────────────────────────────────
def nmcli(*args, timeout=30):
    try:
        out = subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return 1, "", "nmcli no respondió"
    return out.returncode, out.stdout, out.stderr.strip()


def split_terse(line):
    """Separa una línea de `nmcli -t` respetando los «\\:» escapados."""
    fields, cur, i = [], "", 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            cur += line[i + 1]
            i += 2
            continue
        if ch == ":":
            fields.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    fields.append(cur)
    return fields


def cmd_wifi():
    _rc, state, _err = nmcli("radio", "wifi")
    enabled = state.strip() == "enabled"
    if not enabled:
        code, text = rofi(["\uf1eb   Encender el Wi-Fi"], "▸ WI-FI", "-no-custom", mesg="El Wi-Fi está apagado")
        if code == 0 and text:
            nmcli("radio", "wifi", "on")
            notify("WI-FI", "encendido")
        return 0

    _rc, out, _err = nmcli("-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list", "--rescan", "auto")
    nets = {}
    for line in out.splitlines():
        parts = split_terse(line)
        if len(parts) < 4 or not parts[3]:
            continue
        in_use, signal, security, ssid = parts[0] == "*", int(parts[1] or 0), parts[2], parts[3]
        old = nets.get(ssid)
        if old is None or in_use or (signal > old[1] and not old[0]):
            nets[ssid] = (in_use, signal, security)
    _rc, known_out, _err = nmcli("-t", "-f", "NAME", "connection", "show")
    known = {split_terse(n)[0] for n in known_out.splitlines()}

    ordered = sorted(nets.items(), key=lambda kv: (not kv[1][0], -kv[1][1]))
    rows = []
    for ssid, (in_use, signal, security) in ordered:
        bars = "▂▄▆█"[: max(1, min(4, signal // 25 + 1))].ljust(4, " ")
        lock = "\uf023" if security and security != "--" else " "
        mark = "\uf00c" if in_use else " "
        rows.append(f"{mark}  {bars}  {lock}  {esc(ssid)}" + ("   <span foreground='#567383'>guardada</span>"
                                                               if ssid in known and not in_use else ""))
    actions = ["\uf011   Apagar el Wi-Fi", "\uf013   Ajustes de red…"]
    code, text = rofi(rows + actions, "▸ WI-FI", "-no-custom", "-markup-rows", "-format", "i",
                      mesg="Intro conecta · la red actual lleva \uf00c")
    if code != 0 or text == "":
        return 0
    index = int(text)
    if index == len(rows):
        nmcli("radio", "wifi", "off")
        notify("WI-FI", "apagado")
        return 0
    if index == len(rows) + 1:
        subprocess.Popen(["nm-connection-editor"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    ssid, (in_use, _signal, security) = ordered[index]
    if in_use:
        code, pick = rofi(["Desconectar", "Cancelar"], f"▸ {ssid}", "-no-custom", width="30%")
        if code == 0 and pick == "Desconectar":
            nmcli("connection", "down", "id", ssid)
            notify("WI-FI", f"desconectado de {ssid}")
        return 0
    notify("WI-FI", f"conectando a {ssid}…", 4000)
    if ssid in known:
        rc, _out, err = nmcli("connection", "up", "id", ssid, timeout=45)
    elif security and security != "--":
        code, password = rofi([], f"▸ CLAVE DE {ssid}", "-password", width="34%")
        if code != 0 or not password:
            return 0
        rc, _out, err = nmcli("device", "wifi", "connect", ssid, "password", password, timeout=45)
    else:
        rc, _out, err = nmcli("device", "wifi", "connect", ssid, timeout=45)
    notify("WI-FI", f"conectado a {ssid}" if rc == 0 else f"no se pudo conectar: {err[:120]}", 4000)
    return 0


# ── portapapeles ───────────────────────────────────────────────────────────
def clip_load():
    try:
        data = json.loads(CLIP_FILE.read_text(encoding="utf-8"))
        return [str(x) for x in data if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def clip_save(items):
    RUNTIME.mkdir(parents=True, exist_ok=True)
    os.chmod(RUNTIME, 0o700)
    tmp = CLIP_FILE.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(items[:CLIP_MAX], fh, ensure_ascii=False)
    os.replace(tmp, CLIP_FILE)


def cmd_clip_daemon():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, Gtk

    pidfile = RUNTIME / "clipboard.pid"
    try:
        old = int(pidfile.read_text())
        if b"hudtool.py" in Path(f"/proc/{old}/cmdline").read_bytes():
            return 0                             # ya hay uno
    except (OSError, ValueError):
        pass
    RUNTIME.mkdir(parents=True, exist_ok=True)
    pidfile.write_text(f"{os.getpid()}\n")

    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    secret_hints = ("x-kde-passwordManagerHint", "ExcludeClipboardContentFromMonitorProcessing")

    def on_text(_cb, text):
        if not text or not text.strip() or len(text) > CLIP_MAX_CHARS:
            return
        items = clip_load()
        if items and items[0] == text:
            return
        clip_save([text] + [i for i in items if i != text])

    def on_targets(cb, atoms, *_a):
        names = [a.name() for a in (atoms or [])]
        if any(h in names for h in secret_hints):
            return                               # copiado por un gestor de contraseñas
        cb.request_text(on_text)

    def on_change(cb, _event):
        cb.request_targets(on_targets)

    clipboard.connect("owner-change", on_change)
    try:
        Gtk.main()
    finally:
        pidfile.unlink(missing_ok=True)
    return 0


def cmd_clip():
    items = clip_load()
    if not items:
        notify("PORTAPAPELES", "El historial está vacío")
        return 0
    rows = []
    for text in items:
        one = " ⏎ ".join(part.strip() for part in text.strip().splitlines() if part.strip())
        rows.append(one[:110] + ("…" if len(one) > 110 else ""))
    code, text = rofi(rows, "▸ PORTAPAPELES", "-no-custom", "-format", "i", "-kb-custom-1", "Alt+Delete",
                      mesg="Intro copia de nuevo · Alt+Supr borra todo el historial", width="60%")
    if code == 10:
        cmd_clip_clear()
        notify("PORTAPAPELES", "Historial borrado")
        return 0
    if code != 0 or text == "":
        return 0
    if copy(items[int(text)]):
        notify("COPIADO", "pégalo con Ctrl+V", 1500)
    return 0


def cmd_clip_clear():
    try:
        CLIP_FILE.unlink()
    except OSError:
        pass
    return 0


# ── sonido: dispositivos de salida y entrada ───────────────────────────────
def _pactl_json(what):
    try:
        out = subprocess.run(["pactl", "-f", "json", "list", what], capture_output=True, text=True, timeout=4,
                             env={**os.environ, "LC_ALL": "C"})
        return json.loads(out.stdout) if out.returncode == 0 else []
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def _pactl(*args):
    try:
        out = subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=4)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


PORT_NAMES = (("headphone", "Auriculares"), ("headset", "Auriculares con micro"), ("speaker", "Altavoces"),
              ("hdmi", "HDMI"), ("displayport", "DisplayPort"), ("internal mic", "Micrófono interno"),
              ("digital mic", "Micrófono interno"), ("mic", "Micrófono"), ("line", "Línea"))


def _device_label(dev):
    """Nombre corto y legible: el del puerto activo (Altavoces, Auriculares…) o la descripción."""
    desc = str(dev.get("description") or dev.get("name") or "?")
    props = dev.get("properties") or {}
    if props.get("device.bus") == "bluetooth" or "bluez" in str(dev.get("name")):
        return f"\uf293 {desc}"
    port = next((p for p in dev.get("ports") or [] if p.get("name") == dev.get("active_port")), None)
    text = str(port.get("description")) if port else desc
    low = text.lower()
    for key, nice in PORT_NAMES:
        if key in low:
            digits = "".join(ch for ch in text if ch.isdigit())
            return nice + (f" {digits}" if digits and key in ("hdmi", "displayport") else "")
    for cut in ("Controller ", "Audio "):
        if cut in text:
            text = text.split(cut, 1)[1]
    return text[:34]


def audio_devices(kind):
    """kind: "sink" (salida) o "source" (entrada). Lista de {name, label, default}."""
    default = _pactl("get-default-sink" if kind == "sink" else "get-default-source")
    out = []
    for dev in _pactl_json("sinks" if kind == "sink" else "sources"):
        name = str(dev.get("name", ""))
        if kind == "source" and (name.endswith(".monitor")
                                 or (dev.get("properties") or {}).get("device.class") == "monitor"):
            continue
        port = next((p for p in dev.get("ports") or [] if p.get("name") == dev.get("active_port")), None)
        unplugged = bool(port) and str(port.get("availability", "")).lower() in ("not available", "no")
        if unplugged and name != default:
            continue                             # p. ej. HDMI sin nada enchufado
        out.append({"name": name, "label": _device_label(dev), "default": name == default})
    seen = {}
    for dev in out:                              # etiquetas repetidas: se numeran
        seen[dev["label"]] = seen.get(dev["label"], 0) + 1
        if seen[dev["label"]] > 1:
            dev["label"] += f" ({seen[dev['label']]})"
    return out


def set_audio_device(kind, name):
    if kind == "sink":
        _pactl("set-default-sink", name)
        for line in _pactl("list", "short", "sink-inputs").splitlines():   # lo que ya suena se cambia también
            if line.split():
                _pactl("move-sink-input", line.split()[0], name)
    else:
        _pactl("set-default-source", name)
        for line in _pactl("list", "short", "source-outputs").splitlines():
            if line.split():
                _pactl("move-source-output", line.split()[0], name)


def cmd_audio():
    sinks, sources = audio_devices("sink"), audio_devices("source")
    rows, targets = [], []
    for kind, title, glyph, devs in (("sink", "SALIDA ", "\uf028", sinks), ("source", "ENTRADA", "\uf130", sources)):
        for dev in devs:
            mark = "\uf00c" if dev["default"] else " "
            rows.append(f"{glyph}  <span foreground='#567383'>{title}</span>   {mark}  {esc(dev['label'])}")
            targets.append((kind, dev))
    if not rows:
        notify("SONIDO", "No encuentro dispositivos de sonido (¿está pactl?)")
        return 0
    rows.append("\uf1de  Mezclador (pavucontrol)…")
    code, text = rofi(rows, "▸ SONIDO", "-no-custom", "-markup-rows", "-format", "i",
                      mesg="Intro elige el dispositivo · el actual lleva \uf00c")
    if code != 0 or text == "":
        return 0
    index = int(text)
    if index == len(targets):
        subprocess.Popen(["pavucontrol"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    kind, dev = targets[index]
    set_audio_device(kind, dev["name"])
    notify("SALIDA DE SONIDO" if kind == "sink" else "ENTRADA DE SONIDO", dev["label"])
    return 0


# ── perfiles de energía (power-profiles-daemon) ────────────────────────────
POWER_LABELS = {"power-saver": "AHORRO", "balanced": "EQUILIBRADO", "performance": "RENDIMIENTO"}
POWER_ORDER = ("power-saver", "balanced", "performance")


def power_profiles():
    """Devuelve (perfiles disponibles en orden, perfil activo). ([], "") si no hay servicio."""
    import re
    try:
        out = subprocess.run(["powerprofilesctl", "list"], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return [], ""
    if out.returncode != 0:
        return [], ""
    found, active = [], ""
    for line in out.stdout.splitlines():
        m = re.match(r"^(\*?)\s*([a-z-]+):\s*$", line)
        if m:
            found.append(m.group(2))
            if m.group(1):
                active = m.group(2)
    return [p for p in POWER_ORDER if p in found], active


def set_power_profile(name):
    try:
        return subprocess.run(["powerprofilesctl", "set", name], capture_output=True, timeout=4).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def cmd_power():
    profiles, active = power_profiles()
    if not profiles:
        notify("ENERGÍA", "No está power-profiles-daemon")
        return 1
    alias = {"ahorro": "power-saver", "saver": "power-saver", "equilibrado": "balanced",
             "rendimiento": "performance", "max": "performance"}
    want = sys.argv[2].lower() if len(sys.argv) > 2 else ""
    want = alias.get(want, want)
    if not want:
        rows = [("\uf00c  " if p == active else "    ") + POWER_LABELS.get(p, p) for p in profiles]
        code, text = rofi(rows, "▸ ENERGÍA", "-no-custom", "-format", "i", width="30%")
        if code != 0 or text == "":
            return 0
        want = profiles[int(text)]
    if want not in profiles:
        sys.stderr.write(f"perfil no disponible: {want} (hay: {', '.join(profiles)})\n")
        return 2
    ok = set_power_profile(want)
    notify("PERFIL DE ENERGÍA", POWER_LABELS.get(want, want) if ok else "no se pudo cambiar")
    return 0 if ok else 1


# ── pantallas (xrandr) ─────────────────────────────────────────────────────
DISPLAY_CONFIRM_SECONDS = 15


def parse_xrandr(text):
    """Salidas conectadas: [{name, internal, primary, active, modes[(w,h)], preferred(w,h)}]."""
    import re
    outputs, cur = [], None
    for line in text.splitlines():
        m = re.match(r"^(\S+) (connected|disconnected)( primary)?( (\d+)x(\d+)\+\d+\+\d+)?", line)
        if m:
            cur = None
            if m.group(2) == "connected":
                name = m.group(1)
                cur = {"name": name, "internal": name.lower().startswith(("edp", "lvds", "dsi")),
                       "primary": bool(m.group(3)), "active": bool(m.group(4)), "modes": [], "preferred": None}
                outputs.append(cur)
            continue
        m = re.match(r"^\s+(\d+)x(\d+)i?\s+(.*)$", line)
        if m and cur is not None:
            mode = (int(m.group(1)), int(m.group(2)))
            if mode not in cur["modes"]:
                cur["modes"].append(mode)
            if "+" in m.group(3) and cur["preferred"] is None:
                cur["preferred"] = mode
    for out in outputs:
        if out["preferred"] is None and out["modes"]:
            out["preferred"] = out["modes"][0]
    return outputs


def display_plan(outputs, preset):
    """Argumentos de xrandr para un preajuste, o None si no se puede (falta otra pantalla…)."""
    if not outputs:
        return None
    main = next((o for o in outputs if o["internal"]), outputs[0])
    others = [o for o in outputs if o is not main]
    ext = others[0] if others else None
    args = []

    def off(out):
        args.extend(["--output", out["name"], "--off"])

    if preset == "internal":
        args += ["--output", main["name"], "--auto", "--primary"]
        for o in others:
            off(o)
        return args
    if ext is None:
        return None
    if preset == "external":
        args += ["--output", ext["name"], "--auto", "--primary"]
        off(main)
    elif preset in ("right", "left", "above"):
        where = {"right": "--right-of", "left": "--left-of", "above": "--above"}[preset]
        args += ["--output", main["name"], "--auto", "--primary", "--output", ext["name"], "--auto", where, main["name"]]
    elif preset == "mirror":
        common = [m for m in main["modes"] if m in ext["modes"]]
        if common:
            w, h = max(common, key=lambda m: m[0] * m[1])
            args += ["--output", main["name"], "--mode", f"{w}x{h}", "--primary",
                     "--output", ext["name"], "--mode", f"{w}x{h}", "--same-as", main["name"]]
        elif main["preferred"]:
            w, h = main["preferred"]             # sin resolución común: la externa escala la del portátil
            args += ["--output", main["name"], "--auto", "--primary",
                     "--output", ext["name"], "--auto", "--same-as", main["name"], "--scale-from", f"{w}x{h}"]
        else:
            return None
    else:
        return None
    for o in others[1:]:
        off(o)
    return args


def apply_display(args):
    try:
        ok = subprocess.run(["xrandr", *args], capture_output=True, timeout=15).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    if ok:
        # La barra se recoloca; el fondo vivo y el botón del abanico se rehacen solos o aquí
        env = {k: v for k, v in os.environ.items() if k not in ("ALPHA_LAUNCHER_DAEMON", "GDK_BACKEND")}
        hud = CONFIG / "alpha-hud"
        for cmd in ([str(CONFIG / "polybar" / "launch.sh")], [str(hud / "scripts" / "wallpaper.sh")],
                    [sys.executable, os.path.abspath(__file__), "night", "apply"],
                    [str(Path.home() / ".local/bin/alpha-launcher"), "restart"]):
            try:
                subprocess.Popen(cmd, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
    return ok


def cmd_display():
    try:
        text = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=6).stdout
    except (OSError, subprocess.SubprocessError):
        text = ""
    outputs = parse_xrandr(text)
    if not outputs:
        notify("PANTALLAS", "xrandr no devuelve ninguna pantalla")
        return 1
    main = next((o for o in outputs if o["internal"]), outputs[0])
    others = [o for o in outputs if o is not main]
    direct = sys.argv[2].lower() if len(sys.argv) > 2 else ""
    presets = [("internal", "\uf109", f"Solo {'la del portátil' if main['internal'] else main['name']}")]
    if others:
        ext = others[0]["name"]
        presets += [("external", "\uf108", f"Solo la externa ({ext})"),
                    ("right", "\uf061", "Extender: externa a la derecha"),
                    ("left", "\uf060", "Extender: externa a la izquierda"),
                    ("above", "\uf062", "Extender: externa encima"),
                    ("mirror", "\uf24d", "Duplicar (misma imagen en las dos)")]
    if direct:
        preset = direct
    else:
        names = ", ".join(o["name"] + ("" if o["active"] else " (apagada)") for o in outputs)
        mesg = f"Conectadas: {esc(names)}" if others else \
            f"Solo está conectada {esc(main['name'])}. Enchufa un monitor o proyector y vuelve a abrir este menú."
        code, picked = rofi([f"{g}   {t}" for _k, g, t in presets], "▸ PANTALLAS", "-no-custom", "-format", "i",
                            mesg=mesg, width="40%")
        if code != 0 or picked == "":
            return 0
        preset = presets[int(picked)][0]
    plan = display_plan(outputs, preset)
    if plan is None:
        notify("PANTALLAS", "No hay otra pantalla conectada" if not others else f"Preajuste desconocido: {preset}")
        return 1
    if not apply_display(plan):
        notify("PANTALLAS", "xrandr rechazó la configuración")
        return 1
    if preset == "internal" or direct:
        return 0
    # Red de seguridad: si no se confirma (pantalla en negro, proyector que no
    # da imagen…), vuelve sola a «solo la del portátil».
    import time
    time.sleep(1.5)
    try:
        code, keep = rofi(["Conservar esta configuración", "Volver a solo el portátil"], "▸ ¿SE VE BIEN?",
                          "-no-custom", "-format", "i", width="36%",
                          mesg=f"Si no eliges nada, en {DISPLAY_CONFIRM_SECONDS} s vuelve a solo el portátil",
                          timeout=DISPLAY_CONFIRM_SECONDS)
    except subprocess.TimeoutExpired:
        code, keep = 1, ""
    if code != 0 or keep != "0":
        apply_display(display_plan(outputs, "internal"))
        notify("PANTALLAS", "Configuración revertida: solo el portátil")
    return 0


# ── luz nocturna (gamma con xrandr) y horario ──────────────────────────────
NIGHT_GAMMA = "1.0:0.86:0.68"
NIGHT_FILE = CACHE / "nightlight"                 # existe = encendida
NIGHT_CONF = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "alpha-hud" / "nightlight.conf"
NIGHT_PRESETS = (("19:00", "07:00"), ("20:00", "06:30"), ("21:00", "07:00"), ("22:00", "06:00"))


def night_on():
    return NIGHT_FILE.exists()


def night_apply(on):
    """Pone o quita el tono cálido en todas las pantallas (sin tocar el estado guardado)."""
    try:
        text = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=6).stdout
    except (OSError, subprocess.SubprocessError):
        return
    for line in text.splitlines():
        if " connected" in line:
            subprocess.run(["xrandr", "--output", line.split()[0], "--gamma", NIGHT_GAMMA if on else "1:1:1"],
                           check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def set_night(on):
    night_apply(on)
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        if on:
            NIGHT_FILE.write_text("on\n")
        else:
            NIGHT_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def _hhmm(text):
    """«19:30» o «1930» o «19» -> minutos desde medianoche, o None."""
    import re
    m = re.fullmatch(r"\s*(\d{1,2})(?:[:.h]?(\d{2}))?\s*", str(text))
    if not m:
        return None
    hours, minutes = int(m.group(1)), int(m.group(2) or 0)
    return hours * 60 + minutes if hours < 24 and minutes < 60 else None


def _fmt(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def night_schedule():
    """(inicio, fin) en minutos, o None si no hay horario."""
    try:
        start, end = NIGHT_CONF.read_text(encoding="utf-8").split()[:2]
    except (OSError, ValueError):
        return None
    a, b = _hhmm(start), _hhmm(end)
    return (a, b) if a is not None and b is not None and a != b else None


def set_night_schedule(start, end):
    """start/end en minutos; None, None quita el horario."""
    try:
        if start is None:
            NIGHT_CONF.unlink(missing_ok=True)
        else:
            NIGHT_CONF.parent.mkdir(parents=True, exist_ok=True)
            NIGHT_CONF.write_text(f"{_fmt(start)} {_fmt(end)}\n", encoding="utf-8")
    except OSError:
        pass


def night_wanted(schedule, now_minutes):
    start, end = schedule
    if start < end:
        return start <= now_minutes < end
    return now_minutes >= start or now_minutes < end      # cruza la medianoche


def night_status_text():
    sched = night_schedule()
    if sched:
        return f"{'cálida' if night_on() else 'apagada'} · {_fmt(sched[0])}–{_fmt(sched[1])}"
    return "cálida" if night_on() else "apagada"


def _now_minutes():
    import time
    t = time.localtime()
    return t.tm_hour * 60 + t.tm_min


def night_daemon():
    """Al entrar: repone el estado. Luego enciende y apaga al cruzar cada hora del horario.

    Solo actúa en los cruces, así que un cambio manual entre medias se respeta
    hasta el siguiente.
    """
    import time
    pidfile = RUNTIME / "night.pid"
    try:
        old = int(pidfile.read_text())
        if b"hudtool.py" in Path(f"/proc/{old}/cmdline").read_bytes():
            return 0
    except (OSError, ValueError):
        pass
    RUNTIME.mkdir(parents=True, exist_ok=True)
    pidfile.write_text(f"{os.getpid()}\n")
    sched = night_schedule()
    last = night_wanted(sched, _now_minutes()) if sched else None
    if sched:
        set_night(last)                          # al iniciar sesión manda el horario
    elif night_on():
        night_apply(True)                        # X arranca siempre con la gama normal
    try:
        while True:
            time.sleep(30)
            sched = night_schedule()
            if not sched:
                last = None
                continue
            wanted = night_wanted(sched, _now_minutes())
            if last is None:                     # el horario se acaba de activar
                last = wanted
                set_night(wanted)
            elif wanted != last:
                last = wanted
                set_night(wanted)
                notify("LUZ NOCTURNA", "encendida (horario)" if wanted else "apagada (horario)")
    finally:
        pidfile.unlink(missing_ok=True)


def cmd_night():
    action = sys.argv[2].lower() if len(sys.argv) > 2 else "menu"
    if action == "daemon":
        return night_daemon()
    if action == "status":
        print(night_status_text())
        return 0
    if action == "apply":                        # tras cambiar de pantallas
        night_apply(night_on())
        return 0
    if action in ("on", "off", "toggle"):
        set_night(action == "on" or (action == "toggle" and not night_on()))
        return 0
    sched = night_schedule()
    rows = ["\uf186   Apagar ahora" if night_on() else "\uf186   Encender ahora"]
    for a, b in NIGHT_PRESETS:
        mark = "\uf00c" if sched == (_hhmm(a), _hhmm(b)) else " "
        rows.append(f"\uf017   Horario {a} – {b}   {mark}")
    rows.append("\uf00d   Sin horario" + ("" if sched else "   \uf00c"))
    current = f"Horario actual: {_fmt(sched[0])} – {_fmt(sched[1])}" if sched else "Sin horario"
    code, text = rofi(rows, "▸ LUZ NOCTURNA", mesg=f"{current} · para otro, escribe  21:30-06:45  y pulsa Intro",
                      width="38%")
    if code != 0 or not text.strip():
        return 0
    if text in rows:
        index = rows.index(text)
        if index == 0:
            set_night(not night_on())
            return 0
        if index == len(rows) - 1:
            set_night_schedule(None, None)
            notify("LUZ NOCTURNA", "Horario quitado")
            return 0
        a, b = (_hhmm(v) for v in NIGHT_PRESETS[index - 1])
    else:
        parts = text.replace("–", "-").replace(" a ", "-").split("-")
        a, b = (_hhmm(parts[0]), _hhmm(parts[1])) if len(parts) == 2 else (None, None)
        if a is None or b is None or a == b:
            notify("LUZ NOCTURNA", f"No entiendo «{text.strip()}». Ejemplo: 21:30-06:45")
            return 1
    set_night_schedule(a, b)
    set_night(night_wanted((a, b), _now_minutes()))
    notify("LUZ NOCTURNA", f"Horario {_fmt(a)} – {_fmt(b)}")
    return 0


COMMANDS = {"night": cmd_night, "audio": cmd_audio, "power": cmd_power, "display": cmd_display,
            "calc": cmd_calc, "emoji": cmd_emoji, "wifi": cmd_wifi, "clip": cmd_clip,
            "clip-daemon": cmd_clip_daemon, "clip-clear": cmd_clip_clear}

if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    if name not in COMMANDS:
        sys.stderr.write("uso: hudtool.py calc | emoji | wifi | clip | clip-daemon | clip-clear | audio | display | power | night\n")
        sys.exit(2)
    try:
        sys.exit(COMMANDS[name]())
    except KeyboardInterrupt:
        pass
