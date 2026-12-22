/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef INSTALLCONFIG_H
#define INSTALLCONFIG_H

#include <QByteArray>
#include <QList>
#include <QPair>
#include <QString>

/** The configuration file of `sysinstall --config` (section 4 of FreeTNU's
 * docs/design/editions-contract.md): `key=value` lines. Everything after the
 * first '=' belongs to the value, unchanged.
 */
class InstallConfig
{
public:
    /** Adds a line. A value that does not fit in one line (it contains a
     * newline, a carriage return or a NUL) is refused: error() names the key.
     */
    void add(const QString& key, const QString& value);

    bool isValid() const { return m_error.isEmpty(); }
    /// The key of the first refused value
    QString error() const { return m_error; }

    QByteArray toUtf8() const;
    /// Overwrites the values in memory
    void wipe();

private:
    QList<QPair<QString, QString>> m_lines;
    QString m_error;
};

/** Name of the FreeTNU console keymap (/usr/share/vt/keymaps/NAME.kbd) for an
 * XKB layout and variant. Layouts without one use "us".
 */
QString consoleKeymap(const QString& layout, const QString& variant);

#endif
