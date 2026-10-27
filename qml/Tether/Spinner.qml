import QtQuick

// An arc that turns, for waits of unknown length.
Item {
    id: root
    property real size: 22
    property color color: Theme.accent
    property real lineWidth: Math.max(2, size / 10)
    width: size
    height: size
    Canvas {
        id: c
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            ctx.lineWidth = root.lineWidth
            ctx.lineCap = "round"
            ctx.strokeStyle = Theme.alpha(root.color, 0.18)
            ctx.beginPath(); ctx.arc(width / 2, height / 2, width / 2 - root.lineWidth, 0, Math.PI * 2); ctx.stroke()
            ctx.strokeStyle = root.color
            ctx.beginPath(); ctx.arc(width / 2, height / 2, width / 2 - root.lineWidth, 0, Math.PI * 0.6); ctx.stroke()
        }
        RotationAnimator on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite; running: root.visible }
    }
}
