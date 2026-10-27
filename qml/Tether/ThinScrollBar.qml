import QtQuick
import QtQuick.Controls.Basic

ScrollBar {
    id: bar
    policy: ScrollBar.AsNeeded
    minimumSize: 0.06
    contentItem: Rectangle {
        implicitWidth: bar.hovered || bar.pressed ? 8 : 5
        implicitHeight: implicitWidth
        radius: width / 2
        color: bar.pressed ? Theme.text3 : bar.hovered ? Theme.text4 : Qt.rgba(1, 1, 1, 0.13)
        opacity: bar.active || bar.hovered ? 1 : 0.0
        Behavior on opacity { NumberAnimation { duration: Theme.med } }
        Behavior on implicitWidth { NumberAnimation { duration: Theme.fast } }
    }
    background: Item {}
}
