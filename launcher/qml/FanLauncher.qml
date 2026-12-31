import QtQuick
import QtQuick.Window

// ═══════════════════════════════════════════════════════════════════════════
//  ALPHA-1 HUD · FanLauncher.qml
//  Botón flotante + panel HUD + abanico de categorías + segundo arco de apps.
//  Lo arranca alpha_launcher.py; los datos vienen de launcher/config.json
//  (context properties: AppConfig y Launcher).
//
//  Geometría:
//    · Cerrado, la ventana mide 112x112 y se coloca en la esquina del panel
//      (top-left) o centrada arriba (top-center). El botón está en (56, 56).
//    · Abierto, Python agranda la ventana a pantalla completa (modo overlay)
//      para poder detectar clics fuera del panel; QML coloca el panel en
//      (panelX, panelY) con tamaño (panelW, panelH). El botón conserva su
//      centro en pantalla: (panelX + 56, panelY + 56) o el centro superior.
//    · Categorías: arco de radio fanR a minAng…maxAng.
//    · Apps de la categoría activa: arco de radio appsR.
// ═══════════════════════════════════════════════════════════════════════════
Window {
    id: win
    visible: true
    width: 112
    height: 112
    color: "transparent"
    // Mismo texto que label-empty de Polybar: en un escritorio vacío la
    // barra muestra «▸ ALPHA-1 // GRID OS» en lugar del nombre técnico.
    title: "ALPHA-1 // GRID OS"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool

    // ── Geometría y modo overlay (los actualiza alpha_launcher.py) ─────────
    property bool overlay: false
    property real panelX: 0
    property real panelY: 0
    property real panelW: 430
    property real panelH: 424

    // ── Configuración (launcher/config.json) ──────────────────────────────
    readonly property var cfg: AppConfig
    readonly property var cats: (cfg && cfg.categories) ? cfg.categories : []
    readonly property string fontFamily: (cfg && cfg.font) ? cfg.font : "JetBrainsMono Nerd Font"
    readonly property bool centered: !!(cfg && cfg.anchor === "top-center")
    readonly property real fanR: (cfg && cfg.fan_radius) ? cfg.fan_radius : 148
    readonly property real appsR: (cfg && cfg.apps_radius) ? cfg.apps_radius : 252

    // ── Paleta ALPHA-1 ─────────────────────────────────────────────────────
    readonly property color cBg: "#070d12"
    readonly property color cPanel: "#0b141b"
    readonly property color cLine: "#1c3340"
    readonly property color cCyan: "#52e3ff"
    readonly property color cCyanDim: "#2b93ad"
    readonly property color cIce: "#e8f7ff"
    readonly property color cSteel: "#8fb3c4"
    readonly property color cDim: "#567383"

    // ── Estado ─────────────────────────────────────────────────────────────
    property bool opened: false
    property real openedAt: 0
    property real openProgress: 0
    property real appsProgress: 0
    property real spin: 0
    property int activeCat: -1
    property int focusCat: 0
    property int focusApp: 0
    property bool appsMode: false
    property string clockText: Qt.formatTime(new Date(), "hh:mm")

    // Centro del botón en coordenadas locales de la ventana
    readonly property real ox: overlay ? (panelX + (centered ? panelW / 2 : 56)) : 56
    readonly property real oy: overlay ? (panelY + 56) : 56
    readonly property real minAng: centered ? 14 : 8
    readonly property real maxAng: centered ? 166 : 90
    readonly property real baseAng: minAng
    readonly property real sweepAng: maxAng - minAng
    readonly property var activeCategory: (activeCat >= 0 && activeCat < cats.length) ? cats[activeCat] : null
    // Búsqueda: lo escrito sustituye a las apps del canal por los resultados
    property string query: ""
    property var results: []
    readonly property var activeApps: query.length > 0 ? results
                                                        : (activeCategory ? (activeCategory.apps || []) : [])

    // Cabecera / pie del panel
    readonly property real headX: centered ? panelX + 44 : panelX + 116
    readonly property real headY: panelY + 14
    readonly property real headW: centered ? (panelW / 2 - 44 - 28) : (panelW - 116 - 18)

    // ── Utilidades matemáticas ─────────────────────────────────────────────
    function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
    function easeOutBack(t) {
        var c1 = 1.35, c3 = c1 + 1;
        return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
    }
    function pad2(n) { return n < 10 ? "0" + n : "" + n; }

    // Categorías (primer arco)
    function catAngle(i) {
        if (cats.length <= 1) return (minAng + maxAng) / 2;
        return baseAng + sweepAng * i / (cats.length - 1);
    }
    function catReveal(i) { return clamp((openProgress - i * 0.055) / 0.60, 0, 1); }
    function catRadius(i) { return fanR * easeOutBack(catReveal(i)); }
    function catX(i) { var a = catAngle(i) * Math.PI / 180; return ox + catRadius(i) * Math.cos(a); }
    function catY(i) { var a = catAngle(i) * Math.PI / 180; return oy + catRadius(i) * Math.sin(a); }

    // Apps (segundo arco, abierto solo si hay categoría activa)
    function appAngle(j) {
        var m = activeApps.length;
        var c = (activeCat >= 0 && activeCat < cats.length) ? catAngle(activeCat) : (minAng + maxAng) / 2;
        if (m <= 1) return clamp(c, minAng, maxAng);
        var step = Math.min(15, 76 / (m - 1)); // hasta 76° de apertura total
        var span = step * (m - 1);
        var start = c - span / 2;
        if (start < minAng) start = minAng;
        if (start + span > maxAng) start = maxAng - span;
        return start + step * j;
    }
    function appReveal(j) { return clamp((appsProgress - j * 0.06) / 0.58, 0, 1); }
    function appRadius(j) { return appsR * easeOutBack(appReveal(j)); }
    function appX(j) { var a = appAngle(j) * Math.PI / 180; return ox + appRadius(j) * Math.cos(a); }
    function appY(j) { var a = appAngle(j) * Math.PI / 180; return oy + appRadius(j) * Math.sin(a); }

    function statusLine() {
        if (query.length > 0) {
            return "BUSCAR  \u25b8  " + query.toUpperCase() + "\u258f  \u00b7  " +
                   (activeApps.length > 0 ? pad2(focusApp + 1) + "/" + pad2(activeApps.length) : "SIN RESULTADOS");
        }
        if (appsMode && activeCategory) {
            return "CANAL " + pad2(activeCat + 1) + " \u00b7 " + activeCategory.label +
                   "  \u25b8  " + pad2(focusApp + 1) + "/" + pad2(activeApps.length) + " NODO";
        }
        if (cats.length === 0) return "SIN CANALES CONFIGURADOS";
        var fc = clamp(focusCat, 0, cats.length - 1);
        return "CANAL " + pad2(fc + 1) + "/" + pad2(cats.length) + " \u00b7 " + cats[fc].label + "  \u25b8  ABRIR";
    }

    // ── Transiciones de estado ─────────────────────────────────────────────
    function resetState() {
        appsAnim.stop();
        appsReveal.stop();
        appsProgress = 0;
        appsMode = false;
        activeCat = -1;
        focusCat = 0;
        focusApp = 0;
        query = "";
        results = [];
    }
    function setQuery(text) {
        if (text.length === 0) { backToCats(); return; }
        var wasSearching = query.length > 0;
        var found = [];
        try { found = JSON.parse(Launcher.search(text.substring(0, 24))); } catch (e) { found = []; }
        results = found;
        query = text.substring(0, 24);
        activeCat = -1;
        focusApp = 0;
        appsMode = true;
        if (!wasSearching) {
            appsAnim.stop();
            appsReveal.stop();
            appsProgress = 0;
            appsReveal.restart();
        }
    }
    function openFan() {
        if (opened) return;
        openedAt = Date.now();
        resetState();
        opened = true;
        Launcher.setExpanded(true);
        openProgress = 1;
        keyCatcher.forceActiveFocus();
        win.requestActivate();
    }
    function closeFan() {
        if (!opened) return;
        opened = false;
        appsAnim.stop();
        appsReveal.stop();
        appsProgress = 0;
        appsMode = false;
        activeCat = -1;
        openProgress = 0;
        collapseTimer.restart();
    }
    function toggle() { if (opened) closeFan(); else openFan(); }

    function selectCategory(i) {
        if (i < 0 || i >= cats.length) return;
        if (appsMode && activeCat === i && query.length === 0) { backToCats(); return; }
        query = "";
        results = [];
        activeCat = i;
        focusCat = i;
        focusApp = 0;
        appsMode = true;
        appsAnim.stop();
        appsReveal.stop();
        appsProgress = 0;
        appsReveal.restart();
    }
    function backToCats() {
        query = "";
        results = [];
        appsAnim.stop();
        appsReveal.stop();
        appsMode = false;
        activeCat = -1;
        appsProgress = 0;
        focusApp = 0;
    }
    function launchApp(j) {
        if (!appsMode || j < 0 || j >= activeApps.length) return;
        var app = activeApps[j];
        if (!app) return;
        if (app.desktop) Launcher.launch("desktop", app.desktop);
        else if (app.cmd) Launcher.launch("cmd", app.cmd);
        closeFan();
    }
    function launchFocused() { launchApp(focusApp); }

    function handleKey(ev) {
        if (!opened) return;
        var k = ev.key;
        // Escribir busca: letras siempre; cifras, espacio y signos solo si ya
        // hay texto (sueltos siguen eligiendo canal / abriendo).
        var mods = ev.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier);
        var ch = ev.text;
        if (!mods && ch.length === 1 &&
                (/^[a-zA-Z\u00c0-\u024f]$/.test(ch) || (query.length > 0 && /^[0-9 .+_-]$/.test(ch)))) {
            setQuery(query + ch);
            ev.accepted = true; return;
        }
        if (query.length > 0 && k === Qt.Key_Backspace) {
            setQuery(query.substring(0, query.length - 1));
            ev.accepted = true; return;
        }
        if (k === Qt.Key_Escape) {
            if (appsMode) backToCats(); else closeFan();
            ev.accepted = true; return;
        }
        if (k === Qt.Key_Backspace) {
            if (appsMode) backToCats();
            ev.accepted = true; return;
        }
        if (k === Qt.Key_Left) {
            if (appsMode && activeApps.length > 0) {
                focusApp = (focusApp - 1 + activeApps.length) % activeApps.length;
            } else if (!appsMode && cats.length > 0) {
                focusCat = (focusCat - 1 + cats.length) % cats.length;
            }
            ev.accepted = true; return;
        }
        if (k === Qt.Key_Right) {
            if (appsMode && activeApps.length > 0) {
                focusApp = (focusApp + 1) % activeApps.length;
            } else if (!appsMode && cats.length > 0) {
                focusCat = (focusCat + 1) % cats.length;
            }
            ev.accepted = true; return;
        }
        if (k === Qt.Key_Up) {
            if (appsMode) backToCats();
            ev.accepted = true; return;
        }
        if (k === Qt.Key_Down) {
            if (!appsMode) selectCategory(focusCat);
            ev.accepted = true; return;
        }
        if (k === Qt.Key_Return || k === Qt.Key_Enter || k === Qt.Key_Space) {
            if (appsMode) launchFocused(); else selectCategory(focusCat);
            ev.accepted = true; return;
        }
        if (k >= Qt.Key_1 && k <= Qt.Key_9) {
            var idx = k - Qt.Key_1;
            if (idx < cats.length) selectCategory(idx);
            ev.accepted = true; return;
        }
    }

    // ── Animaciones ────────────────────────────────────────────────────────
    Behavior on openProgress {
        NumberAnimation {
            duration: win.opened ? 660 : 380
            easing.type: win.opened ? Easing.OutCubic : Easing.InCubic
        }
    }
    NumberAnimation {
        id: appsAnim
        target: win; property: "appsProgress"
        from: 0; to: 1; duration: 500
        easing.type: Easing.OutCubic
    }
    Timer { id: appsReveal; interval: 24; onTriggered: appsAnim.restart() }
    Timer {
        id: collapseTimer; interval: 400
        onTriggered: if (!win.opened) Launcher.setExpanded(false)
    }
    NumberAnimation {
        target: win; property: "spin"
        from: 0; to: 360; duration: 18000; loops: Animation.Infinite
        running: win.opened || win.openProgress > 0.01
    }
    Timer {
        interval: 1000; running: true; repeat: true
        onTriggered: win.clockText = Qt.formatTime(new Date(), "hh:mm")
    }

    // ── Eventos de ventana ─────────────────────────────────────────────────
    onActiveChanged: {
        if (active) {
            keyCatcher.forceActiveFocus();
        } else if (opened && (Date.now() - openedAt) > 300) {
            // Cambio de foco (otra ventana, atajo de teclado): cerrar el abanico
            closeFan();
        }
    }
    onOpenedChanged: if (opened) keyCatcher.forceActiveFocus()

    Connections {
        target: Launcher
        function onToggleRequested() { win.toggle(); }
        function onOpenRequested() { win.openFan(); }
        function onCloseRequested() { win.closeFan(); }
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  Panel HUD de fondo (da contraste al abanico sobre cualquier wallpaper)
    // ═══════════════════════════════════════════════════════════════════════
    Rectangle {
        x: win.panelX
        y: win.panelY
        width: win.panelW
        height: win.panelH
        radius: 14
        color: "#e6070d12"
        border.width: 1
        border.color: "#a62b93ad"
        opacity: win.openProgress
        visible: opacity > 0.01
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  Capa HUD (Canvas): retícula, arcos guía, radios y esquinas
    // ═══════════════════════════════════════════════════════════════════════
    Canvas {
        id: hud
        anchors.fill: parent
        renderStrategy: Canvas.Immediate
        property real pOp: win.openProgress
        property real pAp: win.appsProgress
        property int pAc: win.activeCat
        property int pFc: win.focusCat
        property int pFa: win.focusApp
        property bool pMode: win.appsMode
        property real pSpin: win.spin
        property real pOx: win.ox
        property bool pOv: win.overlay
        onPOpChanged: requestPaint()
        onPApChanged: requestPaint()
        onPAcChanged: requestPaint()
        onPFcChanged: requestPaint()
        onPFaChanged: requestPaint()
        onPModeChanged: requestPaint()
        onPSpinChanged: requestPaint()
        onPOxChanged: requestPaint()
        onPOvChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()

        onPaint: {
            var ctx = getContext("2d");
            ctx.clearRect(0, 0, width, height);
            var ox = win.ox, oy = win.oy;
            var n = win.cats.length;
            var cyan = win.cCyan;
            var ice = win.cIce;
            var op = win.openProgress;

            // 1) Retícula de trazos alrededor del botón (gira lentamente)
            ctx.save();
            ctx.translate(ox, oy);
            ctx.rotate(win.spin * Math.PI / 180);
            ctx.strokeStyle = cyan;
            ctx.lineWidth = 1.2;
            ctx.globalAlpha = 0.30 + 0.45 * op;
            for (var t = 0; t < 48; t++) {
                var major = (t % 4 === 0);
                var ang = t * Math.PI / 24;
                var r0 = 44.5;
                var r1 = major ? 51.5 : 48.0;
                ctx.beginPath();
                ctx.moveTo(Math.cos(ang) * r0, Math.sin(ang) * r0);
                ctx.lineTo(Math.cos(ang) * r1, Math.sin(ang) * r1);
                ctx.stroke();
            }
            // Arcos de barrido exteriores
            ctx.lineWidth = 1.6;
            ctx.globalAlpha = 0.45 + 0.35 * op;
            ctx.beginPath();
            ctx.arc(0, 0, 54.5, -0.9, 0.35);
            ctx.stroke();
            ctx.beginPath();
            ctx.arc(0, 0, 54.5, Math.PI - 0.35, Math.PI + 0.9);
            ctx.stroke();
            ctx.restore();

            if (op < 0.01) return;

            // 2) Esquinas HUD del panel
            var m = 12, L = 16;
            var pl = win.panelX + m, pt = win.panelY + m;
            var pr = win.panelX + win.panelW - m, pb = win.panelY + win.panelH - m;
            ctx.save();
            ctx.strokeStyle = cyan;
            ctx.globalAlpha = 0.55 * Math.min(1, op * 1.4);
            ctx.lineWidth = 1.6;
            ctx.beginPath();
            ctx.moveTo(pl, pt + L); ctx.lineTo(pl, pt); ctx.lineTo(pl + L, pt);
            ctx.moveTo(pr - L, pt); ctx.lineTo(pr, pt); ctx.lineTo(pr, pt + L);
            ctx.moveTo(pr, pb - L); ctx.lineTo(pr, pb); ctx.lineTo(pr - L, pb);
            ctx.moveTo(pl + L, pb); ctx.lineTo(pl, pb); ctx.lineTo(pl, pb - L);
            ctx.stroke();
            ctx.restore();

            if (n === 0) return;

            // 3) Sector del abanico sobre el borde de la retícula
            var a0 = win.catAngle(0) * Math.PI / 180;
            var a1 = win.catAngle(n - 1) * Math.PI / 180;
            if (n === 1) { a0 = a0 - 0.2; a1 = a1 + 0.2; }

            ctx.save();
            ctx.strokeStyle = cyan;
            ctx.lineWidth = 1.4;
            ctx.globalAlpha = 0.55 * Math.min(1, op * 1.3);
            ctx.beginPath();
            ctx.arc(ox, oy, 54.5, a0, a1);
            ctx.stroke();

            // 4) Arco guía de categorías (punteado) a radio fanR
            ctx.lineWidth = 1;
            ctx.globalAlpha = 0.32 * Math.min(1, op * 1.4);
            ctx.setLineDash([2, 6]);
            ctx.beginPath();
            ctx.arc(ox, oy, win.fanR, a0, a1);
            ctx.stroke();
            ctx.setLineDash([]);

            // 5) Radios tenues y radios activos hacia cada categoría
            var k;
            for (k = 0; k < n; k++) {
                var ak = win.catAngle(k) * Math.PI / 180;
                ctx.strokeStyle = cyan;
                ctx.globalAlpha = 0.10 * op;
                ctx.lineWidth = 1;
                ctx.beginPath();
                ctx.moveTo(ox + Math.cos(ak) * 60, oy + Math.sin(ak) * 60);
                ctx.lineTo(ox + Math.cos(ak) * win.fanR, oy + Math.sin(ak) * win.fanR);
                ctx.stroke();
            }
            for (k = 0; k < n; k++) {
                var rev = win.catReveal(k);
                if (rev <= 0.02) continue;
                var ak2 = win.catAngle(k) * Math.PI / 180;
                var rk = Math.max(60, win.catRadius(k) - 24);
                var active = (k === win.activeCat) || (!win.appsMode && k === win.focusCat);
                ctx.strokeStyle = (k === win.focusCat && !win.appsMode) ? ice : cyan;
                ctx.globalAlpha = (active ? 0.85 : 0.30) * Math.min(1, rev * 1.5);
                ctx.lineWidth = active ? 1.8 : 1.1;
                ctx.beginPath();
                ctx.moveTo(ox + Math.cos(ak2) * 57, oy + Math.sin(ak2) * 57);
                ctx.lineTo(ox + Math.cos(ak2) * rk, oy + Math.sin(ak2) * rk);
                ctx.stroke();
            }

            // 6) Segundo arco: aplicaciones de la categoría activa
            if (win.appsMode && win.activeApps.length > 0) {
                var mm = win.activeApps.length;
                var b0 = win.appAngle(0) * Math.PI / 180;
                var b1 = win.appAngle(mm - 1) * Math.PI / 180;
                if (mm === 1) { b0 -= 0.2; b1 += 0.2; }
                ctx.strokeStyle = cyan;
                ctx.lineWidth = 1;
                ctx.globalAlpha = 0.34 * win.appsProgress;
                ctx.setLineDash([2, 5]);
                ctx.beginPath();
                ctx.arc(ox, oy, win.appsR, b0, b1);
                ctx.stroke();
                ctx.setLineDash([]);
                for (var j = 0; j < mm; j++) {
                    var arev = win.appReveal(j);
                    if (arev <= 0.02) continue;
                    var aj = win.appAngle(j) * Math.PI / 180;
                    var rj = Math.max(60, win.appRadius(j) - 24);
                    ctx.strokeStyle = (j === win.focusApp) ? ice : cyan;
                    ctx.globalAlpha = ((j === win.focusApp) ? 0.70 : 0.22) * Math.min(1, arev * 1.6);
                    ctx.lineWidth = (j === win.focusApp) ? 1.8 : 1.0;
                    ctx.beginPath();
                    ctx.moveTo(ox + Math.cos(aj) * 57, oy + Math.sin(aj) * 57);
                    ctx.lineTo(ox + Math.cos(aj) * rj, oy + Math.sin(aj) * rj);
                    ctx.stroke();
                }
            }
            ctx.restore();
        }
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  Captura de clics fuera del panel (modo overlay): cierra el abanico
    // ═══════════════════════════════════════════════════════════════════════
    MouseArea {
        id: backdrop
        anchors.fill: parent
        enabled: win.overlay && win.opened
        visible: enabled
        acceptedButtons: Qt.AllButtons
        hoverEnabled: false
        cursorShape: Qt.ArrowCursor
        onPressed: win.closeFan()
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  Cabecera y pie HUD
    // ═══════════════════════════════════════════════════════════════════════
    Text {
        x: win.headX
        y: win.headY
        width: win.headW
        horizontalAlignment: Text.AlignLeft
        elide: Text.ElideRight
        text: "ALPHA-1 <font color='#2b93ad'>//</font> APP GRID"
        color: win.cIce
        font.family: win.fontFamily
        font.pixelSize: 13
        font.weight: Font.Bold
        font.letterSpacing: 2.2
        opacity: win.openProgress
        visible: opacity > 0.01
    }
    Text {
        x: win.headX
        y: win.headY + 20
        width: win.headW
        horizontalAlignment: Text.AlignLeft
        elide: Text.ElideRight
        text: win.statusLine()
        color: win.cCyan
        font.family: win.fontFamily
        font.pixelSize: 9
        font.weight: Font.DemiBold
        font.letterSpacing: 1.3
        opacity: win.openProgress * 0.95
        visible: opacity > 0.01
    }
    // Info de esquina superior derecha: solo con anchor=top-center, donde la
    // mitad derecha del panel está libre (en top-left chocaría con el título).
    Text {
        x: win.panelX + win.panelW - 214
        y: win.headY + 1
        width: 200
        horizontalAlignment: Text.AlignRight
        text: (win.appsMode ? "MODO APPS" : "MODO GRID") + "  //  SECTOR 07  //  " + win.clockText
        color: win.cDim
        font.family: win.fontFamily
        font.pixelSize: 8
        font.letterSpacing: 1.1
        opacity: win.openProgress * 0.95
        visible: win.centered && opacity > 0.01
    }
    Rectangle {
        x: win.centered ? win.panelX + win.panelW / 2 - 22 : win.panelX + 116
        y: win.panelY + win.panelH - 36
        width: 44
        height: 1.5
        color: win.cCyanDim
        opacity: win.openProgress * 0.85
        visible: opacity > 0.01
    }
    Text {
        x: win.panelX
        y: win.panelY + win.panelH - 28
        width: win.panelW
        horizontalAlignment: Text.AlignHCenter
        text: win.appsMode
              ? (win.query.length > 0
                 ? "ENTER LANZAR  \u00b7  \u2190 \u2192 ELEGIR  \u00b7  \u232b BORRAR  \u00b7  ESC VOLVER"
                 : "ENTER LANZAR  \u00b7  \u2190 \u2192 NAVEGAR  \u00b7  \u2191 VOLVER  \u00b7  ESCRIBE: BUSCAR")
              : "ENTER ABRIR  \u00b7  \u2190 \u2192 NAVEGAR  \u00b7  ESCRIBE PARA BUSCAR  \u00b7  ESC CERRAR"
        color: win.cDim
        font.family: win.fontFamily
        font.pixelSize: 8
        font.letterSpacing: 1.1
        opacity: win.openProgress * 0.95
        visible: opacity > 0.01
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  Nodos: categorías, apps y botón
    // ═══════════════════════════════════════════════════════════════════════
    Repeater {
        model: win.cats
        delegate: HudCategory {
            cx: win.catX(index)
            cy: win.catY(index)
            label: modelData.label || ""
            glyph: modelData.glyph || "?"
            active: win.activeCat === index
            focused: win.focusCat === index
            enabledHit: win.opened && reveal > 0.55
            reveal: win.catReveal(index)
            fontFamily: win.fontFamily
            cyan: win.cCyan
            ice: win.cIce
            onHovered: {
                if (!win.appsMode) win.focusCat = index;
            }
            onActivated: win.selectCategory(index)
        }
    }

    Repeater {
        model: win.activeApps
        delegate: HudApp {
            cx: win.appX(index)
            cy: win.appY(index)
            label: modelData.label || ""
            glyph: modelData.glyph || "?"
            focused: win.appsMode && win.focusApp === index
            enabledHit: win.appsMode && reveal > 0.55
            reveal: win.appReveal(index)
            fontFamily: win.fontFamily
            cyan: win.cCyan
            ice: win.cIce
            steel: win.cSteel
            onHovered: if (win.appsMode) win.focusApp = index
            onActivated: win.launchApp(index)
        }
    }

    HudButton {
        x: win.ox - width / 2
        y: win.oy - height / 2
        opened: win.opened
        fontFamily: win.fontFamily
        onClicked: win.toggle()
    }

    // Captura de teclado (no intercepta el ratón)
    Item {
        id: keyCatcher
        anchors.fill: parent
        focus: true
        Keys.onPressed: function (event) { win.handleKey(event); }
    }
}
