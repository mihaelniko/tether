import QtQuick

// Short messages at the bottom centre that fade after a few seconds.
Item {
    id: root
    anchors.fill: parent
    z: 900
    function show(msg, icon) { model.append({ msg: msg, ic: icon || "info" }); if (model.count > 3) model.remove(0) }
    ListModel { id: model }
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 76
        spacing: 8
        Repeater {
            model: model
            delegate: Rectangle {
                id: t
                required property string msg
                required property string ic
                required property int index
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(root.width - 80, tr.implicitWidth + 32)
                height: 40
                radius: 20
                color: "#262a35"
                border.color: Theme.strokeStrong
                opacity: 0
                Component.onCompleted: appear.start()
                NumberAnimation on opacity { id: appear; running: false; to: 1; duration: Theme.med }
                Row {
                    id: tr
                    anchors.centerIn: parent
                    spacing: 9
                    Icon { name: t.ic; size: 17; color: t.ic === "warning" ? Theme.warn : Theme.accent; anchors.verticalCenter: parent.verticalCenter }
                    Txt { text: t.msg; font.pixelSize: Theme.fontSmall; width: Math.min(implicitWidth, root.width - 140); anchors.verticalCenter: parent.verticalCenter }
                }
                Timer { interval: 4200; running: true; onTriggered: fade.start() }
                SequentialAnimation {
                    id: fade
                    NumberAnimation { target: t; property: "opacity"; to: 0; duration: Theme.slow }
                    ScriptAction { script: { for (var i = 0; i < model.count; i++) if (model.get(i).msg === t.msg) { model.remove(i); break } } }
                }
            }
        }
    }
}
