import QtQuick

// A centred icon, heading, explanation and optional numbered steps and button.
Item {
    id: root
    property string icon: "info"
    property color tone: Theme.text3
    property string title: ""
    property string text: ""
    property var steps: []
    property string action: ""
    property string actionIcon: ""
    property bool busy: false
    signal triggered()

    Column {
        anchors.centerIn: parent
        width: Math.min(parent.width - 48, 460)
        spacing: 14
        Item {
            width: 88; height: 88
            anchors.horizontalCenter: parent.horizontalCenter
            Rectangle {
                anchors.fill: parent
                radius: 26
                color: Theme.alpha(root.tone, 0.10)
                border.color: Theme.alpha(root.tone, 0.18)
            }
            Icon { anchors.centerIn: parent; name: root.icon; size: 42; color: root.tone; visible: !root.busy }
            Spinner { anchors.centerIn: parent; size: 38; visible: root.busy; color: root.tone }
        }
        Txt {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.title
            wrapMode: Text.Wrap
            font.pixelSize: Theme.fontH2
            font.weight: Font.DemiBold
        }
        Txt {
            visible: root.text.length > 0
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: root.text
            wrapMode: Text.Wrap
            color: Theme.text2
            font.pixelSize: Theme.fontSmall
            lineHeight: 1.2
        }
        Rectangle {
            visible: root.steps.length > 0
            width: parent.width
            height: stepCol.implicitHeight + 28
            radius: Theme.radiusM
            color: Theme.bg2
            border.color: Theme.stroke
            Column {
                id: stepCol
                x: 16; y: 14
                width: parent.width - 32
                spacing: 11
                Repeater {
                    model: root.steps
                    delegate: Row {
                        required property var modelData
                        required property int index
                        width: stepCol.width
                        spacing: 12
                        Rectangle {
                            width: 22; height: 22; radius: 11
                            color: Theme.alpha(Theme.accent, 0.14)
                            Txt { anchors.centerIn: parent; text: index + 1; font.pixelSize: Theme.fontCaption; font.weight: Font.Bold; color: Theme.accent }
                        }
                        Txt {
                            width: parent.width - 34
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData
                            textFormat: Text.StyledText
                            wrapMode: Text.Wrap
                            font.pixelSize: Theme.fontSmall
                            color: Theme.text2
                        }
                    }
                }
            }
        }
        PillButton {
            visible: root.action.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.action
            icon: root.actionIcon
            onClicked: root.triggered()
        }
    }
}
