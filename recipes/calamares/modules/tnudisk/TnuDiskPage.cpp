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
#include <QSpinBox>
#include <QToolButton>

#include <algorithm>

TnuDiskPage::TnuDiskPage(QWidget* parent)
    : QWidget(parent)
    , m_title(Tnu::pageLabel("tnuTitle", this))
    , m_subtitle(Tnu::pageLabel("tnuSubtitle", this))
    , m_refresh(new QPushButton(this))
    , m_list(new Tnu::CardList(this))
    , m_warning(new QFrame(this))
    , m_warningText(new QLabel(m_warning))
    , m_understand(new QCheckBox(m_warning))
    , m_room(new QWidget(m_warning))
    , m_roomText(new QLabel(m_room))
    , m_roomSize(new QSpinBox(m_room))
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
    m_roomSize->setObjectName(QStringLiteral("tnuDiskRoom"));
    m_roomText->setBuddy(m_roomSize);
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
    auto* roomLayout = new QHBoxLayout(m_room);
    roomLayout->setContentsMargins(0, 0, 0, 0);
    roomLayout->addWidget(m_roomText);
    roomLayout->addWidget(m_roomSize);
    roomLayout->addStretch(1);
    m_room->hide();
    warningLayout->addWidget(m_room);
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
    m_command = command.isEmpty() ? QStringList { "/usr/sbin/sysinstall", "--list", "--tsv", "--places" } : command;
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
    updateState();  // no Next until the answer is there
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
                    const Tnu::Disk* old = selected();
                    const QStringList before = old ? old->identity() : QStringList();
                    m_disks = Tnu::parseDisks(r.rows);
                    // the choice and the consent survive only if it is the very same
                    // disk; of two that look alike nobody can tell
                    const Tnu::Disk* now = selected();
                    if (!now || !now->usable || now->identity() != before || Tnu::hasTwin(m_disks, *now))
                    {
                        m_key.clear();
                        m_understand->setChecked(false);
                    }
                    rebuild();
                });
}

