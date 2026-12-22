/* FreeTNU branding for Calamares: shown while the system is installed.
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Plain rectangles, text and SVG pictures: it is drawn by the CPU
 * (QT_QUICK_BACKEND=software).
 */
import QtQuick 2.15;
import calamares.slideshow 1.0;

Presentation
{
    id: presentation

    Rectangle {
        anchors.fill: parent
        color: "#16161e"
    }

    Timer {
        interval: 12000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    component InfoSlide: Slide {
        id: slide
        property string picture
        property string heading
        property string body

        anchors.fill: parent

        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width - 80, 620)
            spacing: 18

            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                source: slide.picture
                sourceSize.width: 96
                sourceSize.height: 96
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                color: "#c0caf5"
                font.pixelSize: 26
                font.bold: true
                text: slide.heading
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                color: "#a9b1d6"
                font.pixelSize: 16
                lineHeight: 1.25
                text: slide.body
            }
        }
    }

    InfoSlide {
        picture: "mark.svg"
        heading: qsTr("Welcome to FreeTNU")
        body: qsTr("A free operating system with a kernel written from scratch in Rust. Take a look at what it can do while it is copied to your disk.")
    }
    InfoSlide {
        picture: "slide-kernel.svg"
        heading: qsTr("Its own kernel, your programs")
        body: qsTr("The FreeTNU kernel speaks the language of Linux programs: applications made for Linux, 64-bit and 32-bit, run unmodified.")
    }
    InfoSlide {
        picture: "slide-desktop.svg"
        heading: qsTr("A complete desktop")
        body: qsTr("KDE Plasma 6 on Wayland, with Firefox and sound through PipeWire. The picture is drawn by the processor, so it works with every graphics card.")
    }
    InfoSlide {
        picture: "slide-packages.svg"
        heading: qsTr("Hundreds of packages")
        body: qsTr("The universev2 repository offers more than 900 signed packages. Look for one with “tpkg search” and add it with “sudo tpkg install”.")
    }
    InfoSlide {
        picture: "slide-updates.svg"
        heading: qsTr("Updates you can undo")
        body: qsTr("System updates are signed, and a snapshot is taken before each one. If something goes wrong, “tnu-update rollback” brings the previous system back.")
    }
    InfoSlide {
        picture: "slide-hardware.svg"
        heading: qsTr("Connected from the start")
        body: qsTr("Intel Wi-Fi 6 and 6E adapters have native drivers, and the firewall is on. Files are kept on a journaled ext4 file system.")
    }
    InfoSlide {
        picture: "slide-help.svg"
        heading: qsTr("Take part")
        body: qsTr("FreeTNU is open source. Report problems, read the documentation and contribute at github.com/tnuproject/freetnu.")
    }

    function onActivate() {
        presentation.currentSlide = 0;
    }

    function onLeave() {
    }
}
