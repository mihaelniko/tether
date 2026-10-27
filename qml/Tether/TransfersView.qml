import QtQuick

// Fetches, newest first, with progress, speed, time left and a stop button.
Item {
    id: root

    Item {
        id: head
        width: parent.width
        height: 44
        Txt {
            x: 16
            anchors.verticalCenter: parent.verticalCenter
            text: App.activeTransfers > 0 ? App.activeTransfers + " running" : App.transferCount > 0 ? "All done" : ""
            font.pixelSize: Theme.fontCaption
            color: Theme.text3
        }
        PillButton {
            anchors.right: parent.right
            anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            visible: App.transferCount > App.activeTransfers
            height: 28
            style: "ghost"
            text: "Clear finished"
            fontSize: Theme.fontCaption
            tip: "Remove finished items from this list"
            tipText: "The files stay where they were saved."
            onClicked: App.clearFinished()
        }
    }

    ListView {
        id: list
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        spacing: 8
        model: App.transfers
        boundsBehavior: Flickable.StopAtBounds
        ThinScrollBar.vertical: ThinScrollBar {}
        delegate: Rectangle {
            id: card
            required property int jobId
            required property string title
            required property string icon
            required property string state
            required property real progress
            required property string detail
            required property string dest
            required property string kind
            readonly property bool live: state === "queued" || state === "scanning" || state === "running"
            readonly property color tone: state === "done" ? Theme.ok : state === "failed" ? Theme.danger : state === "cancelled" ? Theme.text3 : Theme.accent
            x: 12
            width: list.width - 24
            height: cc.implicitHeight + 24
            radius: Theme.radiusM
            color: Theme.bg2
            border.color: Theme.stroke
            Column {
                id: cc
                x: 12; y: 12
                width: parent.width - 24
                spacing: 9
                Row {
                    width: parent.width
                    spacing: 10
                    Rectangle {
                        width: 30; height: 30; radius: 8
                        color: Theme.alpha(card.tone, 0.14)
                        Icon {
                            anchors.centerIn: parent
                            name: card.state === "done" ? "check" : card.state === "failed" ? "warning" : card.state === "cancelled" ? "x" : card.icon
                            weight: card.state === "done" ? "bold" : "regular"
                            size: 16
                            color: card.tone
                        }
                    }
                    Column {
                        width: parent.width - 40 - (actions.width + 6)
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 1
                        Txt { width: parent.width; text: card.title; font.pixelSize: Theme.fontSmall; font.weight: Font.DemiBold; elide: Text.ElideMiddle }
                        Txt {
                            width: parent.width
                            text: card.kind === "open" ? (card.live ? "Opening on this computer" : "Opened from the cache") : "to " + card.dest
                            font.pixelSize: Theme.fontTiny
                            color: Theme.text3
                            elide: Text.ElideMiddle
                        }
                    }
                    Row {
                        id: actions
                        anchors.verticalCenter: parent.verticalCenter
                        IconButton {
                            visible: card.live
                            size: 28
                            icon: "x"
                            tip: "Stop"
                            tipText: "Files already copied are kept; the one in progress is removed."
                            onClicked: App.cancelTransfer(card.jobId)
                        }
                        IconButton {
                            visible: !card.live && card.kind === "fetch" && card.state !== "cancelled"
                            size: 28
                            icon: "folder-open"
                            tip: "Show in folder"
                            onClicked: App.showTransfer(card.jobId)
                        }
                    }
                }
                Rectangle {
                    visible: card.live
                    width: parent.width
                    height: 4
                    radius: 2
                    color: Theme.bg4
                    Rectangle {
                        width: parent.width * card.progress
                        height: parent.height
                        radius: 2
                        color: Theme.accent
                        Behavior on width { NumberAnimation { duration: 200 } }
                    }
                    // indeterminate shimmer while counting files
                    Rectangle {
                        visible: card.state === "scanning" || card.state === "queued"
                        width: parent.width * 0.25
                        height: parent.height
                        radius: 2
                        color: Theme.alpha(Theme.accent, 0.6)
                        NumberAnimation on x { from: 0; to: card.width * 0.75 - 24; duration: 900; loops: Animation.Infinite; easing.type: Easing.InOutSine; running: card.state === "scanning" || card.state === "queued" }
                    }
                }
                Txt {
                    width: parent.width
                    text: card.detail
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    font.pixelSize: Theme.fontCaption
                    font.features: { "tnum": 1 }
                    color: card.state === "failed" ? Theme.danger : Theme.text2
                }
            }
        }
    }

    Column {
        anchors.centerIn: parent
        visible: App.transferCount === 0
        spacing: 10
        width: parent.width - 48
        Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "tray-arrow-down"; size: 40; color: Theme.text4 }
        Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Nothing fetched yet"; font.weight: Font.DemiBold; color: Theme.text2 }
        Txt {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: "Select files or folders and press Fetch (Ctrl+S). They are copied to " + App.destinationDisplay + "."
            font.pixelSize: Theme.fontCaption
            color: Theme.text3
        }
    }
}
