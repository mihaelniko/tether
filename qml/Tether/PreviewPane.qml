import QtQuick

// What is selected: a picture, the text, the first bytes, or facts about it, with its actions.
Item {
    id: root
    readonly property var p: App.preview
    readonly property bool isFile: p.mode === "file"

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: col.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        interactive: !textArea.visible
        ThinScrollBar.vertical: ThinScrollBar {}

        Column {
            id: col
            x: 16
            y: 14
            width: root.width - 32
            spacing: 14

            // stage: image / text / hex / placeholder
            Rectangle {
                id: stage
                width: parent.width
                height: root.p.content === "text" || root.p.content === "hex" ? Math.max(220, root.height - info.implicitHeight - 120)
                      : root.p.content === "image" ? Math.min(width * 1.1, Math.max(200, img.implicitHeight > 0 ? width * img.implicitHeight / img.implicitWidth : 240), root.height * 0.55)
                      : 170
                radius: Theme.radiusM
                color: Theme.bg2
                border.color: Theme.stroke
                clip: true
                visible: root.p.mode !== "none"

                // placeholder badge
                Column {
                    anchors.centerIn: parent
                    spacing: 12
                    visible: root.p.content !== "image" && root.p.content !== "text" && root.p.content !== "hex" || (root.p.content === "image" && img.status !== Image.Ready)
                    KindBadge {
                        anchors.horizontalCenter: parent.horizontalCenter
                        size: 64
                        kind: root.p.mode === "folder" ? "folder" : root.p.mode === "multi" ? "file" : kindFromIcon(root.p.icon)
                        icon: root.p.icon
                        function kindFromIcon(i) {
                            return { "file-image": "image", "file-video": "video", "file-audio": "audio", "file-text": "text", "file-pdf": "pdf",
                                     "file-zip": "archive", "android-logo": "apk", "file-doc": "document", "folder": "folder", "link": "link" }[i] || "file"
                        }
                    }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 8
                        visible: root.p.content === "loading" || (root.p.content === "image" && img.status === Image.Loading)
                        Spinner { size: 16; anchors.verticalCenter: parent.verticalCenter }
                        Txt { text: "Reading from the phone…"; font.pixelSize: Theme.fontCaption; color: Theme.text3 }
                    }
                    Txt {
                        visible: root.p.content === "media" || root.p.content === "error"
                        width: Math.min(implicitWidth, stage.width - 32)
                        anchors.horizontalCenter: parent.horizontalCenter
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                        text: root.p.content === "error" ? root.p.note : "No preview for " + root.p.kindLabel.toLowerCase() + " files.\nOpen it to view it on this computer."
                        font.pixelSize: Theme.fontCaption
                        color: root.p.content === "error" ? Theme.warn : Theme.text3
                    }
                }
                Image {
                    id: img
                    anchors.fill: parent
                    anchors.margins: 1
                    visible: root.p.content === "image"
                    source: root.p.content === "image" ? root.p.imageUrl : ""
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    autoTransform: true
                    sourceSize.width: 1200
                    sourceSize.height: 1200
                    smooth: true
                    mipmap: true
                    opacity: status === Image.Ready ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: Theme.med } }
                    TapHandler { onDoubleTapped: App.openSelected() }
                    Hint { title: "Open in your image viewer"; text: "Double-click to open the full picture on this computer."; delay: 900 }
                }
                Flickable {
                    id: textArea
                    anchors.fill: parent
                    anchors.margins: 1
                    visible: root.p.content === "text" || root.p.content === "hex"
                    contentWidth: te.width + 24
                    contentHeight: te.implicitHeight + 24
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ThinScrollBar.vertical: ThinScrollBar {}
                    ThinScrollBar.horizontal: ThinScrollBar {}
                    TextEdit {
                        id: te
                        x: 12; y: 12
                        // a hex line is 40 characters; fixed so the width never depends on the text
                        width: root.p.content === "hex" ? Math.max(textArea.width - 24, 40 * 7.2) : textArea.width - 24
                        text: textArea.visible ? root.p.text : ""
                        readOnly: true
                        selectByMouse: true
                        wrapMode: root.p.content === "hex" ? TextEdit.NoWrap : TextEdit.Wrap
                        textFormat: TextEdit.PlainText
                        font.family: Theme.mono
                        font.pixelSize: 12
                        color: Theme.text2
                        selectionColor: Theme.alpha(Theme.accent, 0.35)
                        selectedTextColor: Theme.text
                    }
                }
                Rectangle {
                    visible: root.p.note.length > 0 && (root.p.content === "text" || root.p.content === "hex")
                    anchors.right: parent.right; anchors.bottom: parent.bottom
                    anchors.margins: 8
                    height: 22; radius: 11
                    width: nt.implicitWidth + 16
                    color: Theme.bg4
                    Txt { id: nt; anchors.centerIn: parent; text: root.p.note; font.pixelSize: Theme.fontTiny; color: Theme.text2 }
                }
            }

            // title + facts + actions
            Column {
                id: info
                width: parent.width
                spacing: 14
                visible: root.p.mode !== "none"
                Column {
                    width: parent.width
                    spacing: 3
                    Txt {
                        width: parent.width
                        text: root.p.title
                        font.pixelSize: Theme.fontH3
                        font.weight: Font.DemiBold
                        wrapMode: Text.WrapAnywhere
                        maximumLineCount: 3
                    }
                    Txt { text: root.p.kindLabel; font.pixelSize: Theme.fontCaption; color: Theme.text3 }
                }
                Column {
                    width: parent.width
                    spacing: 7
                    Repeater {
                        model: root.p.rows
                        delegate: Item {
                            required property var modelData
                            width: parent.width
                            height: Math.max(kl.height, vl.height)
                            Txt { id: kl; width: 92; text: modelData.k; font.pixelSize: Theme.fontCaption; color: Theme.text3 }
                            Txt {
                                id: vl
                                x: 96
                                width: parent.width - 96
                                text: modelData.v
                                wrapMode: Text.WrapAnywhere
                                font.pixelSize: Theme.fontCaption
                                font.family: modelData.k === "Permissions" ? Theme.mono : Theme.font
                                color: Theme.text2
                            }
                        }
                    }
                }
                Flow {
                    width: parent.width
                    spacing: 8
                    PillButton {
                        visible: root.isFile
                        style: "primary"
                        icon: "download-simple"
                        text: "Fetch"
                        tip: "Copy to this computer"
                        tipText: "Saves it to " + App.destinationDisplay
                        shortcut: "Ctrl+S"
                        onClicked: App.fetchSelected()
                    }
                    PillButton {
                        visible: root.isFile
                        icon: "arrow-square-out"
                        text: "Open"
                        tip: "Open on this computer"
                        tipText: "Copies it to a cache folder and opens it with its usual app."
                        shortcut: "Enter"
                        onClicked: App.openSelected()
                    }
                    PillButton {
                        visible: root.p.mode === "multi" || (root.p.mode === "folder" && App.selectedCount === 1)
                        style: "primary"
                        icon: "download-simple"
                        text: root.p.mode === "multi" ? "Fetch " + root.p.count + " items" : "Fetch folder"
                        tip: "Copy to this computer"
                        tipText: "Everything inside is copied with its folders, to " + App.destinationDisplay
                        shortcut: "Ctrl+S"
                        onClicked: App.fetchSelected()
                    }
                    PillButton {
                        visible: root.p.mode === "folder" && App.selectedCount === 0 && App.totalCount > 0 && !App.atRoot
                        icon: "download-simple"
                        text: "Fetch this folder"
                        tip: "Copy this whole folder to this computer"
                        tipText: "With everything in it, to " + App.destinationDisplay
                        onClicked: App.fetchFolder()
                    }
                    PillButton {
                        visible: root.isFile || (root.p.mode === "folder" && App.selectedCount === 1)
                        style: "ghost"
                        icon: "copy"
                        text: "Copy path"
                        tip: "Copy the path on the phone"
                        tipText: "For adb, scripts or notes."
                        onClicked: App.copySelectedPath()
                    }
                }
            }
        }
    }
}
