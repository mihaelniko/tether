import QtQuick

// Draws the tooltip described by Tips under (or above) its control, kept inside the window.
Item {
    id: layer
    anchors.fill: parent
    z: 1000

    Rectangle {
        id: card
        visible: opacity > 0
        opacity: Tips.shown && Tips.target ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.fast } }
        width: Math.min(300, Math.max(col.implicitWidth, 60) + 24)
        height: col.implicitHeight + 18
        radius: Theme.radiusM
        color: "#22252f"
        border.color: Theme.strokeStrong

        property rect tr: Qt.rect(0, 0, 0, 0)
        function place() {
            if (!Tips.target) return
            var p = Tips.target.mapToItem(layer, 0, 0)
            tr = Qt.rect(p.x, p.y, Tips.target.width, Tips.target.height)
        }
        x: Math.max(8, Math.min(layer.width - width - 8, tr.x + tr.width / 2 - width / 2))
        y: (tr.y + tr.height + 8 + height > layer.height - 8) ? tr.y - height - 8 : tr.y + tr.height + 8

        Connections {
            target: Tips
            function onShownChanged() { card.place() }
            function onTargetChanged() { card.place() }
        }

        Column {
            id: col
            x: 12
            y: 9
            width: card.width - 24
            spacing: 4
            Row {
                spacing: 8
                width: parent.width
                Txt {
                    id: tt
                    text: Tips.title
                    visible: text.length > 0
                    font.pixelSize: Theme.fontSmall
                    font.weight: Font.DemiBold
                    width: Math.min(implicitWidth, col.width - (kb.visible ? kb.width + 8 : 0))
                }
                Kbd { id: kb; key: Tips.shortcut; visible: Tips.shortcut.length > 0; anchors.verticalCenter: tt.verticalCenter }
            }
            Txt {
                text: Tips.text
                visible: text.length > 0
                width: Math.min(implicitWidth, 276)
                wrapMode: Text.Wrap
                elide: Text.ElideNone
                font.pixelSize: Theme.fontCaption
                color: Theme.text2
                lineHeight: 1.15
            }
        }
    }
}
