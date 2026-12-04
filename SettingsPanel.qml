import QtQuick
import QtQuick.Controls

// Left drawer content: theme selector and radio URL history. It uses the same
// theme tokens as the rest of the interface and is placed next to the video by
// Python (never over it, because the libVLC video is a native X11 window).
Item {
    id: root
    implicitWidth: 340

    property string error: ""

    function playUrl() {
        var text = urlField.text.trim()
        if (text.length === 0)
            return
        if (win.playStream(text)) {
            urlField.text = ""
            root.error = ""
        } else {
            root.error = "Enter a valid stream URL."
        }
    }

    Rectangle {
        anchors.fill: parent
        anchors.rightMargin: theme.canvasMargin   // gap between the drawer and the video
        radius: theme.canvasRadius
        color: theme.canvas

        Column {
            id: topContent
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 14
            spacing: 10

            // Header matching HistoryPanel style
            Item {
                width: parent.width
                height: titleText.implicitHeight

                Text {
                    id: titleText
                    text: "Settings"
                    color: theme.accent
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize + 2
                    font.bold: true
                }
            }

            Text {
                text: "Theme"
                color: theme.title
                font.family: theme.fontFamily
                font.pixelSize: theme.fontSize - 2
                font.bold: true
            }

            Column {
                width: parent.width
                spacing: 2

                Repeater {
                    model: theme.flavors

                    delegate: Rectangle {
                        id: flavorRow
                        required property var modelData
                        property bool active: modelData.id === theme.flavor

                        width: parent.width
                        height: 30
                        radius: theme.radius
                        color: active ? theme.track : "transparent"

                        // swatch: palette background with an accent stripe
                        Rectangle {
                            x: 7
                            anchors.verticalCenter: parent.verticalCenter
                            width: 18; height: 18
                            radius: 5
                            color: flavorRow.modelData.bg
                            border.color: flavorRow.modelData.accent
                            border.width: 1
                            clip: true

                            Rectangle {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                height: 6
                                color: flavorRow.modelData.accent
                            }
                        }

                        Text {
                            anchors.left: parent.left
                            anchors.leftMargin: 34
                            anchors.right: parent.right
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: flavorRow.modelData.name
                            elide: Text.ElideRight
                            color: flavorRow.active ? theme.title : theme.text
                            font.family: theme.fontFamily
                            font.pixelSize: theme.fontSize - 1
                            font.bold: flavorRow.active
                        }

                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: theme.setFlavor(flavorRow.modelData.id) }
                    }
                }
            }

            Rectangle {
                width: parent.width
                height: 1
                color: theme.track
            }

            Text {
                text: "Radio"
                color: theme.title
                font.family: theme.fontFamily
                font.pixelSize: theme.fontSize - 2
                font.bold: true
            }

            TextField {
                id: urlField
                width: parent.width
                height: 34
                placeholderText: "Paste a radio URL"
                color: theme.title
                placeholderTextColor: theme.text
                font.family: theme.fontFamily
                font.pixelSize: theme.fontSize - 2
                selectionColor: theme.accent
                selectedTextColor: theme.chrome
                leftPadding: 10
                rightPadding: 10
                topPadding: 6
                bottomPadding: 6
                background: Rectangle {
                    radius: theme.radius
                    color: theme.track
                    border.width: 1
                    border.color: urlField.activeFocus ? theme.accent : "transparent"
                }
                onAccepted: root.playUrl()
            }

            Rectangle {
                id: playButton
                width: parent.width
                height: 32
                radius: theme.radius
                color: playHover.hovered ? theme.accent : theme.played

                Text {
                    anchors.centerIn: parent
                    text: "Play"
                    color: theme.chrome
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize - 1
                    font.bold: true
                }
                HoverHandler { id: playHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: root.playUrl() }
            }

            Text {
                width: parent.width
                visible: root.error !== ""
                text: root.error
                color: theme.accent
                wrapMode: Text.WordWrap
                font.family: theme.fontFamily
                font.pixelSize: theme.fontSize - 2
            }
        }

        Text {
            id: recentLabel
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: topContent.bottom
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            anchors.topMargin: 10
            text: "Recent stations"
            color: theme.title
            font.family: theme.fontFamily
            font.pixelSize: theme.fontSize - 2
            font.bold: true
        }

        ListView {
            id: recentList
            anchors.top: recentLabel.bottom
            anchors.topMargin: 4
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            anchors.bottomMargin: 10
            clip: true
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            model: radioUrls

            delegate: Item {
                id: row
                required property string url
                required property string label
                required property string time

                width: recentList.width
                height: 42

                Rectangle {
                    anchors.fill: parent
                    radius: theme.radius
                    color: rowHover.hovered ? theme.track : "transparent"
                }

                Column {
                    anchors.left: parent.left
                    anchors.leftMargin: 8
                    anchors.right: timeText.left
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 1

                    Text {
                        width: parent.width
                        text: row.label
                        elide: Text.ElideRight
                        color: theme.title
                        font.family: theme.fontFamily
                        font.pixelSize: theme.fontSize - 1
                    }
                    Text {
                        width: parent.width
                        text: row.url
                        elide: Text.ElideMiddle
                        color: theme.text
                        opacity: 0.7
                        font.family: theme.fontFamily
                        font.pixelSize: theme.fontSize - 4
                    }
                }

                Text {
                    id: timeText
                    anchors.right: removeButton.left
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    text: row.time
                    color: theme.text
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize - 3
                }

                Rectangle {
                    id: removeButton
                    anchors.right: parent.right
                    anchors.rightMargin: 4
                    anchors.verticalCenter: parent.verticalCenter
                    width: 20; height: 20
                    radius: 10
                    color: removeHover.hovered ? theme.accent : "transparent"

                    Text {
                        anchors.centerIn: parent
                        text: "\u00d7"
                        color: removeHover.hovered ? theme.chrome : theme.text
                        font.family: theme.fontFamily
                        font.pixelSize: theme.fontSize
                    }
                    HoverHandler { id: removeHover; cursorShape: Qt.PointingHandCursor }
                }

                HoverHandler { id: rowHover; cursorShape: Qt.PointingHandCursor }
                // Clicking the URL plays it; clicking the × on the right forgets it.
                TapHandler {
                    onTapped: (eventPoint) => {
                        if (eventPoint.position.x > row.width - 30)
                            radioUrls.forget(row.url)
                        else
                            win.playStream(row.url)
                    }
                }
            }

            ScrollBar.vertical: ScrollBar {}
        }

        Text {
            anchors.centerIn: parent
            visible: recentList.count === 0
            text: "No stations yet.\nPaste a radio URL above\nto keep it here."
            horizontalAlignment: Text.AlignHCenter
            color: theme.text
            opacity: 0.7
            font.family: theme.fontFamily
            font.pixelSize: theme.fontSize
        }
    }
}
