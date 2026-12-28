/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef TNUDISKPAGE_H
#define TNUDISKPAGE_H

#include "../tnucommon/Disk.h"

#include <QList>
#include <QStringList>
#include <QWidget>

class QButtonGroup;
class QCheckBox;
class QLabel;
class QPushButton;
class QRadioButton;
class QSpinBox;
class QToolButton;

namespace Calamares
{
class GlobalStorage;
}
namespace Tnu
{
class CardList;
}

class TnuDiskPage : public QWidget
{
    Q_OBJECT

public:
    explicit TnuDiskPage(QWidget* parent = nullptr);

    void setCommand(const QStringList& command);
    void activate();
    void store(Calamares::GlobalStorage& gs) const;
    static void forget(Calamares::GlobalStorage& gs);

    /// A disk or a place on one is chosen, and the consent is given if something
    /// can be lost. Never while the disks are looked for.
    bool isComplete() const;
    QString summary() const;

signals:
    void completeChanged(bool complete);

private:
    void refresh();
    void rebuild();
    void retranslate();
    void select(const QString& key);
    void updateState();
    const Tnu::Disk* selected() const { return Tnu::findDisk(m_disks, m_key); }
    QString details(const Tnu::Disk& d) const;

    QStringList m_command;
    QList<Tnu::Disk> m_disks;
    QString m_key;
    QString m_error;
    bool m_loading = false;
    bool m_complete = false;

    QLabel* m_title;
    QLabel* m_subtitle;
    QPushButton* m_refresh;
    Tnu::CardList* m_list;
    QButtonGroup* m_group = nullptr;
    QWidget* m_warning;
    QLabel* m_warningText;
    QCheckBox* m_understand;
    QWidget* m_room;
    QLabel* m_roomText;
    QSpinBox* m_roomSize;
    QToolButton* m_advancedToggle;
    QWidget* m_advanced;
    QRadioButton* m_bootBoth;
    QRadioButton* m_bootUefi;
};

#endif
