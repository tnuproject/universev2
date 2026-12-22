/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef TNUDISKVIEWSTEP_H
#define TNUDISKVIEWSTEP_H

#include "DllMacro.h"
#include "utils/PluginFactory.h"
#include "viewpages/ViewStep.h"

class TnuDiskPage;

/// Choice of the disk FreeTNU is installed on, and of the boot mode
class PLUGINDLLEXPORT TnuDiskViewStep : public Calamares::ViewStep
{
    Q_OBJECT

public:
    explicit TnuDiskViewStep(QObject* parent = nullptr);
    ~TnuDiskViewStep() override;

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
    TnuDiskPage* m_page;
};

CALAMARES_PLUGIN_FACTORY_DECLARATION(TnuDiskViewStepFactory)

#endif
