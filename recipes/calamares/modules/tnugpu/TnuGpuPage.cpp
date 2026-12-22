/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuGpuPage.h"

#include "../tnucommon/ChoiceCard.h"
#include "../tnucommon/Tsv.h"

#include "GlobalStorage.h"
#include "utils/Logger.h"
#include "utils/Retranslator.h"

#include <QButtonGroup>
#include <QFile>

#include <algorithm>

bool TnuGpuPage::Gpu::usable() const
{
    return std::any_of(drivers.begin(), drivers.end(), [](const Driver& d) { return d.usable; });
}

/// "NVIDIA Ampere GA107 (GeForce RTX 3050)"
QString TnuGpuPage::Gpu::label() const
{
    if (pci.isEmpty() || name.isEmpty())
    {
        return Tnu::engineText(name);
    }
    const QString v = vendor.compare(QLatin1String("intel"), Qt::CaseInsensitive) == 0 ? QStringLiteral("Intel")
                                                                                       : vendor.toUpper();
    return v.isEmpty() || v == QLatin1String("OTHER") || name.contains(v, Qt::CaseInsensitive) ? name
                                                                                               : v + ' ' + name;
}

TnuGpuPage::TnuGpuPage(QWidget* parent)
    : QWidget(parent)
    , m_title(Tnu::pageLabel("tnuTitle", this))
    , m_subtitle(Tnu::pageLabel("tnuSubtitle", this))
    , m_list(new Tnu::CardList(this))
{
    auto* layout = new QVBoxLayout(this);
    layout->addWidget(m_title);
    layout->addWidget(m_subtitle);
    layout->addWidget(m_list, 1);
    CALAMARES_RETRANSLATE_SLOT(&TnuGpuPage::retranslate);
}

void TnuGpuPage::setCommand(const QStringList& command)
{
    m_command = command.isEmpty() ? QStringList { "invidio", "drivers", "--tsv" } : command;
}

void TnuGpuPage::setHardwareFile(const QString& path)
{
    m_hardwareFile = path;
}

void TnuGpuPage::activate()
{
    // graphics processors do not come and go: one successful look is enough
    if (m_started)
    {
        return;
    }
    m_started = true;
    m_loading = true;
    emit readyChanged(false);
    rebuild();
    Tnu::runTsv(this,
                m_command,
                [this](const Tnu::TsvResult& r)
                {
                    m_loading = false;
                    m_started = r.ok;
                    m_error = r.ok ? QString() : r.error;
                    if (!r.ok)
                    {
                        cWarning() << "Detecting the graphics hardware failed:" << r.error;
                    }
                    read(r.rows);
                    m_choice = preselection();
                    const int second = discrete();
                    m_powerOff = second >= 0 && !m_gpus.at(second).usable();
                    rebuild();
                    emit readyChanged(true);
                });
}

void TnuGpuPage::read(const QList<QStringList>& rows)
{
    m_gpus.clear();
    for (const auto& row : rows)
    {
        // pci vendor name driver title state packages reason
        const QString pci = Tnu::field(row, 0);
        auto it = std::find_if(m_gpus.begin(), m_gpus.end(), [&pci](const Gpu& g) { return g.pci == pci; });
        if (it == m_gpus.end())
        {
            Gpu g;
            g.pci = pci;
            g.vendor = Tnu::field(row, 1);
            g.name = Tnu::field(row, 2);
            m_gpus << g;
            it = m_gpus.end() - 1;
        }
        Driver d;
        d.id = Tnu::field(row, 3);
        d.title = Tnu::field(row, 4);
        const QString state = Tnu::field(row, 5);
        d.recommended = state == QLatin1String("recommended");
        d.usable = d.recommended || state == QLatin1String("available");
        d.reason = Tnu::field(row, 7);
        if (!d.id.isEmpty())
        {
            it->drivers << d;
        }
    }

    // the processor of the display comes first, if the kernel tells it:
    // gpu: 00:02.0 vendor=intel ... boot_display=1 ...
    QFile file(m_hardwareFile);
    if (!m_hardwareFile.isEmpty() && file.open(QIODevice::ReadOnly))
    {
        const auto lines = QString::fromUtf8(file.readAll()).split('\n');
        for (const auto& line : lines)
        {
            const auto words = line.split(' ', Qt::SkipEmptyParts);
            if (words.value(0) == QLatin1String("gpu:") && words.contains(QLatin1String("boot_display=1")))
            {
                for (auto& g : m_gpus)
                {
                    g.display = g.display || g.pci == words.value(1);
                }
            }
        }
        std::stable_partition(m_gpus.begin(), m_gpus.end(), [](const Gpu& g) { return g.display; });
    }

    // a driver for several processors is one choice
    QStringList seen;
    for (auto& g : m_gpus)
    {
        QStringList mine;
        for (const auto& d : std::as_const(g.drivers))
        {
            mine << d.id;
        }
        g.drivers.removeIf([&seen](const Driver& d) { return d.usable && seen.contains(d.id); });
        seen << mine;
    }
}

TnuGpuPage::Choice TnuGpuPage::preselection() const
{
    Choice first;
    for (int g = 0; g < m_gpus.size(); ++g)
    {
        const auto& drivers = m_gpus.at(g).drivers;
        for (int d = 0; d < drivers.size(); ++d)
        {
            if (drivers.at(d).recommended)
            {
                return { g, d };
            }
            if (drivers.at(d).usable && !first.isValid())
            {
                first = { g, d };
            }
        }
    }
    return first;
}

/** The secondary, discrete graphics processor of a computer with two (a
 * laptop with NVIDIA Optimus or similar), or -1. The one that drives the
 * display is not secondary.
 */
