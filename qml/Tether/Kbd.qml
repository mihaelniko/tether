import QtQuick

// A key cap, for shortcuts in tooltips and empty states.
Rectangle {
    property string key: ""
    width: kt.implicitWidth + 10
    height: 18
    radius: 4
    color: Theme.bg4
    border.color: Theme.strokeStrong
    Txt {
        id: kt
        anchors.centerIn: parent
        text: parent.key
        font.pixelSize: Theme.fontTiny
        font.weight: Font.DemiBold
        color: Theme.text2
    }
}
