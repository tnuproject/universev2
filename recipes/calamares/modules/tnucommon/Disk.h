/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 *
 * A disk, or a place on one beside what is there, as `sysinstall --list --tsv
 * --places` describes it. The page where the user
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
    QString place;   // empty: the whole disk; free:MIB, shrink:/dev/sda2, /dev/sda2
    qint64 least = 0;  // shrink: what FreeTNU needs; bytes is what it can get

    bool whole() const { return place.isEmpty(); }
    bool isFree() const { return place.startsWith(QLatin1String("free:")); }
    bool isShrink() const { return place.startsWith(QLatin1String("shrink:")); }

    /// What the choice is remembered by
    QString key() const { return whole() ? device : device + QLatin1Char(' ') + place; }

    QString title() const { return model.isEmpty() ? device : model; }

    /// Everything that must not change between the choice and the installation
    QStringList identity() const
    {
        return { device, QString::number(bytes), kind, model, serial, contents.join(QLatin1Char(',')), place };
    }

    /// Nothing but the name and the contents tells these two apart
    bool looksLike(const Disk& other) const
    {
        return whole() && other.whole() && serial.isEmpty() && other.serial.isEmpty() && bytes == other.bytes && model == other.model;
    }
};

/// Rows of: dev bytes sector kind model usable reason parts [serial [place [least]]]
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
        d.serial = field(row, 8) == QLatin1String("-") ? QString() : field(row, 8);
        d.place = field(row, 9);
        d.least = field(row, 10).toLongLong();
        if (!d.device.isEmpty())
        {
            disks << d;
        }
    }
    return disks;
}

inline const Disk* findDisk(const QList<Disk>& disks, const QString& key)
{
    for (const auto& d : disks)
    {
        if (!key.isEmpty() && d.key() == key)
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