int TnuGpuPage::discrete() const
{
    auto is = [this](int i, const char* vendor)
    { return m_gpus.at(i).vendor.compare(QLatin1String(vendor), Qt::CaseInsensitive) == 0; };
    // the first one drives the display, or is taken for it
    for (int i = 1; i < m_gpus.size(); ++i)
    {
        const bool integrated = is(0, "intel") || is(0, "amd");
        if (!m_gpus.at(i).display && integrated && (is(i, "nvidia") || (is(i, "amd") && is(0, "intel"))))
        {
            return i;
        }
    }
    return -1;
}

void TnuGpuPage::rebuild()
{
    m_powerCard = nullptr;
    m_list->clear();
    delete m_group;
    m_group = new QButtonGroup(this);

    if (m_loading)
    {
        m_list->addText(tr("Detecting the graphics hardware…"), "tnuPlaceholder");
        return;
    }
    if (m_gpus.isEmpty())
    {
        m_list->addText(tr("No graphics processor was detected. FreeTNU will use the standard display driver, which "
                           "works on every computer."),
                        "tnuPlaceholder");
        return;
    }

    for (int g = 0; g < m_gpus.size(); ++g)
    {
        const auto& gpu = m_gpus.at(g);
        const QString name = gpu.label();
        m_list->addText(gpu.pci.isEmpty() ? name.toHtmlEscaped()
                                          : QStringLiteral("%1 <small>(PCI %2)</small>")
                                                .arg(name.toHtmlEscaped(), gpu.pci.toHtmlEscaped()),
                        "tnuHeading");
        for (int d = 0; d < gpu.drivers.size(); ++d)
        {
            const auto& driver = gpu.drivers.at(d);
            auto* card = new Tnu::ChoiceCard(Tnu::ChoiceCard::Radio, Tnu::engineText(driver.title.isEmpty() ? driver.id : driver.title));
            m_group->addButton(card->button());
            if (driver.usable)
            {
                card->addLine(Tnu::engineText(driver.reason));
                if (driver.recommended)
                {
                    card->setTrailing(tr("Recommended"));
                }
                card->button()->setChecked(m_choice.gpu == g && m_choice.driver == d);
                connect(card->button(),
                        &QAbstractButton::toggled,
                        this,
                        [this, g, d](bool on)
                        {
                            if (on)
                            {
                                m_choice = { g, d };
                                updatePowerOff();
                            }
                        });
            }
            else
            {
                card->setTrailing(tr("Not supported"));
                card->setUnusable(driver.reason.isEmpty() ? tr("This driver does not work on FreeTNU")
                                                          : Tnu::engineText(driver.reason));
            }
            m_list->add(card);
        }
        if (gpu.drivers.isEmpty() && g == 0)
        {
            m_list->addText(tr("There is no driver for this graphics processor."), "tnuPlaceholder");
        }
        if (g == discrete())
        {
            m_powerCard = new Tnu::ChoiceCard(Tnu::ChoiceCard::Check, tr("Turn %1 off").arg(name));
            m_powerCard->button()->setObjectName(QStringLiteral("tnuGpuPowerOff"));
            m_powerCard->addLine(
                gpu.usable()
                    ? tr("The computer has another graphics processor. Turning this one off saves power.")
                    : tr("No driver can use it: turning it off saves power and keeps the computer cooler. The "
                         "display uses the other graphics processor."));
            m_powerCard->button()->setChecked(m_powerOff);
            connect(
                m_powerCard->button(), &QAbstractButton::toggled, this, [this](bool on) { m_powerOff = on; });
            m_list->add(m_powerCard);
        }
    }
    updatePowerOff();
}

/// The processor whose driver is chosen cannot be turned off
void TnuGpuPage::updatePowerOff()
{
    if (!m_powerCard)
    {
        return;
    }
    const bool inUse = m_choice.isValid() && m_choice.gpu == discrete();
    if (inUse)
    {
        m_powerCard->button()->setChecked(false);
    }
    m_powerCard->button()->setEnabled(!inUse);
}

void TnuGpuPage::retranslate()
{
    m_title->setText(tr("Graphics"));
    m_subtitle->setText(tr("The recommended driver is already selected. You can change it later with the "
                           "<i>invidio</i> command."));
    rebuild();
}

QString TnuGpuPage::summary() const
{
    QStringList l;
    if (m_choice.isValid())
    {
        const auto& gpu = m_gpus.at(m_choice.gpu);
        const auto& driver = gpu.drivers.at(m_choice.driver);
        l << tr("Display driver: %1").arg(Tnu::engineText(driver.title.isEmpty() ? driver.id : driver.title).toHtmlEscaped());
    }
    else
    {
        l << tr("Display driver: standard");
    }
    const int second = discrete();
    if (second >= 0 && m_powerOff)
    {
        l << tr("%1 will be turned off.").arg(m_gpus.at(second).label().toHtmlEscaped());
    }
    return QStringLiteral("<span>") + l.join(QStringLiteral("<br/>")) + QStringLiteral("</span>");
}

void TnuGpuPage::store(Calamares::GlobalStorage& gs) const
{
    // nothing detected: no keys, and the installation uses its defaults
    gs.remove(QStringLiteral("tnu.gpuDriver"));
    gs.remove(QStringLiteral("tnu.dgpu"));
    if (m_choice.isValid())
    {
        gs.insert(QStringLiteral("tnu.gpuDriver"), m_gpus.at(m_choice.gpu).drivers.at(m_choice.driver).id);
    }
    if (discrete() >= 0)
    {
        gs.insert(QStringLiteral("tnu.dgpu"), m_powerOff ? QStringLiteral("off") : QStringLiteral("on"));
    }
}
