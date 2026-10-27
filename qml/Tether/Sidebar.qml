import QtQuick
import QtQuick.Dialogs

// Left column: the app's name, the connected phone, its places, and where fetched files go.
Rectangle {
    id: root
    color: Theme.bg1
    radius: Theme.radiusL
    readonly property bool ready: App.deviceState === "device"

    // brand
    Row {
        id: brand
        x: 18
        y: 18
        spacing: 10
        Rectangle {
            width: 32; height: 32; radius: 9
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Theme.accent }
                GradientStop { position: 1; color: Theme.accent2 }
            }
            Icon { anchors.centerIn: parent; name: "usb"; weight: "bold"; size: 19; color: Theme.accentInk }
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            Txt { text: "Tether"; font.pixelSize: Theme.fontH3; font.weight: Font.Bold }
            Txt { text: "Phone storage over USB"; font.pixelSize: Theme.fontTiny; color: Theme.text3 }
        }
    }

    // device card
    Rectangle {
        id: card
        x: 12
        y: brand.y + brand.height + 18
        width: root.width - 24
        height: cardCol.implicitHeight + 26
        radius: Theme.radiusM
        color: Theme.bg2
        border.color: Theme.stroke
        Column {
            id: cardCol
            x: 13; y: 13
            width: parent.width - 26
            spacing: 10
            Row {
                spacing: 10
                width: parent.width
                Rectangle {
                    width: 36; height: 36; radius: 10
                    color: Theme.alpha(statusColor, 0.14)
                    readonly property color statusColor: App.deviceState === "device" ? Theme.ok
                        : App.deviceState === "none" ? Theme.text3 : Theme.warn
                    Icon { anchors.centerIn: parent; name: "device-mobile"; size: 20; color: parent.statusColor }
                    Rectangle {
                        width: 10; height: 10; radius: 5
                        anchors.right: parent.right; anchors.bottom: parent.bottom
                        anchors.margins: -2
                        color: parent.statusColor
                        border.color: Theme.bg2; border.width: 2
                    }
                }
                Column {
                    width: parent.width - 46
                    anchors.verticalCenter: parent.verticalCenter
                    Txt {
                        width: parent.width
                        font.weight: Font.DemiBold
                        text: App.deviceState === "none" ? "No phone connected" : App.deviceName
                    }
                    Row {
                        visible: App.deviceState === "device"
                        spacing: 10
                        Repeater {
                            model: [
                                { ic: App.transport === "USB" ? "usb" : "wifi-high", t: App.transport },
                                { ic: "android-logo", t: App.androidVersion },
                                { ic: "battery-high", t: App.battery ? App.battery + "%" : "" }
                            ]
                            delegate: Row {
                                required property var modelData
                                visible: modelData.t.length > 0
                                spacing: 3
                                Icon { name: modelData.ic; size: 13; color: Theme.text3; anchors.verticalCenter: parent.verticalCenter }
                                Txt { text: modelData.t; font.pixelSize: Theme.fontCaption; color: Theme.text3 }
                            }
                        }
                    }
                    Txt {
                        visible: App.deviceState !== "device"
                        width: parent.width
                        font.pixelSize: Theme.fontCaption
                        color: Theme.text3
                        text: {
                            switch (App.deviceState) {
                            case "none": return App.adbStatus === "missing" ? "adb is not installed" : "Plug it in with a USB cable"
                            case "unauthorized": return "Waiting for you to allow access"
                            case "nopermission": return "Linux blocked the USB device"
                            case "offline": return "Not responding"
                            case "connecting": return "Reading the phone…"
                            default: return App.rawState
                            }
                        }
                    }
                }
                Hint {
                    title: App.deviceState === "device" ? App.deviceName : "Phone"
                    text: App.deviceState === "device" ? "Model " + App.deviceModel + ", serial " + App.deviceSerial + ", Android " + App.androidVersion + (App.battery ? ", battery " + App.battery + "%" : "") + ". Connected over " + App.transport + " with USB debugging (adb)." : ""
                }
            }
            // storage meter
            Column {
                visible: root.ready && App.storageText.length > 0
                width: parent.width
                spacing: 6
                Rectangle {
                    width: parent.width; height: 6; radius: 3
                    color: Theme.bg4
                    Rectangle {
                        width: parent.width * App.storageUsedFraction; height: parent.height; radius: 3
                        color: App.storageUsedFraction > 0.9 ? Theme.danger : Theme.accent
                        Behavior on width { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
                    }
                }
                Item {
                    width: parent.width; height: st.height
                    Txt { id: st; text: App.storageText; font.pixelSize: Theme.fontCaption; color: Theme.text2 }
                    Txt { anchors.right: parent.right; text: App.storageFree; font.pixelSize: Theme.fontCaption; color: Theme.text3 }
                }
                Hint { title: "Internal memory"; text: "How full the phone's internal storage is, as the phone reports it." }
            }
            // more than one phone: switcher
            Flow {
                visible: App.devices.length > 1
                width: parent.width
                spacing: 6
                Repeater {
                    model: App.devices
                    delegate: Rectangle {
                        required property var modelData
                        height: 24
                        width: dl.implicitWidth + 18
                        radius: 12
                        color: modelData.current ? Theme.selectionStrong : dm.containsMouse ? Theme.bg4 : Theme.bg3
                        Txt { id: dl; anchors.centerIn: parent; text: modelData.name; font.pixelSize: Theme.fontCaption; color: modelData.current ? Theme.text : Theme.text2 }
                        MouseArea { id: dm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: App.selectDevice(modelData.serial) }
                        Hint { title: modelData.name; text: "Serial " + modelData.serial + " · " + modelData.transport + " · " + modelData.state + ". Click to browse this one." }
                    }
                }
            }
        }
    }

    // places
    Txt {
        id: placesLabel
        visible: root.ready
        x: 22
        y: card.y + card.height + 20
        text: "ON THE PHONE"
        font.pixelSize: Theme.fontTiny
        font.weight: Font.Bold
        font.letterSpacing: 1.2
        color: Theme.text4
    }
    ListView {
        id: places
        visible: root.ready
        x: 10
        y: placesLabel.y + placesLabel.height + 8
        width: root.width - 20
        height: dest.y - y - 10
        clip: true
        model: App.places
        boundsBehavior: Flickable.StopAtBounds
        spacing: 2
        delegate: Rectangle {
            required property var modelData
            required property int index
            readonly property bool current: App.rawPath === modelData.path || (modelData.path !== "/" && App.rawPath.indexOf(modelData.path + "/") === 0 && !moreSpecific)
            // a deeper place (Camera inside Internal storage) wins the highlight
            readonly property bool moreSpecific: {
                for (var i = 0; i < App.places.length; i++) {
                    var p = App.places[i].path
                    if (p.length > modelData.path.length && (App.rawPath === p || App.rawPath.indexOf(p + "/") === 0)) return true
                }
                return false
            }
            width: places.width
            height: 36
            radius: Theme.radiusS
            color: current ? Theme.selection : pm.containsMouse ? Theme.hover : "transparent"
            Behavior on color { ColorAnimation { duration: Theme.fast } }
            Rectangle {
                visible: parent.current
                width: 3; height: 16; radius: 1.5
                anchors.verticalCenter: parent.verticalCenter
                color: Theme.accent
            }
            Icon {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                name: modelData.icon
                weight: parent.current ? "fill" : "regular"
                size: 18
                color: parent.current ? Theme.accent : Theme.text2
            }
            Txt {
                x: 40
                width: parent.width - 48
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.title
                font.pixelSize: Theme.fontSmall
                font.weight: parent.current ? Font.DemiBold : Font.Normal
                color: parent.current ? Theme.text : Theme.text2
            }
            MouseArea { id: pm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: App.openPath(modelData.path) }
            Hint { title: modelData.title; text: modelData.tip + "\n" + modelData.path.replace("/storage/emulated/0", "Internal storage") }
        }
    }

    // destination
    Rectangle {
        id: dest
        x: 12
        width: root.width - 24
        height: destCol.implicitHeight + 24
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 12
        radius: Theme.radiusM
        color: Theme.bg2
        border.color: Theme.stroke
        Column {
            id: destCol
            x: 12; y: 12
            width: parent.width - 24
            spacing: 8
            Txt { text: "FETCHED FILES GO TO"; font.pixelSize: Theme.fontTiny; font.weight: Font.Bold; font.letterSpacing: 1.2; color: Theme.text4 }
            Item {
                width: parent.width
                height: 34
                Rectangle {
                    anchors.fill: parent
                    radius: Theme.radiusS
                    color: dm2.containsMouse ? Theme.bg4 : Theme.bg3
                    Icon { id: fi; x: 9; anchors.verticalCenter: parent.verticalCenter; name: "folder-open"; size: 17; color: Theme.kindColor("folder") }
                    Txt {
                        anchors.left: fi.right; anchors.leftMargin: 8
                        anchors.right: parent.right; anchors.rightMargin: 8
                        anchors.verticalCenter: parent.verticalCenter
                        text: App.destinationDisplay
                        elide: Text.ElideMiddle
                        font.pixelSize: Theme.fontCaption
                        color: Theme.text2
                    }
                    MouseArea { id: dm2; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: App.openDestination() }
                    Hint { title: "Open this folder"; text: App.destination }
                }
            }
            PillButton {
                width: parent.width
                height: 30
                text: "Change…"
                icon: "pencil-simple"
                fontSize: Theme.fontCaption
                tip: "Choose where fetched files go"
                tipText: "Folders keep their structure inside it. Files that are already there with the same size and date are skipped."
                onClicked: picker.open()
            }
        }
    }
    FolderDialog {
        id: picker
        title: "Where should fetched files go?"
        currentFolder: "file://" + App.destination
        onAccepted: App.setDestination(selectedFolder.toString())
    }
}
