/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuInstallJob.h"

#include "InstallConfig.h"

#include "../tnucommon/Disk.h"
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
#include <QStandardPaths>

#include <cerrno>
#include <cstring>

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

using Calamares::JobResult;

CALAMARES_PLUGIN_FACTORY_DEFINITION(TnuInstallJobFactory, registerPlugin<TnuInstallJob>();)

/** A directory only its owner can enter, with the files of one installation:
 *
 *     install.conf   the configuration, with the password of the user
 *     output         what sysinstall prints
 *     pid            the process that waits for sysinstall (see run())
 *
 * The files are created with O_EXCL and mode 0600; the destructor removes all.
 */
class SecretDirectory
{
public:
    explicit SecretDirectory(const QString& path)
        : m_path(QFile::encodeName(path))
    {
    }

    ~SecretDirectory()
    {
        if (m_created)
        {
            clean();
            ::rmdir(m_path.constData());
        }
    }

    QString path() const { return QFile::decodeName(m_path); }
    QString config() const { return path() + QStringLiteral("/install.conf"); }
    QString output() const { return path() + QStringLiteral("/output"); }

    /// Makes the directory and its files. Returns an empty string, or what went wrong
    QString create(const QByteArray& config)
    {
        if (::mkdir(m_path.constData(), 0700) != 0 && errno != EEXIST)
        {
            return failure(m_path);
        }
        // somebody else's directory (or a link to one) is not a safe place
        struct stat st;
        if (::lstat(m_path.constData(), &st) != 0)
        {
            return failure(m_path);
        }
        if (!S_ISDIR(st.st_mode) || st.st_uid != ::geteuid())
        {
            errno = EPERM;
            return failure(m_path);
        }
        if (::chmod(m_path.constData(), 0700) != 0)
        {
            return failure(m_path);
        }
        m_created = true;
        clean();  // left by a run that was killed
        const QString error = write(m_path + "/install.conf", config);
        return error.isEmpty() ? write(m_path + "/output", QByteArray()) : error;
    }

private:
    void clean() const
    {
        for (const char* name : { "/install.conf", "/output", "/pid" })
        {
            ::unlink((m_path + name).constData());
        }
    }

    static QString write(const QByteArray& path, const QByteArray& data)
    {
        const int fd = ::open(path.constData(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
        if (fd < 0)
        {
            return failure(path);
        }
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
                error = failure(path);
            }
        }
        if (::close(fd) != 0 && error.isEmpty())
        {
            error = failure(path);
        }
        return error;
    }

    static QString failure(const QByteArray& path)
    {
        return QFile::decodeName(path) + QStringLiteral(": ") + QString::fromLocal8Bit(std::strerror(errno));
    }

    QByteArray m_path;
    bool m_created = false;
};

namespace
{

/** Waits for sysinstall in Calamares' place, in a session of its own. If
 * Calamares is gone by then (the user logged out, the compositor crashed), the
 * password still does not stay on the live system. The launcher looks at `pid`
 * and does not start a second installation meanwhile.
 */
const char waiter[] = "dir=$1; shift\n"
                      "echo $$ > \"$dir/pid\"\n"
                      "\"$@\"\n"
                      "status=$?\n"
                      "rm -f \"$dir/install.conf\" \"$dir/pid\"\n"
                      "exit $status\n";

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
    m_listCommand = Calamares::getStringList(map, "listCommand", { "/usr/sbin/sysinstall", "--list", "--tsv" });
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
    if (const QString place = get("tnu.place"); !place.isEmpty())
    {
        config.add("place", place);
    }
    config.add("boot", get("tnu.boot") == QLatin1String("uefi") ? "uefi" : "both");

