import QtQuick

// A labelled button. style: "primary" (accent fill), "secondary" (raised), "ghost" (text only).
Item {
    id: root
    property string text: ""
    property string icon: ""
    property string style: "secondary"
    property bool enabled: true
    property real progress: -1          // 0..1 draws a progress fill inside the button
    property string tip: ""
    property string tipText: ""
    property string shortcut: ""
    property int fontSize: Theme.fontSmall
    signal clicked()
    implicitWidth: row.implicitWidth + (text ? 30 : 20)
    implicitHeight: 34
    opacity: enabled ? 1 : 0.4

    readonly property color fill: style === "primary" ? Theme.accent : style === "secondary" ? Theme.bg3 : "transparent"
    readonly property color ink: style === "primary" ? Theme.accentInk : Theme.text

    Rectangle {
        id: bg
        anchors.fill: parent
        radius: height / 2
        color: root.fill
        border.color: root.style === "secondary" ? Theme.stroke : "transparent"
        clip: true
        Rectangle {
            visible: root.progress >= 0
            width: parent.width * Math.max(0, Math.min(1, root.progress))
            height: parent.height
            color: Qt.rgba(1, 1, 1, root.style === "primary" ? 0.22 : 0.07)
            Behavior on width { NumberAnimation { duration: Theme.med } }
        }
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: mouse.pressed ? Qt.rgba(0, 0, 0, 0.14) : mouse.containsMouse ? Qt.rgba(1, 1, 1, root.style === "primary" ? 0.12 : 0.05) : "transparent"
            Behavior on color { ColorAnimation { duration: Theme.fast } }
        }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7
        scale: mouse.pressed ? 0.97 : 1
        Icon {
            visible: root.icon.length > 0
            name: root.icon
            weight: root.style === "primary" ? "bold" : "regular"
            size: 16
            color: root.ink
            anchors.verticalCenter: parent.verticalCenter
        }
        Txt {
            visible: root.text.length > 0
            text: root.text
            color: root.ink
            font.pixelSize: root.fontSize
            font.weight: Font.DemiBold
            anchors.verticalCenter: parent.verticalCenter
        }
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
