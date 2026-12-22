/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#include "TnuDiskPage.h"

#include "../tnucommon/ChoiceCard.h"
#include "../tnucommon/Tsv.h"

#include "GlobalStorage.h"
#include "utils/Logger.h"
#include "utils/Retranslator.h"

#include <QButtonGroup>
#include <QCheckBox>
#include <QLocale>
#include <QPushButton>
#include <QRadioButton>
#include <QToolButton>

TnuDiskPage::TnuDiskPage(QWidget* parent)
    : QWidget(parent)
    , m_title(Tnu::pageLabel("tnuTitle", this))
    , m_subtitle(Tnu::pageLabel("tnuSubtitle", this))
    , m_refresh(new QPushButton(this))
    , m_list(new Tnu::CardList(this))
    , m_warning(new QFrame(this))
    , m_warningText(new QLabel(m_warning))
    , m_understand(new QCheckBox(m_warning))
    , m_advancedToggle(new QToolButton(this))
    , m_advanced(new QWidget(this))
    , m_bootBoth(new QRadioButton(m_advanced))
    , m_bootUefi(new QRadioButton(m_advanced))
{
    m_refresh->setObjectName(QStringLiteral("tnuDiskRefresh"));
    m_warning->setObjectName(QStringLiteral("tnuWarning"));
    m_warningText->setObjectName(QStringLiteral("tnuWarningText"));
    m_warningText->setWordWrap(true);
    m_understand->setObjectName(QStringLiteral("tnuDiskUnderstand"));
    m_advancedToggle->setObjectName(QStringLiteral("tnuDiskAdvanced"));
    m_bootBoth->setObjectName(QStringLiteral("tnuBootBoth"));
    m_bootUefi->setObjectName(QStringLiteral("tnuBootUefi"));

    auto* head = new QHBoxLayout;
    auto* headText = new QVBoxLayout;
    headText->addWidget(m_title);
    headText->addWidget(m_subtitle);
    head->addLayout(headText, 1);
    head->addWidget(m_refresh, 0, Qt::AlignTop);

    auto* warningLayout = new QVBoxLayout(m_warning);
    warningLayout->setContentsMargins(12, 8, 12, 8);
    warningLayout->addWidget(m_warningText);
    warningLayout->addWidget(m_understand);

    m_advancedToggle->setCheckable(true);
    m_advancedToggle->setAutoRaise(true);
    m_advancedToggle->setArrowType(Qt::RightArrow);
    m_advancedToggle->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
    auto* advancedLayout = new QVBoxLayout(m_advanced);
    advancedLayout->setContentsMargins(24, 0, 0, 0);
    advancedLayout->addWidget(m_bootBoth);
    advancedLayout->addWidget(m_bootUefi);
    m_bootBoth->setChecked(true);
    m_advanced->hide();

    auto* layout = new QVBoxLayout(this);
    layout->addLayout(head);
    layout->addWidget(m_list, 1);
    layout->addWidget(m_warning);
    layout->addWidget(m_advancedToggle);
    layout->addWidget(m_advanced);

    connect(m_refresh, &QPushButton::clicked, this, &TnuDiskPage::refresh);
    connect(m_understand, &QCheckBox::toggled, this, &TnuDiskPage::updateState);
    connect(m_advancedToggle,
            &QToolButton::toggled,
            this,
            [this](bool on)
            {
                m_advanced->setVisible(on);
                m_advancedToggle->setArrowType(on ? Qt::DownArrow : Qt::RightArrow);
            });

    CALAMARES_RETRANSLATE_SLOT(&TnuDiskPage::retranslate);
}

void TnuDiskPage::setCommand(const QStringList& command)
{
    m_command = command.isEmpty() ? QStringList { "/usr/sbin/sysinstall", "--list", "--tsv" } : command;
}

void TnuDiskPage::activate()
{
    // disks may have been plugged in or removed since the last visit
    refresh();
}

void TnuDiskPage::refresh()
{
    if (m_loading)
    {
        return;
    }
    m_loading = true;
    m_refresh->setEnabled(false);
    if (m_disks.isEmpty())
    {
        rebuild();
    }
    Tnu::runTsv(this,
                m_command,
                [this](const Tnu::TsvResult& r)
                {
                    m_loading = false;
                    m_refresh->setEnabled(true);
                    m_error = r.ok ? QString() : r.error;
                    if (!r.ok)
                    {
                        cWarning() << "Listing the disks failed:" << r.error;
                    }
                    const Disk* old = selected();
                    const Disk before = old ? *old : Disk();
                    m_disks.clear();
                    for (const auto& row : r.rows)
                    {
                        // dev bytes sector kind model usable reason parts
                        Disk d;
                        d.device = Tnu::field(row, 0);
                        d.bytes = Tnu::field(row, 1).toLongLong();
                        d.kind = Tnu::field(row, 3);
                        d.model = Tnu::field(row, 4);
                        d.usable = Tnu::isYes(Tnu::field(row, 5));
                        d.reason = Tnu::field(row, 6);
                        const auto parts = Tnu::field(row, 7).split(QLatin1Char(','), Qt::SkipEmptyParts);
                        for (const auto& p : parts)
                        {
                            d.contents << p.trimmed();
                        }
                        if (!d.device.isEmpty())
                        {
                            m_disks << d;
                        }
                    }
                    // the choice survives only if it is the very same disk
                    const Disk* now = selected();
                    if (!now || !now->usable || now->bytes != before.bytes || now->model != before.model)
                    {
                        m_device.clear();
                        m_understand->setChecked(false);
                    }
                    rebuild();
                });
}

