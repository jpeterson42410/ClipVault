import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import org.kde.plasma.plasmoid
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property bool pinnedOpen: false
    property bool online: false
    property bool showSettings: false
    property string activeKind: "all"
    property string searchQuery: ""
    property var clips: []
    property int unreadCount: 0
    property string toastText: ""

    hideOnWindowDeactivate: !root.pinnedOpen
    switchWidth: Kirigami.Units.gridUnit * 12
    switchHeight: Kirigami.Units.gridUnit * 12

    Api {
        id: api
        baseUrl: Plasmoid.configuration.serverUrl || "http://localhost:8095"
    }

    // Hidden TextEdit for reliable Wayland clipboard copy & paste
    TextEdit {
        id: clipBridge
        visible: false
    }

    function copyToClipboard(txt) {
        clipBridge.text = txt
        clipBridge.selectAll()
        clipBridge.copy()
        showToast("Copied to clipboard")
    }

    function pasteAndSend() {
        clipBridge.text = ""
        clipBridge.paste()
        var txt = clipBridge.text.trim()
        if (txt.length === 0) {
            showToast("Clipboard has no text (use Web UI for files)")
            return
        }
        sendTextClip(txt)
    }

    function sendTextClip(txt) {
        var cleaned = (txt || "").trim()
        if (cleaned.length === 0) return
        var dev = Plasmoid.configuration.deviceName || "KDE"
        api.createClip(cleaned, dev, function(res) {
            showToast(res.deduped ? "Already latest clip" : "Sent to ClipVault")
            refreshClips()
        }, function(err) {
            showToast("Send failed: " + err)
        })
    }

    function showToast(msg) {
        root.toastText = msg
        toastTimer.restart()
    }

    function markAllSeen() {
        var maxId = Plasmoid.configuration.lastSeenId || 0
        for (var i = 0; i < root.clips.length; i++) {
            if (root.clips[i].id > maxId) {
                maxId = root.clips[i].id
            }
        }
        if (maxId > (Plasmoid.configuration.lastSeenId || 0)) {
            Plasmoid.configuration.lastSeenId = maxId
        }
        root.unreadCount = 0
    }

    function refreshClips() {
        api.listClips(root.searchQuery, root.activeKind, root.activeKind === "pinned", function(data) {
            root.online = true
            var list = data.clips || []
            root.clips = list
            if (root.expanded) {
                markAllSeen()
            } else {
                var seen = Plasmoid.configuration.lastSeenId || 0
                var count = 0
                for (var i = 0; i < list.length; i++) {
                    if (list[i].id > seen) count++
                }
                root.unreadCount = count
            }
        }, function() {
            root.online = false
        })
    }

    onExpandedChanged: {
        if (expanded) {
            refreshClips()
            markAllSeen()
        }
    }

    Component.onCompleted: {
        refreshClips()
    }

    Timer {
        id: pollTimer
        interval: root.expanded ? 5000 : 15000
        running: true
        repeat: true
        onTriggered: root.refreshClips()
    }

    Timer {
        id: toastTimer
        interval: 2600
        onTriggered: root.toastText = ""
    }

    compactRepresentation: Item {
        id: compactItem
        implicitWidth: Kirigami.Units.iconSizes.medium
        implicitHeight: Kirigami.Units.iconSizes.medium

        Image {
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height) - 2
            height: width
            source: Qt.resolvedUrl("../images/clipvault.svg")
            smooth: true
            opacity: root.online ? 1.0 : 0.55
        }

        Rectangle {
            visible: root.unreadCount > 0
            anchors.top: parent.top
            anchors.right: parent.right
            anchors.margins: 1
            radius: 7
            color: "#00d4ff"
            implicitWidth: Math.max(14, badgeLbl.implicitWidth + 6)
            implicitHeight: 14

            Text {
                id: badgeLbl
                anchors.centerIn: parent
                text: root.unreadCount > 99 ? "99+" : String(root.unreadCount)
                color: "#09101b"
                font.pixelSize: 9
                font.bold: true
            }
        }

        MouseArea {
            anchors.fill: parent
            onClicked: root.expanded = !root.expanded
        }
    }

    fullRepresentation: Rectangle {
        id: fullRoot
        color: "#0d111b"
        Layout.preferredWidth: 380
        Layout.preferredHeight: 540
        Layout.minimumWidth: 320
        Layout.minimumHeight: 400
        clip: true

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 8

            // Top header bar
            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Image {
                    source: Qt.resolvedUrl("../images/clipvault.svg")
                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22
                }

                Text {
                    text: "ClipVault"
                    color: "#e6ecf8"
                    font.pixelSize: 15
                    font.bold: true
                }

                Rectangle {
                    Layout.preferredWidth: 8
                    Layout.preferredHeight: 8
                    radius: 4
                    color: root.online ? "#22e3a1" : "#ff6b81"
                }

                Item { Layout.fillWidth: true }

                Controls.Button {
                    text: root.pinnedOpen ? "📌" : "📍"
                    implicitHeight: 26
                    implicitWidth: 30
                    font.pixelSize: 12
                    Controls.ToolTip.visible: hovered
                    Controls.ToolTip.text: root.pinnedOpen ? "Unpin popup" : "Keep popup open"
                    onClicked: root.pinnedOpen = !root.pinnedOpen
                }

                Controls.Button {
                    text: "↗"
                    implicitHeight: 26
                    implicitWidth: 30
                    font.pixelSize: 13
                    Controls.ToolTip.visible: hovered
                    Controls.ToolTip.text: "Open Web UI (for file drops)"
                    onClicked: Qt.openUrlExternally(api.cleanBase())
                }

                Controls.Button {
                    text: "↻"
                    implicitHeight: 26
                    implicitWidth: 30
                    font.pixelSize: 13
                    Controls.ToolTip.visible: hovered
                    Controls.ToolTip.text: "Refresh"
                    onClicked: root.refreshClips()
                }

                Controls.Button {
                    text: root.showSettings ? "←" : "⚙"
                    implicitHeight: 26
                    implicitWidth: 30
                    font.pixelSize: 13
                    Controls.ToolTip.visible: hovered
                    Controls.ToolTip.text: root.showSettings ? "Back to clips" : "Settings"
                    onClicked: root.showSettings = !root.showSettings
                }
            }

            // SETTINGS VIEW
            ColumnLayout {
                visible: root.showSettings
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 10

                Text {
                    text: "Server URL"
                    color: "#8b98b8"
                    font.pixelSize: 12
                }

                Controls.TextField {
                    id: urlField
                    Layout.fillWidth: true
                    text: Plasmoid.configuration.serverUrl || "http://localhost:8095"
                    placeholderText: "http://192.168.x.x:8095"
                    font.pixelSize: 12
                }

                Text {
                    text: "Device Name"
                    color: "#8b98b8"
                    font.pixelSize: 12
                }

                Controls.TextField {
                    id: devField
                    Layout.fillWidth: true
                    text: Plasmoid.configuration.deviceName || "KDE"
                    placeholderText: "Desktop"
                    font.pixelSize: 12
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Controls.Button {
                        text: "Save & Connect"
                        Layout.fillWidth: true
                        onClicked: {
                            Plasmoid.configuration.serverUrl = urlField.text.trim() || "http://localhost:8095"
                            Plasmoid.configuration.deviceName = devField.text.trim() || "KDE"
                            root.showSettings = false
                            root.refreshClips()
                            root.showToast("Settings saved")
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: "#222e48"
                }

                Controls.Button {
                    text: "Clear All Unpinned Clips"
                    Layout.fillWidth: true
                    onClicked: {
                        api.clearUnpinned(function(res) {
                            root.showToast("Cleared " + (res.removed || 0) + " unpinned clips")
                            root.showSettings = false
                            root.refreshClips()
                        }, function(err) {
                            root.showToast("Clear failed: " + err)
                        })
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: "Tip: Open Web UI (↗) to drag & drop files or paste screenshots directly from your browser."
                    color: "#6e7f9f"
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }

                Item { Layout.fillHeight: true }
            }

            // MAIN CLIPS VIEW
            ColumnLayout {
                visible: !root.showSettings
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 7

                // Quick send row
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 5

                    Controls.TextField {
                        id: quickInput
                        Layout.fillWidth: true
                        placeholderText: "Type or paste a clip…"
                        font.pixelSize: 12
                        onAccepted: {
                            root.sendTextClip(quickInput.text)
                            quickInput.text = ""
                        }
                    }

                    Controls.Button {
                        text: "Send"
                        implicitHeight: 30
                        font.pixelSize: 11
                        onClicked: {
                            root.sendTextClip(quickInput.text)
                            quickInput.text = ""
                        }
                    }

                    Controls.Button {
                        text: "📋 Paste"
                        implicitHeight: 30
                        font.pixelSize: 11
                        Controls.ToolTip.visible: hovered
                        Controls.ToolTip.text: "Immediately send current clipboard text"
                        onClicked: root.pasteAndSend()
                    }
                }

                // Search + filter pills
                Controls.TextField {
                    id: searchInput
                    Layout.fillWidth: true
                    placeholderText: "Search clips, filenames, devices…"
                    font.pixelSize: 11
                    onTextChanged: {
                        root.searchQuery = text
                        searchDebounce.restart()
                    }
                }

                Timer {
                    id: searchDebounce
                    interval: 220
                    onTriggered: root.refreshClips()
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Repeater {
                        model: [
                            { key: "all", label: "All" },
                            { key: "text", label: "Text" },
                            { key: "link", label: "Links" },
                            { key: "image", label: "Imgs" },
                            { key: "file", label: "Files" },
                            { key: "pinned", label: "★" }
                        ]

                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool isActive: root.activeKind === modelData.key
                            Layout.fillWidth: true
                            implicitHeight: 22
                            radius: 6
                            color: isActive ? "#00d4ff" : "#151c2e"
                            border.width: 1
                            border.color: isActive ? "#00d4ff" : "#25314a"

                            Text {
                                anchors.centerIn: parent
                                text: modelData.label
                                color: isActive ? "#09101b" : "#a8b6d4"
                                font.pixelSize: 11
                                font.bold: isActive
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    root.activeKind = modelData.key
                                    root.refreshClips()
                                }
                            }
                        }
                    }
                }

                // Offline banner
                Rectangle {
                    visible: !root.online
                    Layout.fillWidth: true
                    implicitHeight: visible ? 34 : 0
                    radius: 8
                    color: "#2a1622"
                    border.width: 1
                    border.color: "#ff6b81"

                    Text {
                        anchors.centerIn: parent
                        text: "Server offline — click ⚙ to check Server URL"
                        color: "#ff9aa8"
                        font.pixelSize: 11
                    }
                }

                // Clips list
                Controls.ScrollView {
                    id: listScroll
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    Controls.ScrollBar.horizontal.policy: Controls.ScrollBar.AlwaysOff

                    ListView {
                        id: clipList
                        model: root.clips
                        spacing: 7
                        clip: true

                        delegate: ClipCard {
                            required property var modelData
                            width: clipList.width - 6
                            clipData: modelData
                            serverBaseUrl: api.cleanBase()
                            onCopyRequested: function(txt) {
                                root.copyToClipboard(txt)
                            }
                            onOpenUrlRequested: function(url) {
                                Qt.openUrlExternally(url)
                            }
                            onPinToggled: function(cid, nextPinned) {
                                api.togglePin(cid, nextPinned, function() {
                                    root.refreshClips()
                                }, function(err) {
                                    root.showToast("Pin failed: " + err)
                                })
                            }
                            onDeleteRequested: function(cid) {
                                api.deleteClip(cid, function() {
                                    root.showToast("Deleted")
                                    root.refreshClips()
                                }, function(err) {
                                    root.showToast("Delete failed: " + err)
                                })
                            }
                        }

                        Text {
                            visible: root.online && root.clips.length === 0
                            anchors.centerIn: parent
                            text: "No clips yet.\nClick 📋 Paste or open Web UI (↗) to drop files."
                            horizontalAlignment: Text.AlignHCenter
                            color: "#6e7f9f"
                            font.pixelSize: 12
                        }
                    }
                }
            }

            // Toast bar
            Rectangle {
                visible: root.toastText.length > 0
                Layout.fillWidth: true
                implicitHeight: visible ? 26 : 0
                radius: 7
                color: "#16263d"
                border.width: 1
                border.color: "#00d4ff"

                Text {
                    anchors.centerIn: parent
                    text: root.toastText
                    color: "#e6ecf8"
                    font.pixelSize: 11
                }
            }
        }
    }
}
