import QtQuick

// Botón circular flotante "GRID" con halos y retícula (ALPHA-1 HUD).
Item {
    id: root
    property real diameter: 56
    property bool opened: false
    property bool hovered: false
    property color cyan: "#52e3ff"
    property color ice: "#e8f7ff"
    property string fontFamily: "JetBrainsMono Nerd Font"
    signal clicked()

    width: diameter
    height: diameter

    // Halos translúcidos (resplandor sin shaders)
    Rectangle {
        anchors.centerIn: parent
        width: root.diameter + 30; height: width; radius: width / 2
        color: "#1052e3ff"
        opacity: root.opened || root.hovered ? 1.0 : 0.72
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }
    Rectangle {
        anchors.centerIn: parent
        width: root.diameter + 14; height: width; radius: width / 2
        color: "#1f52e3ff"
        opacity: root.opened || root.hovered ? 1.0 : 0.55
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }

    // Disco principal
    Rectangle {
        anchors.fill: parent
        radius: diameter / 2
        color: root.hovered || root.opened ? "#f50f1d27" : "#f50b141b"
        border.width: 1.5
        border.color: root.hovered || root.opened ? root.ice : root.cyan
        Behavior on color { ColorAnimation { duration: 160 } }
        Behavior on border.color { ColorAnimation { duration: 160 } }
    }
    // Anillo interior fino
    Rectangle {
        anchors.centerIn: parent
        width: root.diameter - 10; height: width; radius: width / 2
        color: "transparent"
        border.width: 1
        border.color: "#402b93ad"
    }

    // Icono: rejilla (cerrado) / aspa (abierto), rota al abrir
    Text {
        anchors.centerIn: parent
        text: root.opened ? "\uf00d" : "\uf00a"
        color: root.hovered || root.opened ? root.ice : root.cyan
        font.family: root.fontFamily
        font.pixelSize: 21
        rotation: root.opened ? 90 : 0
        Behavior on rotation { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onEntered: root.hovered = true
        onExited: root.hovered = false
        onClicked: root.clicked()
    }
}
