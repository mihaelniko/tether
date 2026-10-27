import QtQuick
import QtQuick.Window
import Tether

Window {
    id: win
    width: 1320
    height: 820
    minimumWidth: 900
    minimumHeight: 560
    visible: true
    title: App.deviceState === "device" ? App.folderTitle + " — " + App.deviceName + " — Tether" : "Tether"
    color: Theme.bg0

    property string rightTab: "details"

    // for the self-test: the window's picture, saved to `path`
    function shot(path) { contentItem.grabToImage(function(r) { r.saveToFile(path) }) }
    function demoTip() { Tips.show(fetchBtn, fetchBtn.tip, fetchBtn.tipText, fetchBtn.shortcut) }
    Rectangle { anchors.fill: parent; color: Theme.bg0; z: -1 }

    Connections {
        target: App
        function onToast(msg, icon) { toasts.show(msg, icon) }
    }

    Sidebar {
        id: sidebar
        x: 8; y: 8
        width: 252
        height: parent.height - 16
    }

    // middle: top bar, list, status bar
    Rectangle {
        id: middle
        anchors.left: sidebar.right
        anchors.leftMargin: 8
        anchors.right: right.left
        anchors.rightMargin: 8
        y: 8
        height: parent.height - 16
        radius: Theme.radiusL
        color: Theme.bg1

        TopBar {
            id: top
            width: parent.width
            enabled: App.deviceState === "device"
            opacity: enabled ? 1 : 0.5
        }
        Rectangle { id: topLine; anchors.top: top.bottom; width: parent.width; height: 1; color: Theme.stroke }

        // search banner
        Rectangle {
            id: banner
            anchors.top: topLine.bottom
            anchors.topMargin: visible ? 8 : 0
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width - 24
            height: visible ? 38 : 0
            visible: App.inSearch
            radius: Theme.radiusS
            color: Theme.alpha(Theme.accent, 0.08)
            border.color: Theme.alpha(Theme.accent, 0.2)
            Spinner { id: bs; x: 12; anchors.verticalCenter: parent.verticalCenter; size: 15; visible: App.searching }
            Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "magnifying-glass"; size: 15; color: Theme.accent; visible: !App.searching }
            Txt {
                x: 36
                width: parent.width - 36 - closeSearch.width - 16
                anchors.verticalCenter: parent.verticalCenter
                text: App.searchSummary
                font.pixelSize: Theme.fontSmall
                color: Theme.text2
            }
            PillButton {
                id: closeSearch
                anchors.right: parent.right; anchors.rightMargin: 4
                anchors.verticalCenter: parent.verticalCenter
                height: 30
                style: "ghost"
                icon: "x"
                text: App.searching ? "Stop" : "Close"
                fontSize: Theme.fontCaption
                tip: App.searching ? "Stop searching" : "Back to the folder"
                shortcut: "Esc"
                onClicked: { if (App.searching) App.cancelSearch(); else { App.cancelSearch(); top.searchField.text = "" } }
            }
        }

        FileList {
            id: files
            anchors.top: banner.bottom
            anchors.topMargin: 6
            anchors.bottom: status.top
            x: 10
            width: parent.width - 14
            visible: App.deviceState === "device"
            opacity: App.loading ? 0.45 : 1
            Behavior on opacity { NumberAnimation { duration: Theme.fast } }
            onMenuRequested: function(i, x, y) { win.fileMenu(i, x, y) }
        }
        Spinner {
            anchors.centerIn: files
            visible: App.loading && App.deviceState === "device"
            size: 30
        }
        DeviceStates {
            anchors.fill: files
            anchors.topMargin: App.deviceState === "device" ? 36 : 0
        }

        // status bar
        Item {
            id: status
            anchors.bottom: parent.bottom
            width: parent.width
            height: App.deviceState === "device" ? 56 : 0
            visible: height > 0
            Rectangle { width: parent.width; height: 1; color: Theme.stroke }
            Txt {
                x: 18
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - fetchBtn.width - 60
                text: App.selectedCount > 0 ? App.selectedCount + " selected  ·  " + App.folderSummary
                    : App.inSearch ? App.folderCount + " found" : App.folderSummary + (App.hiddenCount > 0 ? "  ·  " + App.hiddenCount + " hidden" : "")
                font.pixelSize: Theme.fontCaption
                color: Theme.text3
            }
            PillButton {
                id: fetchBtn
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                style: "primary"
                icon: "download-simple"
                text: App.selectedCount > 1 ? "Fetch " + App.selectedCount + " items" : App.selectedCount === 1 ? "Fetch" : App.inSearch ? "Fetch" : "Fetch whole folder"
                enabled: App.selectedCount > 0 || (!App.inSearch && !App.atRoot && App.folderCount > 0)
                progress: App.activeTransfers > 0 ? App.overallProgress : -1
                tip: App.selectedCount > 0 ? "Copy the selection to this computer" : "Copy everything shown here to this computer"
                tipText: "Saved to " + App.destinationDisplay + ". Folders keep their structure; files already there with the same size and date are skipped."
                shortcut: "Ctrl+S"
                onClicked: { App.fetchSelected(); win.rightTab = "transfers" }
            }
        }
    }

    // right: details / transfers
    Rectangle {
        id: right
        anchors.right: parent.right
        anchors.rightMargin: 8
        y: 8
        width: Math.max(300, Math.min(400, win.width * 0.27))
        height: parent.height - 16
        radius: Theme.radiusL
        color: Theme.bg1

        Row {
            id: tabs
            x: 12; y: 10
            spacing: 4
            Repeater {
                model: [{ id: "details", label: "Details", icon: "info" }, { id: "transfers", label: "Transfers", icon: "tray-arrow-down" }]
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool on: win.rightTab === modelData.id
                    height: 32
                    width: tl.implicitWidth + 44 + (badge.visible ? badge.width + 6 : 0)
                    radius: 16
                    color: on ? Theme.bg3 : tm.containsMouse ? Theme.hover : "transparent"
                    Icon { id: ti; x: 12; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon; size: 15; color: parent.on ? Theme.accent : Theme.text3 }
                    Txt { id: tl; anchors.left: ti.right; anchors.leftMargin: 7; anchors.verticalCenter: parent.verticalCenter; text: modelData.label; font.pixelSize: Theme.fontSmall; font.weight: Font.DemiBold; color: parent.on ? Theme.text : Theme.text2 }
                    Rectangle {
                        id: badge
                        visible: modelData.id === "transfers" && App.activeTransfers > 0
                        anchors.left: tl.right; anchors.leftMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        width: 18; height: 18; radius: 9
                        color: Theme.accent
                        Txt { anchors.centerIn: parent; text: App.activeTransfers; font.pixelSize: 10; font.weight: Font.Bold; color: Theme.accentInk }
                    }
                    MouseArea { id: tm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.rightTab = modelData.id }
                    Hint {
                        title: modelData.label
                        text: modelData.id === "details" ? "A preview of the selected file, and what the phone knows about it." : "Files being copied to this computer, with speed and time left."
                    }
                }
            }
        }
        Rectangle { id: tabLine; y: tabs.y + tabs.height + 10; width: parent.width; height: 1; color: Theme.stroke }
        PreviewPane {
            anchors.top: tabLine.bottom
            anchors.bottom: parent.bottom
            width: parent.width
            visible: win.rightTab === "details" && App.deviceState === "device"
        }
        Column {
            anchors.centerIn: parent
            visible: win.rightTab === "details" && App.deviceState !== "device"
            spacing: 10
            width: parent.width - 64
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "info"; size: 34; color: Theme.text4 }
            Txt {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                text: "When a phone is connected, the file you select is previewed here: photos, text, or the first bytes of anything else."
                font.pixelSize: Theme.fontCaption
                color: Theme.text3
            }
        }
        TransfersView {
            anchors.top: tabLine.bottom
            anchors.bottom: parent.bottom
            width: parent.width
            visible: win.rightTab === "transfers"
        }
    }

    function fileMenu(i, x, y) {
        var many = App.selectedCount > 1
        var list = []
        if (!many && App.preview.mode === "folder") list.push({ text: "Open", icon: "folder-open", shortcut: "Enter", action: function() { App.activate(i) } })
        if (!many && App.preview.mode === "file") list.push({ text: "Open on this computer", icon: "arrow-square-out", shortcut: "Enter", action: function() { App.openExternally(i) } })
        if (App.inSearch && !many) list.push({ text: "Show in its folder", icon: "folder-notch-open", action: function() { App.reveal(i) } })
        list.push({ text: many ? "Fetch " + App.selectedCount + " items" : "Fetch to computer", icon: "download-simple", shortcut: "Ctrl+S", action: function() { App.fetchSelected(); win.rightTab = "transfers" } })
        list.push({ separator: true })
        if (!many) list.push({ text: "Copy path", icon: "copy", action: function() { App.copySelectedPath() } })
        list.push({ text: "Select all", icon: "selection-all", shortcut: "Ctrl+A", action: function() { App.selectAll() } })
        menu.popup(x, y, list)
    }

    // keyboard
    Shortcut { sequence: "Ctrl+F"; onActivated: { top.searchField.input.forceActiveFocus(); top.searchField.input.selectAll() } }
    Shortcut { sequence: "Ctrl+L"; onActivated: top.editPath() }
    Shortcut { sequences: ["Alt+Left", "Back"]; onActivated: App.back() }
    Shortcut { sequences: ["Alt+Right", "Forward"]; onActivated: App.forward() }
    Shortcut { sequence: "Alt+Up"; onActivated: App.up() }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: App.refresh() }
    Shortcut { sequence: "Ctrl+H"; onActivated: App.showHidden = !App.showHidden }
    Shortcut { sequence: "Ctrl+S"; onActivated: { App.fetchSelected(); win.rightTab = "transfers" } }
    Shortcut { sequence: "Ctrl+A"; enabled: !top.searchField.input.activeFocus; onActivated: App.selectAll() }
    Shortcut { sequence: "Escape"; enabled: App.inSearch; onActivated: { App.cancelSearch(); top.searchField.text = "" } }

    Component.onCompleted: files.view.forceActiveFocus()

    ContextMenu { id: menu }
    Toasts { id: toasts }
    TipLayer {}
}
