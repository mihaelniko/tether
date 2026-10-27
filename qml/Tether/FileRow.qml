import QtQuick

// One file or folder. Clicks select (Ctrl adds, Shift extends), double-click opens,
// right-click opens the context menu.
Rectangle {
    id: row
    required property int index
    required property string name
    required property string kind
    required property string icon
    required property string sizeText
    required property string dateText
    required property bool isDir
    required property bool isLink
    required property bool selected
    required property string location
    required property bool unreadable
    required property bool hidden
    property real sizeCol: 96
    property real dateCol: 150
    signal menuRequested(int index, real x, real y)

    height: location.length ? 54 : Theme.rowHeight
    radius: Theme.radiusS
    color: selected ? (ma.containsMouse ? Theme.selectionStrong : Theme.selection) : ma.containsMouse ? Theme.hover : "transparent"
    Behavior on color { ColorAnimation { duration: 90 } }

    KindBadge {
        id: badge
        x: 10
        anchors.verticalCenter: parent.verticalCenter
        kind: row.kind
        icon: row.icon
        dim: row.hidden || row.unreadable
        Icon {
            visible: row.isLink
            anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.margins: -3
            name: "arrow-up-right"; weight: "bold"; size: 12
            color: Theme.accent
        }
    }
    Column {
        anchors.left: badge.right
        anchors.leftMargin: 12
        anchors.right: sizeT.left
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        Txt {
            width: parent.width
            text: row.name
            elide: Text.ElideMiddle
            font.weight: row.isDir ? Font.Medium : Font.Normal
            color: row.unreadable || row.hidden ? Theme.text3 : Theme.text
        }
        Txt {
            visible: row.location.length > 0
            width: parent.width
            text: row.location
            elide: Text.ElideLeft
            font.pixelSize: Theme.fontCaption
            color: Theme.text3
        }
    }
    Txt {
        id: sizeT
        anchors.right: dateT.left
        anchors.verticalCenter: parent.verticalCenter
        width: row.sizeCol
        horizontalAlignment: Text.AlignRight
        text: row.isDir ? "—" : row.sizeText
        font.pixelSize: Theme.fontSmall
        font.features: { "tnum": 1 }
        color: row.isDir ? Theme.text4 : Theme.text2
    }
    Txt {
        id: dateT
        anchors.right: parent.right
        anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        width: row.dateCol
        horizontalAlignment: Text.AlignRight
        text: row.dateText
        font.pixelSize: Theme.fontSmall
        font.features: { "tnum": 1 }
        color: Theme.text3
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onPressed: function(mouse) {
            row.ListView.view.forceActiveFocus()
            if (mouse.button === Qt.RightButton) {
                if (!row.selected) App.select(row.index, false, false)
                var p = mapToItem(null, mouse.x, mouse.y)
                row.menuRequested(row.index, p.x, p.y)
                return
            }
            App.select(row.index, mouse.modifiers & Qt.ControlModifier, mouse.modifiers & Qt.ShiftModifier)
        }
        onDoubleClicked: function(mouse) { if (mouse.button === Qt.LeftButton) App.activate(row.index) }
    }
}
