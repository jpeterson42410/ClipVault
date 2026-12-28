import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls

Rectangle {
    id: card

    required property var clipData
    required property string serverBaseUrl

    signal copyRequested(string text)
    signal openUrlRequested(string url)
    signal pinToggled(int clipId, bool nextPinned)
    signal deleteRequested(int clipId)

    radius: 10
    color: clipData.pinned ? "#182436" : "#141a29"
    border.width: 1
    border.color: clipData.pinned ? "#00a8cc" : "#25314a"
    implicitHeight: cardCol.implicitHeight + 18
    clip: true

    function formatBytes(b) {
        if (!b || b <= 0) return ""
        if (b < 1024) return b + " B"
        if (b < 1048576) return (b / 1024).toFixed(1) + " KB"
        return (b / 1048576).toFixed(1) + " MB"
    }

    function relativeTime(isoStr) {
        if (!isoStr) return ""
        var then = Date.parse(isoStr)
        if (isNaN(then)) return ""
        var diff = Math.max(0, Math.floor((Date.now() - then) / 1000))
        if (diff < 60) return "just now"
        if (diff < 3600) return Math.floor(diff / 60) + "m ago"
        if (diff < 86400) return Math.floor(diff / 3600) + "h ago"
        return Math.floor(diff / 86400) + "d ago"
    }

    function kindColor(k) {
        if (k === "link") return "#22e3a1"
        if (k === "image") return "#c084fc"
        if (k === "file") return "#fbbf24"
        return "#00d4ff"
    }

    ColumnLayout {
        id: cardCol
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 9
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Rectangle {
                radius: 5
                color: "#1e293b"
                border.width: 1
                border.color: card.kindColor(card.clipData.kind)
                implicitWidth: kindLbl.implicitWidth + 10
                implicitHeight: 18

                Text {
                    id: kindLbl
                    anchors.centerIn: parent
                    text: (card.clipData.kind || "text").toUpperCase()
                    color: card.kindColor(card.clipData.kind)
                    font.pixelSize: 10
                    font.bold: true
                }
            }

            Text {
                text: (card.clipData.device || "Web") + " · " + card.relativeTime(card.clipData.created_at)
                color: "#8b98b8"
                font.pixelSize: 11
                elide: Text.ElideRight
                Layout.fillWidth: true
            }

            Text {
                visible: card.clipData.size_bytes > 0 && (card.clipData.kind === "file" || card.clipData.kind === "image")
                text: card.formatBytes(card.clipData.size_bytes)
                color: "#6e7f9f"
                font.pixelSize: 10
            }
        }

        // Image preview
        Rectangle {
            visible: card.clipData.kind === "image" && card.clipData.file_url !== ""
            Layout.fillWidth: true
            Layout.preferredHeight: visible ? 110 : 0
            radius: 7
            color: "#0b101b"
            clip: true

            Image {
                anchors.fill: parent
                source: visible ? (card.serverBaseUrl + card.clipData.file_url) : ""
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: true
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: card.openUrlRequested(card.serverBaseUrl + card.clipData.file_url)
            }
        }

        // File banner
        Rectangle {
            visible: card.clipData.kind === "file"
            Layout.fillWidth: true
            implicitHeight: visible ? 34 : 0
            radius: 7
            color: "#0f1524"
            border.width: 1
            border.color: "#24304a"

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 8
                anchors.rightMargin: 8
                spacing: 6

                Text {
                    text: "📎"
                    font.pixelSize: 13
                }

                Text {
                    text: card.clipData.filename || "File"
                    color: "#e6ecf8"
                    font.pixelSize: 12
                    font.bold: true
                    elide: Text.ElideMiddle
                    Layout.fillWidth: true
                }
            }
        }

        // Text / link / caption content
        Text {
            visible: (card.clipData.content || "").length > 0
            Layout.fillWidth: true
            text: card.clipData.content || ""
            color: card.clipData.kind === "link" ? "#5eead4" : "#e6ecf8"
            font.pixelSize: 12
            wrapMode: Text.WrapAnywhere
            maximumLineCount: 4
            elide: Text.ElideRight
        }

        // Action row
        RowLayout {
            Layout.fillWidth: true
            spacing: 5

            Controls.Button {
                visible: card.clipData.kind === "text" || card.clipData.kind === "link"
                text: "Copy"
                implicitHeight: 24
                font.pixelSize: 11
                onClicked: card.copyRequested(card.clipData.content || "")
            }

            Controls.Button {
                visible: card.clipData.kind === "link"
                text: "Open"
                implicitHeight: 24
                font.pixelSize: 11
                onClicked: card.openUrlRequested(card.clipData.content || "")
            }

            Controls.Button {
                visible: card.clipData.kind === "image" || card.clipData.kind === "file"
                text: "Download"
                implicitHeight: 24
                font.pixelSize: 11
                onClicked: card.openUrlRequested(card.serverBaseUrl + card.clipData.download_url)
            }

            Controls.Button {
                visible: card.clipData.kind === "image" || card.clipData.kind === "file"
                text: "Copy Link"
                implicitHeight: 24
                font.pixelSize: 11
                onClicked: card.copyRequested(card.serverBaseUrl + card.clipData.download_url)
            }

            Item { Layout.fillWidth: true }

            Controls.Button {
                text: "QR"
                implicitHeight: 24
                implicitWidth: 34
                font.pixelSize: 10
                onClicked: card.openUrlRequested(card.serverBaseUrl + card.clipData.qr_url)
            }

            Controls.Button {
                text: card.clipData.pinned ? "★" : "☆"
                implicitHeight: 24
                implicitWidth: 28
                font.pixelSize: 12
                onClicked: card.pinToggled(card.clipData.id, !card.clipData.pinned)
            }

            Controls.Button {
                text: "✕"
                implicitHeight: 24
                implicitWidth: 28
                font.pixelSize: 11
                onClicked: card.deleteRequested(card.clipData.id)
            }
        }
    }
}
