/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuAppsPage.h"

#include "../tnucommon/ChoiceCard.h"
#include "../tnucommon/Tsv.h"

#include "GlobalStorage.h"
#include "utils/Logger.h"
#include "utils/Retranslator.h"

#include <QLocale>

TnuAppsPage::TnuAppsPage(QWidget* parent)
    : QWidget(parent)
    , m_title(Tnu::pageLabel("tnuTitle", this))
    , m_subtitle(Tnu::pageLabel("tnuSubtitle", this))
    , m_list(new Tnu::CardList(this))
    , m_total(Tnu::pageLabel("tnuTotal", this))
{
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(m_title);
    layout->addWidget(m_subtitle);
    layout->addWidget(m_list, 1);
    layout->addWidget(m_total);
    CALAMARES_RETRANSLATE_SLOT(&TnuAppsPage::retranslate);
}

void TnuAppsPage::setCommand(const QStringList& command)
{
    m_command = command.isEmpty() ? QStringList { "tnu-setup", "list", "apps", "--tsv" } : command;
}

void TnuAppsPage::activate()
{
    if (m_started)
    {
        return;
    }
    m_started = true;
    m_loading = true;
    emit readyChanged(false);
    rebuild();
    Tnu::runTsv(this,
                m_command,
                [this](const Tnu::TsvResult& r)
                {
                    m_loading = false;
                    m_started = r.ok;
                    if (!r.ok)
                    {
                        cWarning() << "Listing the applications failed:" << r.error;
                    }
                    m_apps.clear();
                    for (const auto& row : r.rows)
                    {
                        // id name description default installed size packages
                        App a;
                        a.id = Tnu::field(row, 0);
                        a.name = Tnu::field(row, 1);
                        a.description = Tnu::field(row, 2);
                        a.installed = Tnu::isYes(Tnu::field(row, 4));
                        a.wanted = !a.installed && Tnu::isYes(Tnu::field(row, 3));
                        a.size = Tnu::field(row, 5).toInt();
                        if (!a.id.isEmpty())
                        {
                            m_apps << a;
                        }
                    }
                    rebuild();
                    emit readyChanged(true);
                });
}

static QString downloadSize(int mib)
{
    return QLocale().formattedDataSize(qint64(mib) * 1024 * 1024, mib < 1024 ? 0 : 1, QLocale::DataSizeTraditionalFormat);
}

void TnuAppsPage::rebuild()
{
    m_list->clear();
    if (m_loading)
    {
        m_list->addText(tr("Reading the list of applications…"), "tnuPlaceholder");
    }
    else if (m_apps.isEmpty())
    {
        m_list->addText(tr("The list of applications is not available. You can add applications after the "
                           "installation with the <i>tnu-setup</i> command."),
                        "tnuPlaceholder");
    }
    // what can be chosen comes first
    QList<int> order;
    for (const bool installed : { false, true })
    {
        for (int i = 0; i < m_apps.size(); ++i)
        {
            if (m_apps.at(i).installed == installed)
            {
                order << i;
            }
        }
    }
    for (int i : order)
    {
        const auto& a = m_apps.at(i);
        auto* card = new Tnu::ChoiceCard(Tnu::ChoiceCard::Check, a.name.isEmpty() ? a.id : a.name);
        card->addLine(Tnu::engineText(a.description));
        if (a.installed)
        {
            card->setFixed(true);
            card->setTrailing(tr("Included"));
        }
        else
        {
            card->button()->setChecked(a.wanted);
            if (a.size > 0)
            {
                card->setTrailing(downloadSize(a.size));
            }
            connect(card->button(),
                    &QAbstractButton::toggled,
                    this,
                    [this, i](bool on)
                    {
                        m_apps[i].wanted = on;
                        updateTotal();
                    });
        }
        m_list->add(card);
    }
    updateTotal();
}

int TnuAppsPage::totalSize() const
{
    int total = 0;
    for (const auto& a : m_apps)
    {
        total += a.wanted ? a.size : 0;
    }
    return total;
}

void TnuAppsPage::updateTotal()
{
    int count = 0;
    for (const auto& a : m_apps)
    {
        count += a.wanted ? 1 : 0;
    }
    m_total->setText(count == 0 ? tr("Nothing to download")
                                : tr("To download: about %1").arg(downloadSize(totalSize())));
}

void TnuAppsPage::retranslate()
{
    m_title->setText(tr("Applications"));
    m_subtitle->setText(tr("Choose what to add to the desktop. Applications are downloaded during the installation if "
                           "the computer is online, otherwise the first time FreeTNU starts with a connection."));
    rebuild();
}

QString TnuAppsPage::summary() const
{
    QStringList names;
    for (const auto& a : m_apps)
    {
        if (a.wanted)
        {
            names << (a.name.isEmpty() ? a.id : a.name).toHtmlEscaped();
        }
    }
    return names.isEmpty() ? tr("No additional applications.")
                           : tr("Install <strong>%1</strong> (to download: about %2).")
                                 .arg(names.join(QStringLiteral(", ")), downloadSize(totalSize()));
}

void TnuAppsPage::store(Calamares::GlobalStorage& gs) const
{
    QStringList ids;
    for (const auto& a : m_apps)
    {
        if (a.wanted)
        {
            ids << a.id;
        }
    }
    gs.insert(QStringLiteral("tnu.apps"), ids);
}
