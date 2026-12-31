import QtQuick

// Nodo de aplicación del segundo arco (círculo + glifo + etiqueta con fondo).
Item {
    id: root
    property real cx: 0
    property real cy: 0
    property string label: ""
    property string glyph: ""
    property bool focused: false
    property bool enabledHit: false
    property real reveal: 0
    property string fontFamily: "JetBrainsMono Nerd Font"
    property color cyan: "#52e3ff"
    property color ice: "#e8f7ff"
    property color steel: "#8fb3c4"
    signal activated()
    signal hovered()

    width: 112
    height: 68
    x: cx - width / 2
    y: cy - 21 // el centro del círculo queda en (cx, cy)
    opacity: Math.max(0, Math.min(1, reveal * 2.4))
    scale: 0.4 + 0.6 * Math.min(1, reveal)
    visible: reveal > 0.001

    // Zona sensible (46x46 sobre el disco)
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
        width: 48
        height: 48
        radius: 24
        color: root.focused ? "#3352e3ff" : "#00000000"
        Behavior on color { ColorAnimation { duration: 120 } }
    }
    // Disco
    Rectangle {
        id: disc
        anchors.horizontalCenter: parent.horizontalCenter
        y: 1
        width: 42
        height: 42
        radius: 21
        color: root.focused ? "#ff142a36" : "#f20b141b"
        border.width: root.focused ? 1.7 : 1.2
        border.color: root.focused ? root.ice : "#b32b93ad"
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }
    }
    // Glifo
    Text {
        anchors.centerIn: disc
        text: root.glyph
        color: root.focused ? root.ice : root.cyan
        font.family: root.fontFamily
        font.pixelSize: 16
        Behavior on color { ColorAnimation { duration: 120 } }
    }
    // Etiqueta con pastilla oscura para leerse sobre cualquier fondo
    Rectangle {
        id: pill
        anchors.horizontalCenter: parent.horizontalCenter
        y: 46
        width: labelText.implicitWidth + 12
        height: 17
        radius: 4
        color: root.focused ? "#f212242f" : "#e60b141b"
        border.width: 1
        border.color: root.focused ? root.cyan : "#662b93ad"
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }

        Text {
            id: labelText
            anchors.centerIn: parent
            text: root.label
            color: root.focused ? root.ice : root.steel
            font.family: root.fontFamily
            font.pixelSize: 8
            font.weight: Font.DemiBold
            font.letterSpacing: 0.4
        }
    }
}
