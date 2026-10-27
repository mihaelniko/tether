import QtQuick
import "Icons.js" as Icons

// A Phosphor icon. weight: "regular" | "fill" | "bold"
Text {
    property string name: "question"
    property string weight: "regular"
    property real size: 20
    width: size
    height: size
    text: Icons.glyph(name, weight)
    font.family: weight === "fill" ? "Phosphor-Fill" : weight === "bold" ? "Phosphor-Bold" : "Phosphor"
    font.pixelSize: size
    color: Theme.text
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
}
