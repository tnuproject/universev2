/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef TNUAPPSVIEWSTEP_H
#define TNUAPPSVIEWSTEP_H

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class TnuAppsPage;

/// Choice of additional applications
class PLUGINDLLEXPORT TnuAppsViewStep : public Calamares::ViewStep
{
    Q_OBJECT

public:
    explicit TnuAppsViewStep(QObject* parent = nullptr);
    ~TnuAppsViewStep() override;

    QString prettyName() const override;
    QString prettyStatus() const override;
    QWidget* widget() override;

    bool isNextEnabled() const override;
    bool isBackEnabled() const override { return true; }
    bool isAtBeginning() const override { return true; }
    bool isAtEnd() const override { return true; }

    void onActivate() override;
    void onLeave() override;

    Calamares::JobList jobs() const override { return {}; }
    void setConfigurationMap(const QVariantMap& map) override;

private:
    TnuAppsPage* m_page;
};

CALAMARES_PLUGIN_FACTORY_DECLARATION(TnuAppsViewStepFactory)

#endif
