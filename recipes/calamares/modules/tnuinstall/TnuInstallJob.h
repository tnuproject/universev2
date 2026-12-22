/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef TNUINSTALLJOB_H
#define TNUINSTALLJOB_H

#include "CppJob.h"
#include "DllMacro.h"
#include "utils/PluginFactory.h"

#include <QMutex>
#include <QStringList>
#include <QVariantMap>

class InstallConfig;
class SecretDirectory;

/** Installs FreeTNU: writes the answers given in the view modules to a
 * configuration file only root can read, runs `sysinstall --config` on it and
 * reports its progress. The file is removed whatever happens, and once
 * sysinstall runs it finishes its work even if Calamares goes away.
 */
class PLUGINDLLEXPORT TnuInstallJob : public Calamares::CppJob
{
    Q_OBJECT

public:
    explicit TnuInstallJob(QObject* parent = nullptr);

    QString prettyName() const override;
    QString prettyStatusMessage() const override;
    Calamares::JobResult exec() override;
    void setConfigurationMap(const QVariantMap& map) override;

private:
    /// Fills @p config; returns a message for the user if something is missing
    QString collect(InstallConfig& config) const;
    /// Is the disk still the one the user chose? Returns a message if not
    QString checkDisk() const;
    Calamares::JobResult run(const SecretDirectory& files);
    void report(double percent, const QString& message);

    QStringList m_command;
    QStringList m_listCommand;
    QString m_directory;
    QVariantMap m_defaults;

    // the queue asks for the status from the GUI thread
    mutable QMutex m_mutex;
    QString m_status;
};

CALAMARES_PLUGIN_FACTORY_DECLARATION(TnuInstallJobFactory)

#endif
