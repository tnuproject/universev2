/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 *
 * A disk, as `sysinstall --list --tsv` describes it. The page where the user
 * chooses it and the job that starts the installation use the same rules to
 * tell whether a disk is still the one that was chosen: the kernel gives the
 * name of a disk that was unplugged to the next one that is plugged in, so a
 * name alone does not say which disk it is.
 */
#ifndef TNUCOMMON_DISK_H
#define TNUCOMMON_DISK_H

#include "Tsv.h"

#include <QList>
#include <QString>
#include <QStringList>

namespace Tnu
{

struct Disk
{
    QString device;
    qint64 bytes = 0;
    QString kind;
    QString model;
    bool usable = false;
    QString reason;
    QStringList contents;
    QString serial;  // empty when sysinstall does not tell it

    QString title() const { return model.isEmpty() ? device : model; }

    /// Everything that must not change between the choice and the installation
    QStringList identity() const
    {
        return { device, QString::number(bytes), kind, model, serial, contents.join(QLatin1Char(',')) };
    }

    /// Nothing but the name and the contents tells these two apart
    bool looksLike(const Disk& other) const
    {
        return serial.isEmpty() && other.serial.isEmpty() && bytes == other.bytes && model == other.model;
    }
};

/// Rows of: dev bytes sector kind model usable reason parts [serial]
inline QList<Disk> parseDisks(const QList<QStringList>& rows)
{
    QList<Disk> disks;
    for (const auto& row : rows)
    {
        Disk d;
        d.device = field(row, 0);
        d.bytes = field(row, 1).toLongLong();
        d.kind = field(row, 3);
        d.model = field(row, 4);
        d.usable = isYes(field(row, 5));
        d.reason = field(row, 6);
        const auto parts = field(row, 7).split(QLatin1Char(','), Qt::SkipEmptyParts);
        for (const auto& p : parts)
        {
            d.contents << p.trimmed();
        }
        d.serial = field(row, 8);
        if (!d.device.isEmpty())
        {
            disks << d;
        }
    }
    return disks;
}

inline const Disk* findDisk(const QList<Disk>& disks, const QString& device)
{
    for (const auto& d : disks)
    {
        if (!device.isEmpty() && d.device == device)
        {
            return &d;
        }
    }
    return nullptr;
}

/// Another disk of the list can be mistaken for @p disk
inline bool hasTwin(const QList<Disk>& disks, const Disk& disk)
{
    for (const auto& d : disks)
    {
        if (d.device != disk.device && d.looksLike(disk))
        {
            return true;
        }
    }
    return false;
}

}  // namespace Tnu

#endif
