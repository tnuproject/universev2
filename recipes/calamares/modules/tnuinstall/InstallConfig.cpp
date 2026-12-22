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
// typed on the console gives the same characters as on the desktop. That is
// tested for the letters of every layout by tests/keymaps.py. Layouts that are
// used together with "us" (see TnuInstallJob::collect) need a keymap with the
// letters of "us": the password was typed with those.
const Keymap keymaps[] = {
    // layouts
    { "al", "", "hr" },
    { "am", "", "am" },
    { "at", "", "de" },
    { "au", "", "us" },
    { "ba", "", "hr" },
    { "be", "", "be.acc" },
    { "bg", "", "bg.bds" },
    { "br", "", "br" },
    { "by", "", "by" },
    { "ca", "", "ca-fr" },
    { "cd", "", "fr" },
    { "ch", "", "ch.acc" },
    { "cz", "", "centraleuropean" },
    { "de", "", "de" },
    { "dk", "", "dk.acc" },
    { "dz", "", "fr" },
    { "ee", "", "ee" },
    { "es", "", "es" },
    { "fi", "", "fi" },
    { "fo", "", "dk.acc" },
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
    { "ml", "", "fr.acc" },
    { "mt", "", "uk" },
    { "nl", "", "nl" },
    { "no", "", "no" },
    { "pl", "", "pl" },
    { "pt", "", "pt.acc" },
    { "ru", "", "ru.win" },
    { "se", "", "se" },
    { "si", "", "si" },
    { "sk", "", "centraleuropean" },
    { "sn", "", "fr.acc" },
    { "tg", "", "fr.acc" },
    { "tr", "", "tr" },
    { "ua", "", "ua" },
    { "us", "", "us" },
    // variants
    { "al", "plisi", "us" },
    { "al", "veqilharxhi", "us" },
    { "at", "mac", "de" },
    { "at", "nodeadkeys", "de.noacc" },
    { "ba", "unicodeus", "us" },
    { "ba", "us", "us" },
    { "be", "nodeadkeys", "be" },
    { "be", "oss", "be" },
    { "be", "oss_latin9", "be" },
    { "be", "wang", "be" },
    { "bg", "bas_phonetic", "bg.phonetic" },
    { "bg", "phonetic", "bg.phonetic" },
    { "br", "nodeadkeys", "br.noacc" },
    { "br", "thinkpad", "br.lenovo" },
    { "ca", "eng", "us" },
    { "ca", "multix", "ca-multi" },
    { "ch", "de_mac", "ch.macbook.acc" },
    { "ch", "de_nodeadkeys", "ch" },
    { "ch", "fr", "ch-fr.acc" },
    { "ch", "fr_mac", "ch-fr.acc" },
    { "ch", "fr_nodeadkeys", "ch-fr" },
    { "cm", "azerty", "fr" },
    { "cm", "french", "fr.acc" },
    { "cz", "bksl", "centraleuropean" },
    { "cz", "qwerty", "cz" },
    { "cz", "qwerty-mac", "cz" },
    { "cz", "qwerty_bksl", "cz" },
    { "cz", "rus", "cz" },
    { "cz", "winkeys", "centraleuropean" },
    { "cz", "winkeys-qwerty", "cz" },
    { "de", "deadtilde", "de.acc" },
    { "de", "dsb", "us.intl.acc" },
    { "de", "dsb_qwertz", "de" },
    { "de", "mac_nodeadkeys", "de.noacc" },
    { "de", "nodeadkeys", "de.noacc" },
    { "de", "qwerty", "us.intl.acc" },
    { "de", "ru", "de" },
    { "de", "tr", "de" },
    { "dk", "dvorak", "no.dvorak" },
    { "dk", "mac", "dk.macbook" },
    { "dk", "mac_nodeadkeys", "dk.macbook" },
    { "dk", "nodeadkeys", "dk" },
    { "dz", "azerty-deadkeys", "fr.acc" },
    { "dz", "qwerty-gb-deadkeys", "uk" },
    { "dz", "qwerty-us-deadkeys", "us.intl.acc" },
    { "es", "dvorak", "es.dvorak" },
    { "fo", "nodeadkeys", "dk" },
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
    { "hr", "unicodeus", "us" },
    { "hr", "us", "us" },
    { "jp", "dvorak", "us" },
    { "kz", "latin", "us" },
    { "latam", "dvorak", "es.dvorak" },
    { "latam", "nodeadkeys", "latinamerican" },
    { "ml", "us-intl", "us.intl.acc" },
    { "ml", "us-mac", "us" },
    { "mt", "alt-us", "us" },
    { "mt", "us", "us" },
    { "nl", "mac", "us" },
    { "nl", "us", "us" },
    { "no", "dvorak", "no.dvorak" },
    { "pl", "dvorak", "pl.dvorak" },
    { "pl", "dvorak_altquotes", "pl.dvorak" },
    { "pl", "dvorak_quotes", "pl.dvorak" },
    { "pl", "dvp", "us.dvorakp" },
    { "pl", "qwertz", "hr" },
    { "pl", "ru_phonetic_dvorak", "pl.dvorak" },
    { "pt", "mac_nodeadkeys", "pt" },
    { "pt", "nodeadkeys", "pt" },
    { "ro", "winkeys", "hr" },
    { "ru", "legacy", "ru" },
    { "ru", "mac", "ru" },
    { "ru", "phonetic", "ru" },
    { "se", "dvorak", "no.dvorak" },
    { "se", "svdvorak", "no.dvorak" },
    { "si", "us", "us" },
    { "sk", "bksl", "centraleuropean" },
    { "sk", "qwerty", "sk" },
    { "sk", "qwerty_bksl", "sk" },
    { "tr", "alt", "us" },
    { "tr", "f", "tr.f" },
    { "tr", "ku_alt", "us" },
    { "tr", "ku_f", "tr.f" },
    { "us", "alt-intl", "us.intl.acc" },
    { "us", "altgr-intl", "us.acc" },
    { "us", "dvorak-l", "us.dvorakl" },
    { "us", "dvorak-r", "us.dvorakr" },
    { "us", "dvp", "us.dvorakp" },
    { "us", "intl", "us.intl.acc" },
    { "us", "mac", "us.macbook" },
    { "us", "rus", "us" },
    { "us", "workman-intl", "us.intl.acc" },
    { "vn", "fr", "fr.acc" },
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
        else if (layout == QLatin1String("hu") && variant.contains(QLatin1String("qwerty")))
        {
            name = QStringLiteral("hu.101");  // hu.102 is QWERTZ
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