    QString layout = get("keyboardLayout");
    const QString variant = get("keyboardVariant");
    if (layout.isEmpty())
    {
        layout = QStringLiteral("us");
    }
    config.add("keymap", consoleKeymap(layout, variant));
    // A layout without Latin letters is the second of two, exactly as Calamares
    // set it on the live desktop: the user name and the password were typed with
    // the first, and must be typed again after the installation.
    const QString latin = get("keyboardAdditionalLayout");
    if (latin.isEmpty())
    {
        config.add("xkb_layout", layout);
        config.add("xkb_variant", variant);
    }
    else
    {
        const QString latinVariant = get("keyboardAdditionalVariant");
        const QString group = get("keyboardGroupSwitcher");
        config.add("xkb_layout", latin + ',' + layout);
        config.add("xkb_variant",
                   latinVariant.isEmpty() && variant.isEmpty() ? QString() : latinVariant + ',' + variant);
        config.add("xkb_options", group.isEmpty() ? QStringLiteral("grp:alt_shift_toggle") : group);
    }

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

QString TnuInstallJob::checkDisk() const
{
    auto* gs = Calamares::JobQueue::instance()->globalStorage();
    const QStringList chosen = gs->value(QStringLiteral("tnu.diskIdentity")).toStringList();
    const QString device = gs->value(QStringLiteral("tnu.disk")).toString();

    QProcess list;
    list.setStandardInputFile(QProcess::nullDevice());
    list.start(m_listCommand.value(0), m_listCommand.mid(1));
    const bool done = list.waitForFinished(60000);
    if (!done || list.exitStatus() != QProcess::NormalExit || list.exitCode() != 0)
    {
        cWarning() << "Listing the disks failed:" << list.errorString() << list.readAllStandardError();
        return tr("The disk %1 could not be checked before the installation. The disk was not changed.").arg(device);
    }
    const auto disks = Tnu::parseDisks(Tnu::parseTsv(QString::fromUtf8(list.readAllStandardOutput())));
    const Tnu::Disk* now = Tnu::findDisk(disks, gs->value(QStringLiteral("tnu.diskKey")).toString());
    if (!now || !now->usable || now->identity() != chosen)
    {
        cWarning() << "The chosen disk was" << chosen << "and is" << (now ? now->identity() : QStringList());
        return tr("%1 is not the disk you chose any more: a disk was connected, removed or changed in the meantime. "
                  "No disk was changed. Start the installer again and choose the disk.")
            .arg(device);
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

    const QString changed = checkDisk();
    if (!changed.isEmpty())
    {
        config.wipe();
        return JobResult::error(tr("FreeTNU was not installed."), changed);
    }

    SecretDirectory files(m_directory);
    QByteArray data = config.toUtf8();
    const QString error = files.create(data);
    data.fill('\0');
    config.wipe();
    if (!error.isEmpty())
    {
        return JobResult::error(tr("FreeTNU was not installed."),
                                tr("The settings could not be saved (%1). The disk was not changed.").arg(error));
    }
    return run(files);
}

JobResult TnuInstallJob::run(const SecretDirectory& files)
{
    const QString program = m_command.value(0);
    if (QStandardPaths::findExecutable(program).isEmpty())
    {
        return JobResult::error(tr("FreeTNU was not installed."),
                                tr("The installation program %1 could not be started: %2")
                                    .arg(program, QString::fromLocal8Bit(std::strerror(ENOENT))));
    }

    QProcess process;
    QStringList arguments { "-c", QString::fromLatin1(waiter), "tnuinstall", files.path() };
    arguments << m_command << QStringLiteral("--config") << files.config() << QStringLiteral("--progress");
    process.setStandardInputFile(QProcess::nullDevice());
    // One stream, so that messages stay in order for the details of an error. It
    // goes to a file and not to a pipe: without a reader, the next message to a
    // pipe would kill sysinstall in the middle of its work.
    process.setProcessChannelMode(QProcess::MergedChannels);
    process.setStandardOutputFile(files.output());
    // the end of the user's session is not the end of the installation
    process.setUnixProcessParameters(QProcess::UnixProcessFlag::CreateNewSession);
    cDebug() << "Starting" << m_command << arguments.mid(arguments.size() - 3);
    process.start(QStringLiteral("/bin/sh"), arguments);
    if (!process.waitForStarted(-1))
    {
        return JobResult::error(
            tr("FreeTNU was not installed."),
            tr("The installation program %1 could not be started: %2").arg(program, process.errorString()));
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

    QFile stream(files.output());
    if (!stream.open(QIODevice::ReadOnly | QIODevice::Unbuffered))
    {
        cWarning() << "The progress cannot be shown:" << stream.errorString();
    }
    QByteArray pending;
    auto readOutput = [&]
    {
        for (QByteArray part = stream.read(65536); !part.isEmpty(); part = stream.read(65536))
        {
            pending += part;
        }
        for (auto end = pending.indexOf('\n'); end >= 0; end = pending.indexOf('\n'))
        {
            handle(pending.left(end));
            pending.remove(0, end + 1);
        }
    };
    while (process.state() != QProcess::NotRunning)
    {
        process.waitForFinished(200);
        readOutput();
    }
    readOutput();
    handle(pending);

    // the shell tells a signal with an exit status above 128
    const bool crashed = process.exitStatus() != QProcess::NormalExit || process.exitCode() > 128;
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
