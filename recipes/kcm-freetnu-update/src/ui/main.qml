// SPDX-License-Identifier: BSD-2-Clause
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    id: page

    readonly property var info: kcm.info
    readonly property string state_: info.State || ""
    readonly property bool busy: state_ === "checking" || state_ === "installing"
    function t(en, it) { return kcm.italian ? it : en }
    function size(b) { return b > 0 ? Math.max(1, Math.round(b / 1048576)) + " MiB" : "" }

    actions: [
        Kirigami.Action {
            icon.name: "view-refresh"
            text: page.t("Check for Updates", "Controlla aggiornamenti")
            enabled: !page.busy && page.state_ !== "done"
            onTriggered: kcm.check()
        }
    ]

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Error
            visible: text.length > 0
            text: kcm.error || (page.state_ === "failed" ? (page.info.Message || page.t("The update failed.", "L'aggiornamento non è riuscito.")) : "")
        }

        RowLayout {
            Layout.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing * 2
            Kirigami.Icon {
                Layout.preferredWidth: Kirigami.Units.iconSizes.huge
                Layout.preferredHeight: Layout.preferredWidth
                source: page.state_ === "available" ? "update-high" : page.state_ === "done" ? "system-reboot" : page.state_ === "failed" ? "dialog-warning" : "update-none"
            }
            ColumnLayout {
                spacing: Kirigami.Units.smallSpacing
                Kirigami.Heading {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: {
                        switch (page.state_) {
                        case "checking": return page.t("Checking for updates…", "Ricerca aggiornamenti…")
                        case "available": return page.t("FreeTNU %1 is available", "È disponibile FreeTNU %1").arg(page.info.NewVersion)
                        case "installing": return page.t("Updating to FreeTNU %1", "Aggiornamento a FreeTNU %1").arg(page.info.NewVersion)
                        case "done": return page.t("Restart to finish the update", "Riavvia per completare l'aggiornamento")
                        case "uptodate": return page.t("The system is up to date", "Il sistema è aggiornato")
                        case "failed": return page.t("The update could not be completed", "Impossibile completare l'aggiornamento")
                        }
                        return page.t("System update", "Aggiornamento sistema")
                    }
                }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.75
                    text: (page.info.CurrentName || "FreeTNU") + (page.info.Edition ? " · " + page.info.Edition : "")
                          + (page.info.LastCheck > 0 ? "\n" + page.t("Last check: %1", "Ultimo controllo: %1").arg(new Date(page.info.LastCheck * 1000).toLocaleString(Qt.locale(), Locale.ShortFormat)) : "")
                }
            }
        }

        ColumnLayout {
            visible: page.state_ === "installing"
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.largeSpacing
            QQC2.ProgressBar { Layout.fillWidth: true; from: 0; to: 100; value: page.info.Progress || 0 }
            QQC2.Label { text: (page.info.Progress || 0) + "%  " + (page.info.Message || "") }
            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                opacity: 0.75
                text: page.t("Do not turn the computer off. You can close this window: the update goes on.", "Non spegnere il computer. Puoi chiudere questa finestra: l'aggiornamento prosegue.")
            }
        }

        Kirigami.AbstractCard {
            visible: page.state_ === "available"
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                Kirigami.Heading { level: 3; text: "FreeTNU " + page.info.NewVersion + (page.info.Codename ? " “" + page.info.Codename + "”" : "") }
                QQC2.Label { opacity: 0.75; text: [page.info.Released, page.size(page.info.Size)].filter(x => x).join(" · ") }
                QQC2.Label { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: page.info.Notes || "" }
                QQC2.Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    opacity: 0.75
                    text: page.t("The signature of the update is checked, and a snapshot of the system is taken first: “sudo tnu-update rollback” goes back.", "La firma dell'aggiornamento viene verificata e prima si crea un'istantanea del sistema: “sudo tnu-update rollback” torna indietro.")
                }
                QQC2.Button {
                    Layout.alignment: Qt.AlignRight
                    icon.name: "system-software-update"
                    text: page.t("Update Now", "Aggiorna ora")
                    onClicked: kcm.apply()
                }
            }
        }

        QQC2.Button {
            visible: page.state_ === "done"
            Layout.alignment: Qt.AlignHCenter
            icon.name: "system-reboot"
            text: page.t("Restart Now", "Riavvia ora")
            onClicked: kcm.reboot()
        }
        QQC2.BusyIndicator { visible: page.state_ === "checking"; Layout.alignment: Qt.AlignHCenter }
    }
}