const TnuDiskPage::Disk* TnuDiskPage::selected() const
{
    for (const auto& d : m_disks)
    {
        if (!m_device.isEmpty() && d.device == m_device)
        {
            return &d;
        }
    }
    return nullptr;
}

QString TnuDiskPage::title(const Disk& d)
{
    return d.model.isEmpty() ? d.device : d.model;
}

static QString diskSize(qint64 bytes)
{
    // disks are sold in powers of ten
    return QLocale().formattedDataSize(bytes, bytes < 10'000'000'000LL ? 1 : 0, QLocale::DataSizeSIFormat);
}

void TnuDiskPage::rebuild()
{
    m_list->clear();
    delete m_group;
    m_group = new QButtonGroup(this);

    if (m_loading && m_disks.isEmpty())
    {
        m_list->addText(tr("Looking for disks…"), "tnuPlaceholder");
    }
    else if (!m_error.isEmpty())
    {
        m_list->addText(tr("The disks could not be listed: %1").arg(m_error.toHtmlEscaped()), "tnuPlaceholder");
    }
    else if (m_disks.isEmpty())
    {
        m_list->addText(tr("No disk was found. FreeTNU supports SATA (AHCI) and NVMe disks. If your disk is missing, "
                           "open the firmware setup of the computer, set the SATA mode to AHCI and turn Intel VMD/RST "
                           "off, then try again."),
                        "tnuPlaceholder");
    }

    for (const auto& d : m_disks)
    {
        auto* card = new Tnu::ChoiceCard(Tnu::ChoiceCard::Radio, title(d));
        card->setTrailing(diskSize(d.bytes));
        QStringList what { d.device };
        if (!d.kind.isEmpty())
        {
            what << d.kind;
        }
        card->addLine(what.join(QStringLiteral(" · ")));
        card->addLine(d.contents.isEmpty() ? tr("The disk is empty")
                                           : tr("Now on the disk: %1").arg(d.contents.join(QStringLiteral(", "))));
        m_group->addButton(card->button());
        if (d.usable)
        {
            if (d.device == m_device)
            {
                card->button()->setChecked(true);
            }
            const QString device = d.device;
            connect(card->button(),
                    &QAbstractButton::toggled,
                    this,
                    [this, device](bool on)
                    {
                        if (on)
                        {
                            select(device);
                        }
                    });
        }
        else
        {
            card->setUnusable(d.reason.isEmpty() ? tr("This disk cannot be used") : Tnu::engineText(d.reason));
        }
        m_list->add(card);
    }
    updateState();
}

void TnuDiskPage::select(const QString& device)
{
    if (device != m_device)
    {
        m_device = device;
        // the consent is for one disk
        m_understand->setChecked(false);
    }
    updateState();
}

bool TnuDiskPage::isComplete() const
{
    return selected() && m_understand->isChecked();
}

void TnuDiskPage::updateState()
{
    const Disk* d = selected();
    m_warningText->setText(
        d ? tr("<strong>ALL DATA on %1 (%2, %3) will be erased.</strong> Every partition, operating system and file on "
               "it is lost and cannot be recovered.")
                .arg(title(*d).toHtmlEscaped(), d->device.toHtmlEscaped(), diskSize(d->bytes))
          : tr("<strong>ALL DATA on the disk you select will be erased.</strong> Make a backup of what you want to "
               "keep before you continue."));
    m_understand->setEnabled(d != nullptr);

    const bool complete = isComplete();
    if (complete != m_complete)
    {
        m_complete = complete;
        emit completeChanged(complete);
    }
}

void TnuDiskPage::retranslate()
{
    m_title->setText(tr("Where should FreeTNU be installed?"));
    m_subtitle->setText(tr("FreeTNU uses the whole disk. Nothing is changed until you confirm the summary."));
    m_refresh->setText(tr("&Refresh"));
    m_refresh->setToolTip(tr("Look for disks again"));
    m_understand->setText(tr("I understand that all data on this disk will be erased"));
    m_advancedToggle->setText(tr("Advanced options"));
    m_bootBoth->setText(tr("Start on UEFI and on BIOS computers (recommended)"));
    m_bootUefi->setText(tr("Start on UEFI computers only"));
    rebuild();
}

QString TnuDiskPage::summary() const
{
    const Disk* d = selected();
    if (!d)
    {
        return QString();
    }
    return tr("<strong>Erase %1</strong> (%2, %3) and install FreeTNU on it.")
               .arg(title(*d).toHtmlEscaped(), d->device.toHtmlEscaped(), diskSize(d->bytes))
        + QStringLiteral("<br/>")
        + (m_bootUefi->isChecked() ? tr("The disk will start on UEFI computers only.")
                                   : tr("The disk will start on UEFI and on BIOS computers."));
}

void TnuDiskPage::store(Calamares::GlobalStorage& gs) const
{
    if (isComplete())
    {
        gs.insert(QStringLiteral("tnu.disk"), m_device);
    }
    else
    {
        gs.remove(QStringLiteral("tnu.disk"));
    }
    gs.insert(QStringLiteral("tnu.boot"),
              m_bootUefi->isChecked() ? QStringLiteral("uefi") : QStringLiteral("both"));
}
