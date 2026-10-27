import QtQuick

// A rounded text field with a leading icon, placeholder and a clear button.
Rectangle {
    id: root
    property alias text: input.text
    property alias input: input
    property string placeholder: ""
    property string icon: "magnifying-glass"
    property bool mono: false
    property string suffix: ""          // a quiet cue at the right end, e.g. what Enter does
    signal accepted()
    signal edited()
    signal escaped()
    implicitHeight: 34
    radius: height / 2
    color: input.activeFocus ? Theme.bg2 : (hov.hovered ? Theme.bg4 : Theme.bg3)
    border.color: input.activeFocus ? Theme.alpha(Theme.accent, 0.55) : Theme.stroke
    border.width: input.activeFocus ? 1.5 : 1
    Behavior on color { ColorAnimation { duration: Theme.fast } }

    HoverHandler { id: hov; cursorShape: Qt.IBeamCursor }
    TapHandler { onTapped: input.forceActiveFocus() }

    Icon {
        id: ic
        x: 11
        anchors.verticalCenter: parent.verticalCenter
        name: root.icon
        size: 16
        color: input.activeFocus ? Theme.accent : Theme.text3
    }
    TextInput {
        id: input
        anchors.left: ic.right
        anchors.leftMargin: 8
        anchors.right: sfx.visible ? sfx.left : clear.left
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        color: Theme.text
        font.family: root.mono ? Theme.mono : Theme.font
        font.pixelSize: Theme.fontSmall
        selectionColor: Theme.alpha(Theme.accent, 0.4)
        selectedTextColor: Theme.text
        selectByMouse: true
        clip: true
        onAccepted: root.accepted()
        onTextEdited: root.edited()
        Keys.onEscapePressed: root.escaped()
        Txt {
            anchors.verticalCenter: parent.verticalCenter
            text: root.placeholder
            color: Theme.text3
            font.pixelSize: Theme.fontSmall
            visible: !input.text.length
            width: parent.width
        }
    }
    Rectangle {
        id: sfx
        visible: root.suffix.length > 0
        anchors.right: clear.left
        anchors.rightMargin: 2
        anchors.verticalCenter: parent.verticalCenter
        height: 20
        width: sl.implicitWidth + 12
        radius: 10
        color: Theme.alpha(Theme.accent, 0.12)
        Txt { id: sl; anchors.centerIn: parent; text: root.suffix; font.pixelSize: Theme.fontTiny; font.weight: Font.DemiBold; color: Theme.accent }
    }
    IconButton {
        id: clear
        anchors.right: parent.right
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        size: 26
        icon: "x"
        visible: input.text.length > 0
        width: visible ? 26 : 0
        tip: "Clear"
        onClicked: { input.text = ""; root.edited(); root.escaped() }
    }
}