static QString diskSize(qint64 bytes)
{
    // disks are sold in powers of ten
    return QLocale().formattedDataSize(bytes, bytes < 10'000'000'000LL ? 1 : 0, QLocale::DataSizeSIFormat);
}

/// "/dev/sda, 500 GB, serial number S5Y1NG0N"
QString TnuDiskPage::details(const Tnu::Disk& d) const
{
    QStringList l { d.device, diskSize(d.bytes) };
    if (!d.serial.isEmpty())
    {
        l << tr("serial number %1").arg(d.serial);
    }
    return l.join(QStringLiteral(", "));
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
        const QString title = d.whole() ? d.title()
            : d.isFree()                ? tr("Use free space on %1").arg(d.device)
            : d.isShrink()              ? tr("Make room on %1").arg(d.model)
                                        : tr("Replace %1").arg(d.model);
        auto* card = new Tnu::ChoiceCard(Tnu::ChoiceCard::Radio, title);
        card->setTrailing(d.isShrink() ? tr("up to %1").arg(diskSize(d.bytes)) : diskSize(d.bytes));
        if (d.whole())
        {
            QStringList what { d.device };
            if (!d.kind.isEmpty())
            {
                what << d.kind;
            }
            if (!d.serial.isEmpty())
            {
                what << tr("serial number %1").arg(d.serial);
            }
            card->addLine(what.join(QStringLiteral(" · ")));
            card->addLine(d.contents.isEmpty() ? tr("The disk is empty")
                                               : tr("Now on the disk: %1").arg(d.contents.join(QStringLiteral(", "))));
        }
        else
        {
            card->addLine(d.isFree()        ? tr("Everything on the disk stays as it is")
                              : d.isShrink() ? tr("This partition gets smaller; the files on it stay")
                                             : tr("This partition is erased; the rest of the disk stays as it is"));
        }
        if (Tnu::hasTwin(m_disks, d))
        {
            card->addLine(tr("Another disk is the same model: compare the names and the contents."));
        }
        m_group->addButton(card->button());
        if (d.usable)
        {
            if (d.key() == m_key)
            {
                card->button()->setChecked(true);
            }
            const QString key = d.key();
            connect(card->button(),
                    &QAbstractButton::toggled,
                    this,
                    [this, key](bool on)
                    {
                        if (on)
                        {
                            select(key);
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

static constexpr qint64 GIB = 1024 * 1024 * 1024;

void TnuDiskPage::select(const QString& key)
{
    if (key != m_key)
    {
        m_key = key;
        // the consent is for one disk
        m_understand->setChecked(false);
        if (const Tnu::Disk* d = selected(); d && d->isShrink())
        {
            // half of what is free there, unless that is too little
            const int most = std::max<int>(1, d->bytes / GIB);
            const int least = std::min<int>(most, (d->least + GIB - 1) / GIB);
            m_roomSize->setRange(least, most);
            m_roomSize->setValue(std::max(least, most / 2));
        }
    }
    updateState();
}

bool TnuDiskPage::isComplete() const
{
    const Tnu::Disk* d = selected();
    return !m_loading && d && (d->isFree() || m_understand->isChecked());
}

void TnuDiskPage::updateState()
{
    const Tnu::Disk* d = selected();
    QString text;
    if (!d)
    {
        text = tr("Choose a disk, or a place on one. What is lost is said here before anything happens.");
    }
    else if (d->whole())
    {
        text = tr("<strong>ALL DATA on %1 (%2) will be erased.</strong> Every partition, operating system and file on "
                  "it is lost and cannot be recovered.")
                   .arg(d->title().toHtmlEscaped(), details(*d).toHtmlEscaped());
    }
    else if (d->isFree())
    {
        text = tr("FreeTNU is installed into the free space of %1. The partitions that are there stay as they are, and a "
                  "menu after switching on lets you choose the system.")
                   .arg(d->device.toHtmlEscaped());
    }
    else if (d->isShrink())
    {
        text = tr("<strong>%1 gets smaller.</strong> The files on it stay, but have a copy of the important ones. Connect "
                  "the charger, and do not switch the computer off during the installation.")
                   .arg(d->model.toHtmlEscaped());
    }
    else
    {
        text = tr("<strong>ALL DATA on %1 will be erased.</strong> The other partitions of the disk stay as they are.")
                   .arg(d->model.toHtmlEscaped());
    }
    m_warningText->setText(text);
    m_understand->setText(d && d->isShrink() ? tr("I have a copy of my important files")
                              : d && !d->whole()
                              ? tr("I understand that all data on this partition will be erased")
                              : tr("I understand that all data on this disk will be erased"));
    m_understand->setVisible(!d || !d->isFree());
    m_understand->setEnabled(d != nullptr);
    m_room->setVisible(d && d->isShrink());
    // beside another system the installer sees by itself what is possible
    m_advancedToggle->setEnabled(!d || d->whole());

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
    m_subtitle->setText(tr("On a whole disk, or beside another system. Nothing is changed until you confirm the summary."));
    m_refresh->setText(tr("&Refresh"));
    m_refresh->setToolTip(tr("Look for disks again"));
    m_roomText->setText(tr("Space for FreeTNU:"));
    m_roomSize->setSuffix(tr(" GB"));
    m_advancedToggle->setText(tr("Advanced options"));
    m_bootBoth->setText(tr("Start on UEFI and on BIOS computers (recommended)"));
    m_bootUefi->setText(tr("Start on UEFI computers only"));
    rebuild();
}

QString TnuDiskPage::summary() const
{
    const Tnu::Disk* d = selected();
    if (!d)
    {
        return QString();
    }
    if (d->isFree())
    {
        return tr("Install FreeTNU into the <strong>free space</strong> of %1 (%2). The other partitions stay.")
            .arg(d->device.toHtmlEscaped(), diskSize(d->bytes));
    }
    if (d->isShrink())
    {
        return tr("Make <strong>%1</strong> smaller by %2 GB, with its files, and install FreeTNU there.")
            .arg(d->model.toHtmlEscaped())
            .arg(m_roomSize->value());
    }
    if (!d->whole())
    {
        return tr("<strong>Erase the partition %1</strong> and install FreeTNU in its place. The others stay.")
            .arg(d->model.toHtmlEscaped());
    }
    return tr("<strong>Erase %1</strong> (%2) and install FreeTNU on it.")
               .arg(d->title().toHtmlEscaped(), details(*d).toHtmlEscaped())
        + QStringLiteral("<br/>")
        + (m_bootUefi->isChecked() ? tr("The disk will start on UEFI computers only.")
                                   : tr("The disk will start on UEFI and on BIOS computers."));
}

void TnuDiskPage::forget(Calamares::GlobalStorage& gs)
{
    gs.remove(QStringLiteral("tnu.disk"));
    gs.remove(QStringLiteral("tnu.place"));
    gs.remove(QStringLiteral("tnu.diskKey"));
    gs.remove(QStringLiteral("tnu.diskIdentity"));
}

void TnuDiskPage::store(Calamares::GlobalStorage& gs) const
{
    if (isComplete())
    {
        const Tnu::Disk* d = selected();
        gs.insert(QStringLiteral("tnu.disk"), d->device);
        gs.insert(QStringLiteral("tnu.place"),
                  d->isShrink() ? QStringLiteral("%1:%2G").arg(d->place).arg(m_roomSize->value()) : d->place);
        gs.insert(QStringLiteral("tnu.diskKey"), d->key());
        // tnuinstall compares it with the disk of that name before it starts
        gs.insert(QStringLiteral("tnu.diskIdentity"), d->identity());
    }
    else
    {
        forget(gs);
    }
    gs.insert(QStringLiteral("tnu.boot"),
              m_bootUefi->isChecked() ? QStringLiteral("uefi") : QStringLiteral("both"));
}
