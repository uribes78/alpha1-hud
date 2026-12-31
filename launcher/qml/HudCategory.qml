import QtQuick

// Nodo de categoría del primer arco (círculo + glifo). El nombre de la
// categoría enfocada se muestra en la línea de estado de FanLauncher.qml.
Item {
    id: root
    property real cx: 0
    property real cy: 0
    property string label: ""
    property string glyph: ""
    property bool active: false
    property bool focused: false
    property bool enabledHit: false
    property real reveal: 0
    property string fontFamily: "JetBrainsMono Nerd Font"
    property color cyan: "#52e3ff"
    property color ice: "#e8f7ff"
    signal activated()
    signal hovered()

    width: 120
    height: 64
    x: cx - width / 2
    y: cy - 21 // el centro del círculo queda en (cx, cy)
    opacity: Math.max(0, Math.min(1, reveal * 2.4))
    scale: 0.4 + 0.6 * Math.min(1, reveal)
    visible: reveal > 0.001

    // Zona sensible algo mayor que el disco (46x46)
    MouseArea {
        x: (root.width - 46) / 2
        y: -3
        width: 46
        height: 46
        enabled: root.enabledHit
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onEntered: root.hovered()
        onClicked: root.activated()
    }

    // Halo
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        y: -1
        width: 46
        height: 46
        radius: 23
        color: root.active ? "#3852e3ff" : (root.focused ? "#2452e3ff" : "#00000000")
        Behavior on color { ColorAnimation { duration: 140 } }
    }
    // Disco
    Rectangle {
        id: disc
        anchors.horizontalCenter: parent.horizontalCenter
        y: 1
        width: 40
        height: 40
        radius: 20
        color: root.active ? root.cyan : (root.focused ? "#ff12242f" : "#f20b141b")
        border.width: root.active ? 1.8 : 1.3
        border.color: root.active ? root.ice : (root.focused ? root.cyan : "#992b93ad")
        Behavior on color { ColorAnimation { duration: 140 } }
        Behavior on border.color { ColorAnimation { duration: 140 } }
    }
    // Glifo
    Text {
        anchors.centerIn: disc
        text: root.glyph
        color: root.active ? "#070d12" : (root.focused ? root.ice : root.cyan)
        font.family: root.fontFamily
        font.pixelSize: 17
        Behavior on color { ColorAnimation { duration: 140 } }
    }
}
