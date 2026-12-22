/* Test of the configuration file writer and of the console keymap table.
 *
 *     configtest check                 writer
 *     configtest keymap LAYOUT VARIANT prints the console keymap
 *     configtest keymaps               the same for lines of LAYOUT<TAB>VARIANT
 *
 * SPDX-FileCopyrightText: 2026 The FreeTNU project
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "InstallConfig.h"

#include <QFile>

#include <cstdio>

static int failures = 0;

static void check(bool ok, const char* what)
{
    std::printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
    failures += ok ? 0 : 1;
}

int main(int argc, char** argv)
{
    if (argc == 4)
    {
        std::puts(consoleKeymap(QString::fromUtf8(argv[2]), QString::fromUtf8(argv[3])).toUtf8().constData());
        return 0;
    }
    if (argc == 2 && QByteArray(argv[1]) == "keymaps")
    {
        QFile in;
        if (!in.open(stdin, QIODevice::ReadOnly))
        {
            return 1;
        }
        const auto lines = QString::fromUtf8(in.readAll()).split('\n', Qt::SkipEmptyParts);
        for (const auto& line : lines)
        {
            std::puts(consoleKeymap(line.section('\t', 0, 0), line.section('\t', 1, 1)).toUtf8().constData());
        }
        return 0;
    }

    InstallConfig c;
    c.add("user", "ada");
    c.add("user_password", QString::fromUtf8(" #a=b \"q\" 'x' \\n é, "));
    check(c.isValid(), "special characters are accepted");
    check(c.toUtf8() == "user=ada\nuser_password= #a=b \"q\" 'x' \\n é, \n", "values are written unchanged");
    c.wipe();
    check(c.toUtf8().isEmpty(), "wipe");

    for (const QString& bad : { QStringLiteral("a\nroot_password=x"), QStringLiteral("a\r"), QString("a") + QChar(0) })
    {
        InstallConfig d;
        d.add("fullname", bad);
        d.add("user", "ada");
        check(!d.isValid() && d.error() == "fullname", "a line break or a NUL is refused");
        check(d.toUtf8() == "user=ada\n", "and is not written");
    }
    return failures ? 1 : 0;
}
