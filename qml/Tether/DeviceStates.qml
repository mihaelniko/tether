import QtQuick

// What the main area shows when there is no readable phone, or the folder has nothing to list.
Item {
    id: root
    readonly property string st: App.deviceState
    readonly property bool deviceProblem: st !== "device"
    readonly property bool folderProblem: !deviceProblem && !App.loading && (App.folderError.length > 0 || App.folderUnreadable || App.folderCount === 0 && !App.searching)
    visible: deviceProblem || folderProblem

    EmptyState {
        anchors.fill: parent
        visible: root.deviceProblem
        busy: root.st === "connecting" || (root.st === "none" && App.adbStatus === "starting")
        tone: root.st === "unauthorized" || root.st === "nopermission" || root.st === "offline" ? Theme.warn : Theme.accent
        icon: App.adbStatus === "missing" ? "warning" : root.st === "unauthorized" ? "hand-tap" : root.st === "nopermission" ? "lock" : root.st === "offline" ? "plugs" : "plugs-connected"
        title: App.adbStatus === "missing" ? "adb is not installed"
             : root.st === "none" ? "Connect your phone"
             : root.st === "unauthorized" ? "Allow access on your phone"
             : root.st === "nopermission" ? "Linux can't open the phone yet"
             : root.st === "offline" ? "The phone isn't answering"
             : root.st === "connecting" ? "Reading " + App.deviceName + "…"
             : "The phone says “" + App.rawState + "”"
        text: App.adbStatus === "missing" ? "Tether reads the phone through adb, Android's USB debugging tool. Install it, then come back."
            : root.st === "none" ? "Tether reads the phone's internal memory over USB debugging. Nothing gets installed on the phone, and nothing on it is changed."
            : root.st === "unauthorized" ? "Unlock the phone. It shows “Allow USB debugging?” with this computer's key. Tap Allow — tick “Always allow from this computer” to skip this next time."
            : root.st === "nopermission" ? "The phone is plugged in, but your user may not open this USB device."
            : root.st === "offline" ? "adb sees the phone but gets no answer. Unplug the cable and plug it in again, or restart the connection."
            : root.st === "connecting" ? "Asking for its name, storage and folders." : ""
        steps: App.adbStatus === "missing" ? ["In a terminal: <b>sudo dnf install android-tools</b>"]
             : root.st === "none" ? [
                 "On the phone open <b>Settings › About phone › Software information</b> and tap <b>Build number</b> seven times. This turns on Developer options.",
                 "Open <b>Settings › Developer options</b> and switch on <b>USB debugging</b>.",
                 "Connect the phone with a USB cable that carries data (some charging cables don't).",
                 "Unlock the phone and tap <b>Allow</b> when it asks about USB debugging."]
             : root.st === "nopermission" ? [
                 "Pull down the notification shade and set the USB mode to <b>File transfer</b>.",
                 "Unplug the cable and plug it in again.",
                 "If it still fails: <b>sudo dnf install android-tools</b> (it brings the USB rules), then replug."]
             : []
        action: root.st === "offline" || root.st === "nopermission" || App.adbStatus === "error" ? "Restart connection" : ""
        actionIcon: "arrows-clockwise"
        onTriggered: App.restartAdb()
    }

    EmptyState {
        anchors.fill: parent
        visible: root.folderProblem
        tone: App.folderError.length ? Theme.danger : App.folderUnreadable ? Theme.warn : Theme.text3
        icon: App.folderError.length ? "warning" : App.folderUnreadable ? "lock" : App.inSearch ? "magnifying-glass" : App.filter.length ? "funnel" : "folder-open"
        title: App.folderError.length ? "Couldn't read this folder"
             : App.folderUnreadable ? "Android keeps this folder private"
             : App.inSearch ? "Nothing found"
             : App.filter.length ? "Nothing here matches “" + App.filter + "”"
             : App.hiddenCount > 0 ? "Only hidden files here" : "This folder is empty"
        text: App.folderError.length ? App.folderError
            : App.folderUnreadable ? "USB debugging can't open it without root. Many system folders and other apps' data (Android/data, /data) are closed like this."
            : App.inSearch ? App.searchSummary
            : App.filter.length ? "Press Enter to search every folder inside this one."
            : App.hiddenCount > 0 ? App.hiddenCount + " hidden item" + (App.hiddenCount > 1 ? "s" : "") + " (names starting with a dot)." : ""
        action: App.folderError.length ? "Try again" : App.hiddenCount > 0 && !App.filter.length && !App.inSearch && !App.folderUnreadable ? "Show hidden files" : App.folderUnreadable ? "Go up" : ""
        actionIcon: App.folderError.length ? "arrow-clockwise" : App.folderUnreadable ? "arrow-up" : "eye"
        onTriggered: App.folderError.length ? App.refresh() : App.folderUnreadable ? App.up() : (App.showHidden = true)
    }
}
