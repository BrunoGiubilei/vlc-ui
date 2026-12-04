import QtQuick
import QtQuick.Controls

// Drawer content: songs played on the radio streams, grouped by day,
// with a filter by station. Colors and sizes come from the `theme` context property.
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
                top: header.bottom; topMargin: 6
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
                        source: row.coverUrl        // only the URL is stored, nothing is cached
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                    }
                }

                Column {
                    anchors.left: coverBox.right
                    anchors.leftMargin: 10
                    anchors.right: timeText.left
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
                        // in the "All" view, also show which station played it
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
            text: "No songs yet.\nPlay a station that reports\nthe current song."
            horizontalAlignment: Text.AlignHCenter
            color: theme.text
            opacity: 0.7
            font.family: theme.fontFamily
            font.pixelSize: theme.fontSize
        }
    }
}
