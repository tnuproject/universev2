/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Runs one of FreeTNU's tools with --tsv in the background and hands its
 * rows (tab separated fields, one record per line) to a callback.
 */
#ifndef TNUCOMMON_TSV_H
#define TNUCOMMON_TSV_H

#include <QCoreApplication>
#include <QList>
#include <QObject>
#include <QProcess>
#include <QRegularExpression>
#include <QStringList>
#include <QTimer>

#include <functional>
#include <memory>

namespace Tnu
{

struct TsvResult
{
    bool ok = false;
    QString error;  // empty when ok
    QList<QStringList> rows;
};

/// Splits the output of a `--tsv` command; empty fields are kept.
inline QList<QStringList> parseTsv(const QString& text)
{
    QList<QStringList> rows;
    const auto lines = text.split(QLatin1Char('\n'));
    for (QString line : lines)
    {
        while (line.endsWith(QLatin1Char('\r')))
        {
            line.chop(1);
        }
        if (!line.trimmed().isEmpty() && !line.startsWith(QLatin1Char('#')))
        {
            rows.append(line.split(QLatin1Char('\t')));
        }
    }
    return rows;
}

/// Field @p n of @p row, or an empty string; "-" stands for "nothing".
inline QString field(const QStringList& row, int n)
{
    const QString f = row.value(n).trimmed();
    return f == QLatin1String("-") ? QString() : f;
}

inline bool isYes(const QString& s)
{
    return s.compare(QLatin1String("yes"), Qt::CaseInsensitive) == 0;
}

/** Text that comes from FreeTNU's tools (reasons, progress messages).
 *
 * It is English. The messages we know are listed in EngineMessages.h and
 * translated in the branding's .ts files (context "TnuEngine"); anything else
 * is shown unchanged. The name of a device or of a driver branch is written
 * %1 there, and remarks in parentheses at the end can be missing.
 */
inline QString engineText(const QString& s)
{
    auto translated = [](const QString& m) { return QCoreApplication::translate("TnuEngine", m.toUtf8().constData()); };
    if (s.isEmpty() || translated(s) != s)
    {
        return s.isEmpty() ? s : translated(s);
    }
    static const QRegularExpression variable(QStringLiteral("/dev/[A-Za-z0-9_/-]+|(?<=\\(branch )[^)]+"));
    static const QRegularExpression remark(QStringLiteral("\\s*\\([^()]*\\)\\.?$"));
    QString name = variable.match(s).captured();
    name.replace(QLatin1String("or later"), translated(QStringLiteral("or later")));
    QString generic = s;
    generic.replace(variable, QStringLiteral("%1"));
    for (int i = 0; i < 2; ++i)
    {
        const QString t = translated(generic);
        if (t != generic)
        {
            return t.contains(QLatin1String("%1")) ? t.arg(name) : t;
        }
        generic.remove(remark);
    }
    return s;
}

/** Starts @p command (program and arguments) and calls @p done exactly once
 * in the GUI thread, unless @p owner is destroyed first.
 */
inline void runTsv(QObject* owner,
                   const QStringList& command,
                   std::function<void(const TsvResult&)> done,
                   int timeoutMs = 60000)
{
    auto* process = new QProcess(owner);
    auto finished = std::make_shared<bool>(false);
    auto finish = [process, finished, done](const TsvResult& r)
    {
        if (!*finished)
        {
            *finished = true;
            process->deleteLater();
            done(r);
        }
    };

    if (command.isEmpty())
    {
        QTimer::singleShot(0, process, [finish] { finish({ false, QStringLiteral("no command"), {} }); });
        return;
    }

    QObject::connect(process,
                     &QProcess::errorOccurred,
                     process,
                     [process, finish](QProcess::ProcessError e)
                     {
                         if (e == QProcess::FailedToStart)
                         {
                             finish({ false, process->program() + QStringLiteral(": ") + process->errorString(), {} });
                         }
                     });
    QObject::connect(process,
                     &QProcess::finished,
                     process,
                     [process, finish](int code, QProcess::ExitStatus status)
                     {
                         TsvResult r;
                         r.ok = status == QProcess::NormalExit && code == 0;
                         if (r.ok)
                         {
                             r.rows = parseTsv(QString::fromUtf8(process->readAllStandardOutput()));
                         }
                         else
                         {
                             r.error = QString::fromUtf8(process->readAllStandardError()).trimmed();
                             if (r.error.isEmpty())
                             {
                                 r.error = QStringLiteral("%1: exit status %2").arg(process->program()).arg(code);
                             }
                         }
                         finish(r);
                     });
    QTimer::singleShot(timeoutMs, process, [process] { process->kill(); });

    process->setStandardInputFile(QProcess::nullDevice());
    process->start(command.first(), command.mid(1));
}

}  // namespace Tnu

#endif
