pragma Singleton
import QtQuick

// State of the one tooltip in the window; Hint fills it, TipLayer draws it.
QtObject {
    property Item target: null
    property string title: ""
    property string text: ""
    property string shortcut: ""
    property bool shown: false
    property real lastHide: 0

    // after one tip was shown, the next appears without delay for a moment
    function warm() { return shown || (Date.now() - lastHide < 700) }
    function show(t, ti, tx, sc) { target = t; title = ti; text = tx; shortcut = sc; shown = true }
    function hide(t, now) {
        if (target === t || t === undefined) {
            if (shown && !now) lastHide = Date.now()
            if (now) lastHide = 0
            shown = false
            target = null
        }
    }
}
