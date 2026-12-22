/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuInstallJob.h"

#include "InstallConfig.h"

#include "../tnucommon/Tsv.h"

#include "GlobalStorage.h"
#include "JobQueue.h"
#include "locale/Global.h"
#include "utils/Logger.h"
#include "utils/String.h"
#include "utils/Variant.h"

#include <QFile>
#include <QFileInfo>
#include <QMutexLocker>
#include <QProcess>

#include <cerrno>
#include <cstring>

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

using Calamares::JobResult;

CALAMARES_PLUGIN_FACTORY_DEFINITION(TnuInstallJobFactory, registerPlugin<TnuInstallJob>();)

namespace
{

/** A file in a directory only its owner can enter, created with O_EXCL and
 * mode 0600, and removed by the destructor.
 */
class SecretFile
{
public:
    SecretFile(const QString& directory, const QString& name)
        : m_directory(QFile::encodeName(directory))
        , m_path(m_directory + '/' + QFile::encodeName(name))
    {
    }

    ~SecretFile() { remove(); }

    QString path() const { return QFile::decodeName(m_path); }

    /// Returns an empty string, or what went wrong
    QString write(const QByteArray& data)
    {
        if (::mkdir(m_directory.constData(), 0700) != 0 && errno != EEXIST)
        {
            return failure(m_directory);
        }
        // somebody else's directory (or a link to one) is not a safe place
        struct stat st;
        if (::lstat(m_directory.constData(), &st) != 0)
        {
            return failure(m_directory);
        }
        if (!S_ISDIR(st.st_mode) || st.st_uid != ::geteuid())
        {
            errno = EPERM;
            return failure(m_directory);
        }
        if (::chmod(m_directory.constData(), 0700) != 0)
        {
            return failure(m_directory);
        }
        ::unlink(m_path.constData());  // left by a run that was killed

        const int fd = ::open(m_path.constData(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
        if (fd < 0)
        {
            return failure(m_path);
        }
        m_created = true;
        QString error;
        qsizetype done = 0;
        while (done < data.size() && error.isEmpty())
        {
            const ssize_t n = ::write(fd, data.constData() + done, size_t(data.size() - done));
            if (n > 0)
            {
                done += n;
            }
            else if (n == 0 || errno != EINTR)
            {
                error = failure(m_path);
            }
        }
        if (::close(fd) != 0 && error.isEmpty())
        {
            error = failure(m_path);
        }
        return error;
    }

    void remove()
    {
        if (m_created)
        {
            ::unlink(m_path.constData());
            ::rmdir(m_directory.constData());
            m_created = false;
        }
    }

private:
    static QString failure(const QByteArray& path)
    {
        return QFile::decodeName(path) + QStringLiteral(": ") + QString::fromLocal8Bit(std::strerror(errno));
    }

    QByteArray m_directory;
    QByteArray m_path;
    bool m_created = false;
};

QString yesNo(bool b)
{
    return b ? QStringLiteral("yes") : QStringLiteral("no");
}

}  // namespace

TnuInstallJob::TnuInstallJob(QObject* parent)
    : Calamares::CppJob(parent)
{
    setConfigurationMap(QVariantMap());
}

void TnuInstallJob::setConfigurationMap(const QVariantMap& map)
{
    m_command = Calamares::getStringList(map, "command", { "/usr/sbin/sysinstall" });
    m_directory = Calamares::getString(map, "directory", "/run/calamares-tnu");
    bool ok = false;
    m_defaults = Calamares::getSubMap(map, "settings", ok);
}

QString TnuInstallJob::prettyName() const
{
    return tr("Installing FreeTNU");
}

QString TnuInstallJob::prettyStatusMessage() const
{
    QMutexLocker lock(&m_mutex);
    return m_status.isEmpty() ? prettyName() : m_status;
}

void TnuInstallJob::report(double percent, const QString& message)
{
    {
        QMutexLocker lock(&m_mutex);
        if (!message.isEmpty())
        {
            m_status = message;
        }
    }
    emit progress(percent / 100.0);
}

QString TnuInstallJob::collect(InstallConfig& config) const
{
    auto* gs = Calamares::JobQueue::instance()->globalStorage();
    auto get = [gs](const char* key) { return gs->value(QLatin1String(key)).toString(); };

    const QString disk = get("tnu.disk");
    if (disk.isEmpty())
    {
        return tr("No disk was selected.");
    }
    const QString user = get("username");
    if (user.isEmpty())
    {
        return tr("No user name was given.");
    }

    config.add("disk", disk);
    config.add("boot", get("tnu.boot") == QLatin1String("uefi") ? "uefi" : "both");

    QString layout = get("keyboardLayout");
    const QString variant = get("keyboardVariant");
    if (layout.isEmpty())
    {
        layout = QStringLiteral("us");
    }
    config.add("keymap", consoleKeymap(layout, variant));
    config.add("xkb_layout", layout);
    config.add("xkb_variant", variant);

    // "it_IT.UTF-8", or "it_IT" when the locale page was not shown
    QString lang = Calamares::Locale::readGS(*gs, QStringLiteral("LANG"));
    if (lang.isEmpty())
    {
        lang = QStringLiteral("en_US");
    }
    if (!lang.contains(QLatin1Char('.')))
    {
        const int at = lang.indexOf(QLatin1Char('@'));
        lang.insert(at < 0 ? lang.size() : at, QStringLiteral(".UTF-8"));
    }
    config.add("lang", lang);

    const QString region = get("locationRegion");
    const QString zone = get("locationZone");
    config.add("timezone", region.isEmpty() || zone.isEmpty() ? QStringLiteral("UTC") : region + '/' + zone);

    // the users page accepts '_' in host names, sysinstall (and DNS) do not
    QString hostname = get("hostname");
    hostname.replace(QLatin1Char('_'), QLatin1Char('-'));
    while (hostname.endsWith(QLatin1Char('-')))
    {
        hostname.chop(1);
    }
    config.add("hostname", hostname.isEmpty() ? QStringLiteral("freetnu") : hostname);

    config.add("user", user);
    // ':' separates the fields of /etc/passwd
    config.add("fullname", get("fullname").replace(QLatin1Char(':'), QLatin1Char(' ')));
    QString password = Calamares::String::obscure(get("password"));  // its own inverse
    config.add("user_password", password);
    password.fill(QChar(0));
    config.add("admin", "yes");
    // empty: root cannot log in, the user administers the system with sudo
    config.add("root_password", QString());
    config.add("autologin", yesNo(!get("autoLoginUser").isEmpty()));

    const QStringList apps = gs->value(QStringLiteral("tnu.apps")).toStringList();
    config.add("apps", apps.join(QLatin1Char(',')));
    if (!get("tnu.gpuDriver").isEmpty())
    {
        config.add("gpu_driver", get("tnu.gpuDriver"));
    }
    if (!get("tnu.dgpu").isEmpty())
    {
        config.add("dgpu", get("tnu.dgpu"));
    }
    // profile=desktop, firewall=yes... (tnuinstall.conf)
    for (auto it = m_defaults.constBegin(); it != m_defaults.constEnd(); ++it)
    {
        config.add(it.key(),
                   it.value().typeId() == QMetaType::Bool ? yesNo(it.value().toBool()) : it.value().toString());
    }
    return QString();
}

JobResult TnuInstallJob::exec()
{
    InstallConfig config;
    const QString missing = collect(config);
    // nothing needs the password after this
    Calamares::JobQueue::instance()->globalStorage()->remove(QStringLiteral("password"));

    if (!missing.isEmpty())
    {
        config.wipe();
        return JobResult::error(tr("FreeTNU was not installed."), missing);
    }
    if (!config.isValid())
    {
        const QString key = config.error();
        config.wipe();
        return JobResult::error(tr("FreeTNU was not installed."),
                                tr("The setting \"%1\" contains a line break or another character that is not "
                                   "allowed. The disk was not changed.")
                                    .arg(key));
    }

    SecretFile file(m_directory, QStringLiteral("install.conf"));
    QByteArray data = config.toUtf8();
    const QString error = file.write(data);
    data.fill('\0');
    config.wipe();
    if (!error.isEmpty())
    {
        return JobResult::error(tr("FreeTNU was not installed."),
                                tr("The settings could not be saved (%1). The disk was not changed.").arg(error));
    }
    return run(file.path());
}

JobResult TnuInstallJob::run(const QString& configFile)
{
    QProcess process;
    QStringList arguments = m_command.mid(1);
    arguments << QStringLiteral("--config") << configFile << QStringLiteral("--progress");
    process.setStandardInputFile(QProcess::nullDevice());
    // one stream, so that messages stay in order for the details of an error
    process.setProcessChannelMode(QProcess::MergedChannels);
    cDebug() << "Starting" << m_command.value(0) << arguments;
    process.start(m_command.value(0), arguments);
    if (!process.waitForStarted(-1))
    {
        return JobResult::error(tr("FreeTNU was not installed."),
                                tr("The installation program %1 could not be started: %2")
                                    .arg(m_command.value(0), process.errorString()));
    }

    QString failure;
    QStringList output;
    auto handle = [&](const QByteArray& raw)
    {
        const QString line = QString::fromUtf8(raw).trimmed();
        if (line.startsWith(QLatin1String("@progress ")))
        {
            const QString rest = line.mid(10).trimmed();
            const int space = rest.indexOf(QLatin1Char(' '));
            bool ok = false;
            const double percent = (space < 0 ? rest : rest.left(space)).toDouble(&ok);
            if (ok)
            {
                const QString message = space < 0 ? QString() : rest.mid(space + 1).trimmed();
                cDebug() << "sysinstall:" << percent << message;
                report(qBound(0.0, percent, 100.0), Tnu::engineText(message));
            }
        }
        else if (line.startsWith(QLatin1String("@error")))
        {
            failure = line.mid(6).trimmed();
            cWarning() << "sysinstall:" << failure;
        }
        else if (!line.isEmpty())
        {
            cDebug() << "sysinstall:" << line;
            output << line;
            while (output.size() > 20)
            {
                output.removeFirst();
            }
        }
    };

    while (process.state() != QProcess::NotRunning)
    {
        process.waitForReadyRead(500);
        while (process.canReadLine())
        {
            handle(process.readLine());
        }
    }
    const auto rest = process.readAll().split('\n');
    for (const auto& line : rest)
    {
        handle(line);
    }

    const bool crashed = process.exitStatus() != QProcess::NormalExit;
    if (!crashed && process.exitCode() == 0 && failure.isEmpty())
    {
        return JobResult::ok();
    }

    QStringList details;
    if (!failure.isEmpty())
    {
        details << Tnu::engineText(failure);
    }
    else if (crashed)
    {
        details << tr("The installation program stopped unexpectedly.");
    }
    else
    {
        details << tr("The installation program ended with the exit status %1.").arg(process.exitCode());
    }
    if (!output.isEmpty())
    {
        details << QString() << tr("Last messages:") << output;
    }
    return JobResult::error(tr("FreeTNU was not installed."), details.join(QLatin1Char('\n')));
}
