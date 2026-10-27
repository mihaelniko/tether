pragma Singleton
import QtQuick

// Design tokens. Every colour, size and duration in the window comes from here.
QtObject {
    // surfaces, darkest to lightest
    readonly property color bg0: "#08090c"        // window, gaps between panels
    readonly property color bg1: "#101217"        // panels
    readonly property color bg2: "#161920"        // raised: cards
    readonly property color bg3: "#1d2029"        // inputs, chips, menus
    readonly property color bg4: "#262a35"        // hover on bg3
    readonly property color hover: Qt.rgba(1, 1, 1, 0.05)
    readonly property color press: Qt.rgba(1, 1, 1, 0.10)
    readonly property color stroke: Qt.rgba(1, 1, 1, 0.07)
    readonly property color strokeStrong: Qt.rgba(1, 1, 1, 0.13)
    readonly property color scrim: Qt.rgba(0, 0, 0, 0.55)

    // text
    readonly property color text: "#f2f4f8"
    readonly property color text2: "#a8aebd"
    readonly property color text3: "#727889"
    readonly property color text4: "#4c5162"

    // accent: a cool cyan-teal, the colour of a live connection
    readonly property color accent: "#4fd6c4"
    readonly property color accent2: "#46a6ff"
    readonly property color accentInk: "#04211d"
    readonly property color selection: Qt.rgba(0.31, 0.84, 0.77, 0.14)
    readonly property color selectionStrong: Qt.rgba(0.31, 0.84, 0.77, 0.24)

    // meaning
    readonly property color ok: "#5ee08f"
    readonly property color warn: "#f5c451"
    readonly property color danger: "#ff6b6b"

    // file kinds
    function kindColor(kind) {
        switch (kind) {
        case "folder": return "#f2b35b"
        case "image": return "#c58bff"
        case "video": return "#ff6f91"
        case "audio": return "#5ee08f"
        case "text": return "#6fb4ff"
        case "pdf": return "#ff7a59"
        case "archive": return "#f5c451"
        case "apk": return "#7ddf64"
        case "document": return "#58a6ff"
        case "link": return "#4fd6c4"
        default: return "#9aa0b3"
        }
    }

    // type
    readonly property string font: "Inter Variable"
    readonly property string mono: "monospace"
    readonly property int fontH1: 24
    readonly property int fontH2: 19
    readonly property int fontH3: 16
    readonly property int fontBody: 14
    readonly property int fontSmall: 13
    readonly property int fontCaption: 12
    readonly property int fontTiny: 11

    // geometry
    readonly property int radiusXS: 4
    readonly property int radiusS: 7
    readonly property int radiusM: 10
    readonly property int radiusL: 14
    readonly property int gap: 8
    readonly property int rowHeight: 46

    // motion
    readonly property int fast: 120
    readonly property int med: 220
    readonly property int slow: 380

    function alpha(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
}
