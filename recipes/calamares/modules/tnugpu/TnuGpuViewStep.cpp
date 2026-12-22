/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuGpuViewStep.h"

#include "TnuGpuPage.h"

#include "GlobalStorage.h"
#include "JobQueue.h"
#include "utils/Variant.h"

CALAMARES_PLUGIN_FACTORY_DEFINITION(TnuGpuViewStepFactory, registerPlugin<TnuGpuViewStep>();)

TnuGpuViewStep::TnuGpuViewStep(QObject* parent)
    : Calamares::ViewStep(parent)
    , m_page(new TnuGpuPage)
{
    connect(m_page, &TnuGpuPage::readyChanged, this, &TnuGpuViewStep::nextStatusChanged);
}

TnuGpuViewStep::~TnuGpuViewStep()
{
    if (m_page && m_page->parent() == nullptr)
    {
        m_page->deleteLater();
    }
}

QString TnuGpuViewStep::prettyName() const
{
    return tr("Graphics");
}

QString TnuGpuViewStep::prettyStatus() const
{
    return m_page->summary();
}

QWidget* TnuGpuViewStep::widget()
{
    return m_page;
}

bool TnuGpuViewStep::isNextEnabled() const
{
    return m_page->isReady();
}

void TnuGpuViewStep::onActivate()
{
    m_page->activate();
}

void TnuGpuViewStep::onLeave()
{
    m_page->store(*Calamares::JobQueue::instance()->globalStorage());
}

void TnuGpuViewStep::setConfigurationMap(const QVariantMap& map)
{
    m_page->setCommand(Calamares::getStringList(map, "listCommand"));
    m_page->setHardwareFile(Calamares::getString(map, "hardwareFile"));
    // ready before the user gets to this page
    m_page->activate();
}
