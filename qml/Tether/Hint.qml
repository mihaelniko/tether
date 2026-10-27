import QtQuick

// Put inside any control (also inside a Row or Column: it takes no space): after the pointer
// rests on the control, a tooltip explains it (title, text, shortcut). A press hides it at once.
// The handlers sit on the parent, so this item itself stays invisible.
Item {
    id: hint
    property string title: ""
    property string text: ""
    property string shortcut: ""
    property bool active: true
    property int delay: 550
    visible: false
    readonly property Item target: parent
    readonly property bool live: active && target && target.visible

    HoverHandler {
        id: hov
        parent: hint.target
        enabled: hint.live
        onHoveredChanged: {
            if (hovered && (hint.title || hint.text)) {
                if (Tips.warm()) hint.show()
                else timer.restart()
            } else {
                timer.stop()
                Tips.hide(hint.target)
            }
        }
    }
    PointHandler {
        parent: hint.target
        enabled: hint.live
        acceptedButtons: Qt.AllButtons
        onActiveChanged: if (active) { timer.stop(); Tips.hide(hint.target, true) }
    }
    Timer {
        id: timer
        interval: hint.delay
        onTriggered: if (hov.hovered) hint.show()
    }
    function show() { Tips.show(hint.target, hint.title, hint.text, hint.shortcut) }
    onTitleChanged: if (Tips.target === target) Tips.title = title
    onTextChanged: if (Tips.target === target) Tips.text = text
    Component.onDestruction: Tips.hide(target, true)
}
