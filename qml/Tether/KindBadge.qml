import QtQuick

// The coloured tile with a file kind's icon, used in rows and in the preview header.
Rectangle {
    id: root
    property string kind: "file"
    property string icon: "file"
    property real size: 30
    property bool dim: false
    width: size
    height: size
    radius: size * 0.28
    color: Theme.alpha(Theme.kindColor(kind), dim ? 0.07 : 0.14)
    Icon {
        anchors.centerIn: parent
        name: root.icon
        weight: root.kind === "folder" ? "fill" : "regular"
        size: Math.round(root.size * 0.56)
        color: root.dim ? Theme.text4 : Theme.kindColor(root.kind)
    }
}
