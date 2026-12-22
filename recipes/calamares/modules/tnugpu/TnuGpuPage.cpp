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

#include <algorithm>

bool TnuGpuPage::Gpu::usable() const
{
    return std::any_of(drivers.begin(), drivers.end(), [](const Driver& d) { return d.usable; });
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

void TnuGpuPage::activate()
{
    // graphics processors do not come and go: one successful look is enough
    if (m_started)
    {
        return;
    }
    m_started = true;
    m_loading = true;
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
                    m_gpus.clear();
                    for (const auto& row : r.rows)
                    {
                        // pci vendor name driver title state packages reason
                        const QString pci = Tnu::field(row, 0);
                        auto it = std::find_if(
                            m_gpus.begin(), m_gpus.end(), [&pci](const Gpu& g) { return g.pci == pci; });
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
                        d.usable = !d.id.isEmpty() && (d.recommended || state == QLatin1String("available"));
                        d.reason = Tnu::field(row, 7);
                        if (!d.id.isEmpty())
                        {
                            it->drivers << d;
                        }
                    }
                    m_choice = preselection();
                    const int second = discrete();
                    m_powerOff = second >= 0 && !m_gpus.at(second).usable();
                    rebuild();
                });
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
 * laptop with NVIDIA Optimus or similar), or -1.
 */
int TnuGpuPage::discrete() const
{
    if (m_gpus.size() < 2)
    {
        return -1;
    }
    auto find = [this](const char* vendor)
    {
        for (int i = 0; i < m_gpus.size(); ++i)
        {
            if (m_gpus.at(i).vendor.contains(QLatin1String(vendor), Qt::CaseInsensitive))
            {
                return i;
            }
        }
        return -1;
    };
    const int nvidia = find("nvidia");
    const int intel = find("intel");
    const int amd = find("amd");
    if (nvidia >= 0 && (intel >= 0 || amd >= 0))
    {
        return nvidia;
    }
    if (amd >= 0 && intel >= 0)
    {
        return amd;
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
        const QString name = gpu.name.isEmpty() ? gpu.vendor : gpu.name;
        m_list->addText(QStringLiteral("%1 <small>(%2)</small>").arg(name.toHtmlEscaped(), gpu.pci.toHtmlEscaped()),
                        "tnuHeading");
        for (int d = 0; d < gpu.drivers.size(); ++d)
        {
            const auto& driver = gpu.drivers.at(d);
            auto* card = new Tnu::ChoiceCard(Tnu::ChoiceCard::Radio, driver.title.isEmpty() ? driver.id : driver.title);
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
        if (gpu.drivers.isEmpty())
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
        l << tr("Display driver: %1").arg((driver.title.isEmpty() ? driver.id : driver.title).toHtmlEscaped());
    }
    else
    {
        l << tr("Display driver: standard");
    }
    const int second = discrete();
    if (second >= 0 && m_powerOff)
    {
        l << tr("%1 will be turned off.").arg(m_gpus.at(second).name.toHtmlEscaped());
    }
    return l.join(QStringLiteral("<br/>"));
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
