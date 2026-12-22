/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef TNUAPPSPAGE_H
#define TNUAPPSPAGE_H

#include <QList>
#include <QStringList>
#include <QWidget>

class QLabel;

namespace Calamares
{
class GlobalStorage;
}
namespace Tnu
{
class CardList;
}

class TnuAppsPage : public QWidget
{
    Q_OBJECT

public:
    explicit TnuAppsPage(QWidget* parent = nullptr);

    void setCommand(const QStringList& command);
    void activate();
    void store(Calamares::GlobalStorage& gs) const;
    QString summary() const;

    /// The tool has answered, or failed: the page shows what will be stored
    bool isReady() const { return !m_loading; }

signals:
    void readyChanged(bool ready);

private:
    struct App
    {
        QString id;
        QString name;
        QString description;
        bool installed = false;
        bool wanted = false;
        int size = 0;  // MiB to download
    };

    void rebuild();
    void retranslate();
    void updateTotal();
    int totalSize() const;

    QStringList m_command;
    QList<App> m_apps;
    bool m_started = false;
    bool m_loading = false;

    QLabel* m_title;
    QLabel* m_subtitle;
    Tnu::CardList* m_list;
    QLabel* m_total;
};

#endif
