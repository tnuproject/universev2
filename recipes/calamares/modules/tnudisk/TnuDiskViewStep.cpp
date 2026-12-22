/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuDiskViewStep.h"

#include "TnuDiskPage.h"

#include "GlobalStorage.h"
#include "JobQueue.h"
#include "utils/Variant.h"

CALAMARES_PLUGIN_FACTORY_DEFINITION(TnuDiskViewStepFactory, registerPlugin<TnuDiskViewStep>();)

TnuDiskViewStep::TnuDiskViewStep(QObject* parent)
    : Calamares::ViewStep(parent)
    , m_page(new TnuDiskPage)
{
    connect(m_page, &TnuDiskPage::completeChanged, this, &TnuDiskViewStep::nextStatusChanged);
}

TnuDiskViewStep::~TnuDiskViewStep()
{
    if (m_page && m_page->parent() == nullptr)
    {
        m_page->deleteLater();
    }
}

QString TnuDiskViewStep::prettyName() const
{
    return tr("Disk");
}

QString TnuDiskViewStep::prettyStatus() const
{
    return m_page->summary();
}

QWidget* TnuDiskViewStep::widget()
{
    return m_page;
}

bool TnuDiskViewStep::isNextEnabled() const
{
    return m_page->isComplete();
}

void TnuDiskViewStep::onActivate()
{
    // the previous choice counts again when this page is left with Next
    TnuDiskPage::forget(*Calamares::JobQueue::instance()->globalStorage());
    m_page->activate();
}

void TnuDiskViewStep::onLeave()
{
    m_page->store(*Calamares::JobQueue::instance()->globalStorage());
}

void TnuDiskViewStep::setConfigurationMap(const QVariantMap& map)
{
    m_page->setCommand(Calamares::getStringList(map, "listCommand"));
}
