import QtQuick

// Right-click menu for files, drawn in the window's own style. Closes on any click outside.
Item {
    id: root
    anchors.fill: parent
    visible: false
    z: 950
    property var items: []          // [{text, icon, shortcut, action}] or {separator:true}
    function popup(x, y, list) {
        items = list
        visible = true
        panel.x = Math.min(x, width - panel.width - 8)
        panel.y = Math.min(y, height - panel.height - 8)
    }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onPressed: root.visible = false }
    Rectangle {
        id: panel
        width: 236
        height: mc.implicitHeight + 12
        radius: Theme.radiusM
        color: "#20232c"
        border.color: Theme.strokeStrong
        Column {
            id: mc
            x: 6; y: 6
            width: parent.width - 12
            Repeater {
                model: root.items
                delegate: Item {
                    required property var modelData
                    width: mc.width
                    height: modelData.separator ? 9 : 34
                    Rectangle { visible: !!modelData.separator; anchors.centerIn: parent; width: parent.width - 12; height: 1; color: Theme.stroke }
                    Rectangle {
                        visible: !modelData.separator
                        anchors.fill: parent
                        radius: Theme.radiusS
                        color: im.containsMouse ? Theme.hover : "transparent"
                        Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon || "circle"; size: 16; color: Theme.text2 }
                        Txt { x: 36; anchors.verticalCenter: parent.verticalCenter; text: modelData.text || ""; font.pixelSize: Theme.fontSmall }
                        Txt { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: modelData.shortcut || ""; font.pixelSize: Theme.fontTiny; color: Theme.text3 }
                        MouseArea { id: im; anchors.fill: parent; hoverEnabled: true; onClicked: { root.visible = false; modelData.action() } }
                    }
                }
            }
        }
    }
}
