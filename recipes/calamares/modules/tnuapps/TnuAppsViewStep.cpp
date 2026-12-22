/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuAppsViewStep.h"

#include "TnuAppsPage.h"

#include "GlobalStorage.h"
#include "JobQueue.h"
#include "utils/Variant.h"

CALAMARES_PLUGIN_FACTORY_DEFINITION(TnuAppsViewStepFactory, registerPlugin<TnuAppsViewStep>();)

TnuAppsViewStep::TnuAppsViewStep(QObject* parent)
    : Calamares::ViewStep(parent)
    , m_page(new TnuAppsPage)
{
    connect(m_page, &TnuAppsPage::readyChanged, this, &TnuAppsViewStep::nextStatusChanged);
}

TnuAppsViewStep::~TnuAppsViewStep()
{
    if (m_page && m_page->parent() == nullptr)
    {
        m_page->deleteLater();
    }
}

QString TnuAppsViewStep::prettyName() const
{
    return tr("Applications");
}

QString TnuAppsViewStep::prettyStatus() const
{
    return m_page->summary();
}

QWidget* TnuAppsViewStep::widget()
{
    return m_page;
}

bool TnuAppsViewStep::isNextEnabled() const
{
    return m_page->isReady();
}

void TnuAppsViewStep::onActivate()
{
    m_page->activate();
}

void TnuAppsViewStep::onLeave()
{
    m_page->store(*Calamares::JobQueue::instance()->globalStorage());
}

void TnuAppsViewStep::setConfigurationMap(const QVariantMap& map)
{
    m_page->setCommand(Calamares::getStringList(map, "listCommand"));
    // ready before the user gets to this page
    m_page->activate();
}
