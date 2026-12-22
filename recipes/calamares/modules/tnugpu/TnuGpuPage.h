/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef TNUGPUPAGE_H
#define TNUGPUPAGE_H

#include <QList>
#include <QStringList>
#include <QWidget>

class QButtonGroup;
class QLabel;

namespace Calamares
{
class GlobalStorage;
}
namespace Tnu
{
class CardList;
class ChoiceCard;
}

/** Display driver.
 *
 * FreeTNU uses one driver for the display (the configuration has a single
 * `gpu_driver`), so the drivers of all the graphics processors are one group
 * of choices, and one that fits several processors (software rendering) is
 * shown once. A second, discrete processor can be powered off.
 */
class TnuGpuPage : public QWidget
{
    Q_OBJECT

public:
    explicit TnuGpuPage(QWidget* parent = nullptr);

    void setCommand(const QStringList& command);
    void setHardwareFile(const QString& path);
    void activate();
    void store(Calamares::GlobalStorage& gs) const;
    QString summary() const;

    /// The tool has answered, or failed: the page shows what will be stored
    bool isReady() const { return !m_loading; }

signals:
    void readyChanged(bool ready);

private:
    struct Driver
    {
        QString id;
        QString title;
        bool usable = false;
        bool recommended = false;
        QString reason;
    };
    struct Gpu
    {
        QString pci;
        QString vendor;
        QString name;
        QList<Driver> drivers;
        bool display = false;  // the firmware lit the screen with it

        bool usable() const;
        QString label() const;
    };
    struct Choice
    {
        int gpu = -1;
        int driver = -1;
        bool isValid() const { return gpu >= 0 && driver >= 0; }
    };

    void read(const QList<QStringList>& rows);
    void rebuild();
    void retranslate();
    void updatePowerOff();
    int discrete() const;
    Choice preselection() const;

    QStringList m_command;
    QString m_hardwareFile;
    QList<Gpu> m_gpus;
    Choice m_choice;
    bool m_powerOff = false;
    bool m_started = false;
    bool m_loading = false;
    QString m_error;

    QLabel* m_title;
    QLabel* m_subtitle;
    Tnu::CardList* m_list;
    QButtonGroup* m_group = nullptr;
    Tnu::ChoiceCard* m_powerCard = nullptr;
};

#endif
