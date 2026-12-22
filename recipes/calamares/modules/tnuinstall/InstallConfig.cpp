/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "InstallConfig.h"

void InstallConfig::add(const QString& key, const QString& value)
{
    if (value.contains(QLatin1Char('\n')) || value.contains(QLatin1Char('\r')) || value.contains(QChar(0)))
    {
        if (m_error.isEmpty())
        {
            m_error = key;
        }
        return;
    }
    m_lines.append({ key, value });
}

QByteArray InstallConfig::toUtf8() const
{
    int size = 0;
    for (const auto& l : m_lines)
    {
        size += l.first.size() + 3 * l.second.size() + 2;
    }
    QByteArray out;
    out.reserve(size);  // no reallocation leaves a copy of the password behind
    for (const auto& l : m_lines)
    {
        QByteArray value = l.second.toUtf8();
        out += l.first.toUtf8();
        out += '=';
        out += value;
        out += '\n';
        value.fill('\0');
    }
    return out;
}

void InstallConfig::wipe()
{
    for (auto& l : m_lines)
    {
        l.second.fill(QChar(0));
    }
    m_lines.clear();
}

namespace
{
struct Keymap
{
    const char* layout;
    const char* variant;
    const char* name;
};

// XKB layouts (xkeyboard-config) and FreeTNU's vt(4) keymaps. The keymap with
// dead keys ("acc") is chosen where the XKB layout has them, so that a password
// typed on the console gives the same characters as on the desktop.
const Keymap keymaps[] = {
    // layouts
    { "am", "", "am" },
    { "at", "", "de" },
    { "au", "", "us" },
    { "ba", "", "hr" },
    { "be", "", "be.acc" },
    { "bg", "", "bg.bds" },
    { "br", "", "br" },
    { "by", "", "by" },
    { "ca", "", "ca-fr" },
    { "ch", "", "ch.acc" },
    { "cz", "", "cz" },
    { "de", "", "de" },
    { "dk", "", "dk.acc" },
    { "ee", "", "ee" },
    { "es", "", "es" },
    { "fi", "", "fi" },
    { "fr", "", "fr.acc" },
    { "gb", "", "uk" },
    { "gr", "", "gr" },
    { "hr", "", "hr" },
    { "hu", "", "hu.102" },
    { "ie", "", "uk" },
    { "il", "", "il" },
    { "is", "", "is.acc" },
    { "it", "", "it" },
    { "jp", "", "jp" },
    { "kz", "", "kz.kst" },
    { "latam", "", "latinamerican.acc" },
    { "lt", "", "lt" },
    { "me", "", "hr" },
    { "mt", "", "uk" },
    { "nl", "", "nl" },
    { "no", "", "no" },
    { "pl", "", "pl" },
    { "pt", "", "pt.acc" },
    { "rs", "", "hr" },
    { "ru", "", "ru.win" },
    { "se", "", "se" },
    { "si", "", "si" },
    { "sk", "", "sk" },
    { "tr", "", "tr" },
    { "ua", "", "ua" },
    { "us", "", "us" },
    // variants
    { "at", "nodeadkeys", "de.noacc" },
    { "at", "mac", "de" },
    { "be", "nodeadkeys", "be" },
    { "be", "oss", "be" },
    { "be", "oss_latin9", "be" },
    { "be", "wang", "be" },
    { "bg", "phonetic", "bg.phonetic" },
    { "bg", "bas_phonetic", "bg.phonetic" },
    { "br", "nodeadkeys", "br.noacc" },
    { "br", "thinkpad", "br.lenovo" },
    { "ca", "eng", "us" },
    { "ca", "multix", "ca-multi" },
    { "ch", "de_nodeadkeys", "ch" },
    { "ch", "de_mac", "ch.macbook.acc" },
    { "ch", "fr", "ch-fr.acc" },
    { "ch", "fr_mac", "ch-fr.acc" },
    { "ch", "fr_nodeadkeys", "ch-fr" },
    { "de", "deadtilde", "de.acc" },
    { "de", "mac_nodeadkeys", "de.noacc" },
    { "de", "nodeadkeys", "de.noacc" },
    { "de", "ru", "ru.win" },
    { "de", "tr", "tr" },
    { "dk", "mac", "dk.macbook" },
    { "dk", "mac_nodeadkeys", "dk.macbook" },
    { "dk", "nodeadkeys", "dk" },
    { "es", "dvorak", "es.dvorak" },
    { "fr", "bepo", "fr.bepo" },
    { "fr", "bepo_afnor", "fr.bepo" },
    { "fr", "bepo_latin9", "fr.bepo" },
    { "fr", "dvorak", "fr.dvorak.acc" },
    { "fr", "latin9_nodeadkeys", "fr" },
    { "fr", "mac", "fr.macbook" },
    { "fr", "nodeadkeys", "fr" },
    { "fr", "oss_nodeadkeys", "fr" },
    { "gb", "dvorak", "uk.dvorak" },
    { "gb", "dvorakukp", "uk.dvorak" },
    { "gb", "mac", "uk.macbook" },
    { "gb", "mac_intl", "uk.macbook" },
    { "gb", "pl", "pl" },
    { "kz", "latin", "us" },
    { "latam", "dvorak", "es.dvorak" },
    { "latam", "nodeadkeys", "latinamerican" },
    { "nl", "us", "us.intl.acc" },
    { "no", "dvorak", "no.dvorak" },
    { "pl", "dvorak", "pl.dvorak" },
    { "pl", "dvorak_altquotes", "pl.dvorak" },
    { "pl", "dvorak_quotes", "pl.dvorak" },
    { "pl", "dvp", "us.dvorakp" },
    { "pt", "mac_nodeadkeys", "pt" },
    { "pt", "nodeadkeys", "pt" },
    { "ru", "legacy", "ru" },
    { "ru", "mac", "ru" },
    { "ru", "phonetic", "ru" },
    { "tr", "f", "tr.f" },
    { "tr", "ku_f", "tr.f" },
    { "ua", "crh_f", "tr.f" },
    { "us", "alt-intl", "us.intl.acc" },
    { "us", "altgr-intl", "us.acc" },
    { "us", "dvorak-l", "us.dvorakl" },
    { "us", "dvorak-r", "us.dvorakr" },
    { "us", "dvp", "us.dvorakp" },
    { "us", "intl", "us.intl.acc" },
    { "us", "mac", "us.macbook" },
    { "us", "rus", "ru.win" },
    { "us", "workman-intl", "us.intl.acc" },
};

QString find(const QString& layout, const QString& variant)
{
    for (const auto& k : keymaps)
    {
        if (layout == QLatin1String(k.layout) && variant == QLatin1String(k.variant))
        {
            return QLatin1String(k.name);
        }
    }
    return QString();
}
}  // namespace

QString consoleKeymap(const QString& layout, const QString& variant)
{
    QString name = find(layout, variant);
    if (name.isEmpty() && !variant.isEmpty())
    {
        if (variant.startsWith(QLatin1String("colemak_dh")))
        {
            name = QStringLiteral("colemak-dh.acc");
        }
        else if (variant.startsWith(QLatin1String("colemak")))
        {
            name = QStringLiteral("colemak.acc");
        }
        else if (variant.contains(QLatin1String("dvorak")) && !variant.contains(QLatin1String("phonetic")))
        {
            name = QStringLiteral("us.dvorak");
        }
        else if (variant == QLatin1String("us"))
        {
            name = QStringLiteral("us");
        }
        else
        {
            name = find(layout, QString());
        }
    }
    return name.isEmpty() ? QStringLiteral("us") : name;
}
