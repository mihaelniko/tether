import QtQuick

// Back / forward / up, the path as clickable crumbs (click the empty end to type a path),
// search, and view toggles.
Item {
    id: root
    height: 52
    property alias searchField: search
    signal pathEditRequested()
    function editPath() { pathEdit.text = App.path; pathEdit.visible = true; pathEdit.input.forceActiveFocus(); pathEdit.input.selectAll() }

    Row {
        id: nav
        x: 8
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        IconButton { icon: "arrow-left"; enabled: App.canBack; tip: "Back"; tipText: "The folder you were in before."; shortcut: "Alt+←"; onClicked: App.back() }
        IconButton { icon: "arrow-right"; enabled: App.canForward; tip: "Forward"; shortcut: "Alt+→"; onClicked: App.forward() }
        IconButton { icon: "arrow-up"; enabled: App.canUp; tip: "Up one level"; tipText: "The folder that contains this one."; shortcut: "Alt+↑"; onClicked: App.up() }
        IconButton { icon: "arrow-clockwise"; enabled: App.deviceState === "device"; tip: "Reload"; tipText: "Read this folder from the phone again."; shortcut: "F5"; onClicked: App.refresh() }
    }

    // crumbs
    Rectangle {
        id: crumbBox
        anchors.left: nav.right
        anchors.leftMargin: 10
        anchors.right: search.left
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        height: 36
        radius: Theme.radiusS
        color: crumbHover.hovered && !pathEdit.visible ? Theme.bg2 : "transparent"
        clip: true
        HoverHandler { id: crumbHover }
        Flickable {
            id: crumbFlick
            visible: !pathEdit.visible
            anchors.fill: parent
            anchors.leftMargin: 4
            contentWidth: crumbRow.width + 8
            interactive: contentWidth > width
            boundsBehavior: Flickable.StopAtBounds
            // the deepest folder is what matters: keep the end in view
            function toEnd() { contentX = Math.max(0, contentWidth - width) }
            onContentWidthChanged: toEnd()
            onWidthChanged: toEnd()
            // clicking the free space at the end turns the crumbs into a text field
            MouseArea {
                width: Math.max(crumbFlick.width, crumbFlick.contentWidth)
                height: parent.height
                cursorShape: Qt.IBeamCursor
                onClicked: root.editPath()
                Hint { title: "Type a path"; text: "Click here to type where to go, for example DCIM/Camera or /sdcard/Download."; shortcut: "Ctrl+L" }
            }
            Row {
                id: crumbRow
                height: parent.height
                Repeater {
                    model: App.crumbs
                    delegate: Row {
                        required property var modelData
                        required property int index
                        height: crumbRow.height
                        Icon {
                            visible: index > 0
                            name: "caret-right"
                            size: 13
                            color: Theme.text4
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        Rectangle {
                            readonly property bool last: index === App.crumbs.length - 1
                            // deeper down, the first crumb shrinks to its icon
                            readonly property bool iconOnly: index === 0 && !last
                            height: 28
                            width: iconOnly ? 30 : cl.implicitWidth + (index === 0 ? 34 : 16)
                            radius: Theme.radiusS
                            anchors.verticalCenter: parent.verticalCenter
                            color: cm.containsMouse ? Theme.hover : "transparent"
                            Icon {
                                visible: index === 0
                                x: 8
                                anchors.verticalCenter: parent.verticalCenter
                                name: modelData.name === "Device" ? "tree-structure" : "device-mobile"
                                size: 15
                                color: Theme.text3
                            }
                            Hint { active: parent.iconOnly; title: modelData.name; text: "Go back to the top of " + (modelData.name === "Device" ? "the phone's file system." : "the phone's storage.") }
                            Txt {
                                id: cl
                                visible: !parent.iconOnly
                                x: index === 0 ? 27 : 8
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData.name
                                font.pixelSize: parent.last ? Theme.fontBody : Theme.fontSmall
                                font.weight: parent.last ? Font.DemiBold : Font.Normal
                                color: parent.last ? Theme.text : Theme.text2
                            }
                            MouseArea { id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: App.openPath(modelData.path) }
                        }
                    }
                }
            }
        }
        Field {
            id: pathEdit
            visible: false
            anchors.fill: parent
            anchors.margins: 1
            icon: "folder-open"
            mono: true
            placeholder: "A path on the phone, e.g. /sdcard/DCIM"
            onAccepted: { App.openPath(text); visible = false }
            onEscaped: visible = false
            input.onActiveFocusChanged: if (!input.activeFocus) visible = false
        }
    }

    Field {
        id: search
        anchors.right: tools.left
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        width: input.activeFocus || text.length ? Math.min(320, root.width * 0.38) : Math.min(230, root.width * 0.28)
        Behavior on width { NumberAnimation { duration: Theme.med; easing.type: Easing.OutCubic } }
        placeholder: App.inSearch ? "Search again" : "Filter this folder"
        suffix: text.length > 0 && !App.inSearch && input.activeFocus ? "↵ all subfolders" : ""
        onEdited: { if (!App.inSearch) App.setFilter(text) }
        onAccepted: App.search(text)
        onEscaped: { if (App.inSearch) App.cancelSearch(); text = ""; App.setFilter(""); input.focus = false }
        Hint {
            title: "Find files"
            text: "Typing filters this folder at once. Press Enter to search this folder and every folder inside it on the phone. * and ? work as wildcards (*.jpg)."
            shortcut: "Ctrl+F"
            delay: 900
        }
    }
    Row {
        id: tools
        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        IconButton {
            icon: App.showHidden ? "eye" : "eye-slash"
            active: App.showHidden
            tip: App.showHidden ? "Hide hidden files" : "Show hidden files"
            tipText: "Names starting with a dot are app data and thumbnails (.thumbnails, .nomedia). " + (App.hiddenCount > 0 ? App.hiddenCount + " hidden here." : "")
            shortcut: "Ctrl+H"
            onClicked: App.showHidden = !App.showHidden
        }
    }
}
