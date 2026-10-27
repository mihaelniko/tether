import QtQuick

// The folder's contents (or search results) with a sortable header.
Item {
    id: root
    property alias view: list
    signal menuRequested(int index, real x, real y)
    readonly property real sizeCol: width > 720 ? 96 : 80
    readonly property real dateCol: width > 620 ? 150 : 0

    component SortHead: Item {
        id: sh
        property string key
        property string label
        property int align: Text.AlignLeft
        readonly property bool on: App.sortKey === key
        height: 30
        Row {
            anchors.verticalCenter: parent.verticalCenter
            anchors.right: sh.align === Text.AlignRight ? parent.right : undefined
            layoutDirection: sh.align === Text.AlignRight ? Qt.RightToLeft : Qt.LeftToRight
            spacing: 4
            Txt {
                text: sh.label
                font.pixelSize: Theme.fontCaption
                font.weight: Font.DemiBold
                color: sh.on ? Theme.text : hm.containsMouse ? Theme.text2 : Theme.text3
            }
            Icon {
                visible: sh.on
                name: App.sortAsc ? "caret-up" : "caret-down"
                weight: "bold"
                size: 11
                color: Theme.accent
                anchors.verticalCenter: parent.verticalCenter
            }
        }
        MouseArea { id: hm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: App.setSort(sh.key) }
        Hint { title: "Sort by " + sh.label.toLowerCase(); text: "Click again to reverse. Folders stay on top." }
    }

    Item {
        id: header
        width: parent.width
        height: 32
        SortHead { x: 52; width: 160; key: "name"; label: "Name" }
        SortHead { x: parent.width - 14 - root.dateCol - root.sizeCol; width: root.sizeCol; key: "size"; label: "Size"; align: Text.AlignRight }
        SortHead { visible: root.dateCol > 0; x: parent.width - 14 - root.dateCol; width: root.dateCol; key: "date"; label: "Modified"; align: Text.AlignRight }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.stroke }
    }

    ListView {
        id: list
        anchors.top: header.bottom
        anchors.topMargin: 4
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        model: App.folder
        spacing: 1
        boundsBehavior: Flickable.StopAtBounds
        reuseItems: true
        keyNavigationEnabled: false
        currentIndex: -1
        highlightFollowsCurrentItem: false
        ThinScrollBar.vertical: ThinScrollBar {}
        delegate: FileRow {
            width: list.width - 6
            sizeCol: root.sizeCol
            dateCol: root.dateCol
            onMenuRequested: function(i, x, y) { root.menuRequested(i, x, y) }
        }
        // click on empty space clears the selection
        MouseArea {
            z: -1
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onPressed: { list.forceActiveFocus(); App.clearSelection() }
        }

        function step(d, shift) {
            var cur = App.currentRow()
            var next = cur < 0 ? (d > 0 ? 0 : list.count - 1) : Math.max(0, Math.min(list.count - 1, cur + d))
            if (list.count === 0) return
            if (shift) {
                // extend from the anchor without moving it
                App.select(next, false, true)
            } else {
                App.select(next, false, false)
            }
            list.positionViewAtIndex(next, ListView.Contain)
        }
        Keys.onUpPressed: function(e) { step(-1, e.modifiers & Qt.ShiftModifier) }
        Keys.onDownPressed: function(e) { step(1, e.modifiers & Qt.ShiftModifier) }
        Keys.onPressed: function(e) {
            if (e.key === Qt.Key_PageDown) { step(Math.floor(list.height / Theme.rowHeight), false); e.accepted = true }
            else if (e.key === Qt.Key_PageUp) { step(-Math.floor(list.height / Theme.rowHeight), false); e.accepted = true }
            else if (e.key === Qt.Key_Home) { App.select(0, false, false); list.positionViewAtBeginning(); e.accepted = true }
            else if (e.key === Qt.Key_End) { App.select(list.count - 1, false, false); list.positionViewAtEnd(); e.accepted = true }
            else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) {
                var r = App.currentRow()
                if (r >= 0) App.activate(r)
                e.accepted = true
            } else if (e.key === Qt.Key_Backspace) { App.back(); e.accepted = true }
            else if (e.key === Qt.Key_Escape) { App.clearSelection(); e.accepted = true }
        }
        Connections {
            target: App
            function onNavChanged() { if (!App.loading) { var r = App.currentRow(); if (r >= 0) list.positionViewAtIndex(r, ListView.Center); else list.positionViewAtBeginning() } }
        }
    }
}
