import QtQuick
import QtQuick.Controls

// Drawer content: songs played on the radio streams, grouped by day,
// with a filter by station, search bar, and YouTube sync status/playback.
Item {
    id: root
    implicitWidth: 340

    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: theme.canvasMargin   // gap between the video and the drawer
        radius: theme.canvasRadius
        color: theme.canvas

        Column {
            id: header
            x: 14; y: 14
            width: parent.width - 28
            spacing: 10

            Item {
                width: parent.width
                height: titleText.implicitHeight

                Text {
                    id: titleText
                    text: "History"
                    color: theme.accent
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize + 2
                    font.bold: true
                }
                // YouTube Music sync state (empty when the sync is not configured yet)
                Text {
                    anchors.right: parent.right
                    anchors.verticalCenter: titleText.verticalCenter
                    width: parent.width - titleText.implicitWidth - 12
                    horizontalAlignment: Text.AlignRight
                    elide: Text.ElideLeft
                    text: ytSync.status
                    color: theme.text
                    opacity: 0.7
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize - 3
                }
            }

            // Search bar for filtering all history songs
            Rectangle {
                width: parent.width
                height: 32
                radius: 16
                color: theme.track

                TextInput {
                    id: searchInput
                    anchors {
                        fill: parent
                        leftMargin: 12
                        rightMargin: 12
                    }
                    verticalAlignment: TextInput.AlignVCenter
                    text: historyModel.filterText
                    color: theme.text
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize - 1
                    selectByMouse: true

                    onTextChanged: {
                        if (historyModel.filterText !== text) {
                            historyModel.setFilterText(text)
                        }
                    }

                    Text {
                        anchors.fill: parent
                        verticalAlignment: Text.AlignVCenter
                        text: "Search history..."
                        color: theme.text
                        opacity: 0.4
                        visible: !parent.text && !parent.activeFocus
                        font.family: theme.fontFamily
                        font.pixelSize: theme.fontSize - 1
                    }
                }
            }

            // station filter: "All" plus one chip per station in the history
            Flow {
                width: parent.width
                spacing: 6

                Repeater {
                    model: [""].concat(historyModel.stations)

                    delegate: Rectangle {
                        required property string modelData
                        property bool active: historyModel.station === modelData
                        height: 26
                        width: chipLabel.implicitWidth + 20
                        radius: height / 2
                        color: active ? theme.accent : theme.track

                        Text {
                            id: chipLabel
                            anchors.centerIn: parent
                            text: parent.modelData === "" ? "All" : parent.modelData
                            color: parent.active ? theme.chrome : theme.text
                            font.family: theme.fontFamily
                            font.pixelSize: theme.fontSize - 2
                        }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: historyModel.setStation(parent.modelData) }
                    }
                }
            }
        }

        ListView {
            id: list
            anchors {
                top: header.bottom; topMargin: 10
                left: parent.left; leftMargin: 14
                right: parent.right; rightMargin: 14
                bottom: parent.bottom; bottomMargin: 10
            }
            model: historyModel
            clip: true
            spacing: 6
            boundsBehavior: Flickable.StopAtBounds

            section.property: "day"
            section.criteria: ViewSection.FullString
            section.delegate: Item {
                required property string section
                width: list.width
                height: 34
                Text {
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 4
                    text: parent.section
                    color: theme.title
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize - 2
                    font.bold: true
                }
            }

            delegate: Item {
                id: row
                required property int playId
                required property string title
                required property string artist
                required property string coverUrl
                required property string time
                required property string station
                required property int ytStatus
                required property string ytVideoId
                property bool current: playId === historyModel.currentId

                width: list.width
                height: 52

                Rectangle {
                    id: coverBox
                    width: 44; height: 44
                    anchors.verticalCenter: parent.verticalCenter
                    radius: theme.radius
                    color: theme.track
                    clip: true
                    Image {
                        anchors.fill: parent
                        source: row.coverUrl
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                    }

                    // Play overlay button if synced with YouTube
                    Rectangle {
                        anchors.fill: parent
                        color: "#80000000"
                        visible: row.ytStatus === 1 && (hoverPlay.hovered || mousePlay.pressed)

                        Text {
                            anchors.centerIn: parent
                            text: "\u25b6"
                            color: "white"
                            font.pixelSize: 16
                        }

                        HoverHandler { id: hoverPlay; cursorShape: Qt.PointingHandCursor }
                        TapHandler {
                            id: mousePlay
                            onTapped: historyModel.playYoutube(row.ytVideoId, row.station)
                        }
                    }
                }

                Column {
                    anchors.left: coverBox.right
                    anchors.leftMargin: 10
                    anchors.right: statusIndicator.left
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2

                    Text {
                        width: parent.width
                        text: row.title
                        elide: Text.ElideRight
                        color: row.current ? theme.accent : theme.text
                        font.family: theme.fontFamily
                        font.pixelSize: theme.fontSize
                        font.bold: row.current
                    }
                    Text {
                        width: parent.width
                        text: historyModel.station === "" && row.station !== ""
                              ? row.artist + " \u00b7 " + row.station
                              : row.artist
                        elide: Text.ElideRight
                        color: theme.text
                        opacity: 0.7
                        font.family: theme.fontFamily
                        font.pixelSize: theme.fontSize - 2
                    }
                }

                // YouTube sync status indicator / badge / play button
                Item {
                    id: statusIndicator
                    anchors.right: timeText.left
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    width: 20; height: 20

                    // 1 = Synced (Play button or check)
                    Rectangle {
                        anchors.centerIn: parent
                        width: 18; height: 18
                        radius: 9
                        color: theme.accent
                        visible: row.ytStatus === 1

                        Text {
                            anchors.centerIn: parent
                            text: "\u25b6"
                            color: theme.chrome
                            font.pixelSize: 9
                            font.bold: true
                        }

                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler {
                            onTapped: historyModel.playYoutube(row.ytVideoId, row.station)
                        }
                    }

                    // 0 = Pending / Not synced yet
                    Rectangle {
                        anchors.centerIn: parent
                        width: 8; height: 8
                        radius: 4
                        color: theme.text
                        opacity: 0.3
                        visible: row.ytStatus === 0
                    }

                    // 2 = Not found on YouTube Music
                    Text {
                        anchors.centerIn: parent
                        text: "\u2715"
                        color: theme.text
                        opacity: 0.4
                        font.pixelSize: 11
                        font.bold: true
                        visible: row.ytStatus === 2
                    }

                    // Tooltip description
                    ToolTip.visible: statusMouse.hovered
                    ToolTip.text: {
                        if (row.ytStatus === 1) return "Synced to YouTube Music (Click to play playlist)"
                        if (row.ytStatus === 2) return "Not found on YouTube Music"
                        return "Pending sync to YouTube Music"
                    }
                    HoverHandler { id: statusMouse }
                }

                Text {
                    id: timeText
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    text: row.time
                    color: theme.text
                    font.family: theme.fontFamily
                    font.pixelSize: theme.fontSize - 2
                }
            }

            ScrollBar.vertical: ScrollBar {}
        }

        Text {
            anchors.centerIn: parent
            visible: list.count === 0
            text: historyModel.filterText !== "" ? "No songs matching search." : "No songs yet.\nPlay a station that reports\nthe current song."
            horizontalAlignment: Text.AlignHCenter
            color: theme.text
            opacity: 0.7
            font.family: theme.fontFamily
            font.pixelSize: theme.fontSize
        }
    }
}
