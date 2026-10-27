import QtQuick

// A round icon button with a hover circle and a tooltip.
Item {
    id: root
    property string icon: "circle"
    property string iconWeight: "regular"
    property real size: 34
    property real iconSize: Math.round(size * 0.52)
    property bool active: false
    property bool enabled: true
    property color color: active ? Theme.accent : (mouse.containsMouse ? Theme.text : Theme.text2)
    property string tip: ""
    property string tipText: ""
    property string shortcut: ""
    property string badge: ""
    readonly property bool hovered: mouse.containsMouse
    signal clicked()
    width: size
    height: size
    opacity: enabled ? 1 : 0.32

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: mouse.pressed ? Theme.press : mouse.containsMouse ? Theme.hover : root.active ? Theme.alpha(Theme.accent, 0.12) : "transparent"
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }
    Icon {
        anchors.centerIn: parent
        name: root.icon
        weight: root.iconWeight
        size: root.iconSize
        color: root.color
        scale: mouse.pressed ? 0.88 : 1
        Behavior on scale { NumberAnimation { duration: Theme.fast } }
    }
    Rectangle {
        visible: root.badge.length > 0
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.rightMargin: -2
        height: 16
        width: Math.max(16, bt.implicitWidth + 8)
        radius: 8
        color: Theme.accent
        Txt { id: bt; anchors.centerIn: parent; text: root.badge; font.pixelSize: 10; font.weight: Font.Bold; color: Theme.accentInk }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        enabled: root.enabled
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
    Hint { title: root.tip; text: root.tipText; shortcut: root.shortcut }
}
