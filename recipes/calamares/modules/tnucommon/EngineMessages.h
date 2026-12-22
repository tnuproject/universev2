/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Messages of FreeTNU's command line tools that have a translation. This file
 * is only read by lupdate; Tnu::engineText() looks the messages up. Add the
 * messages of new versions here and in the branding's .ts files.
 */
#include <QtGlobal>

[[maybe_unused]] static const char* const engineMessages[] = {
    QT_TRANSLATE_NOOP("TnuEngine", "Preparing the system configuration"),
    QT_TRANSLATE_NOOP("TnuEngine", "Checking the configuration"),
    QT_TRANSLATE_NOOP("TnuEngine", "Preparing the installation"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating GPT partition table on %1"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating the partition table"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating the partitions"),
    QT_TRANSLATE_NOOP("TnuEngine", "Partitioning the disk"),
    QT_TRANSLATE_NOOP("TnuEngine", "Partitioning %1"),
    QT_TRANSLATE_NOOP("TnuEngine", "Formatting the EFI System Partition (FAT32) and installing Limine"),
    QT_TRANSLATE_NOOP("TnuEngine", "Formatting the EFI System Partition"),
    QT_TRANSLATE_NOOP("TnuEngine", "Installing the Limine BIOS stages"),
    QT_TRANSLATE_NOOP("TnuEngine", "Installing the boot loader"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating the root filesystem"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating the root filesystem and copying the system"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating the ext3 root filesystem and copying the system"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating the ext4 root filesystem and copying the system"),
    QT_TRANSLATE_NOOP("TnuEngine", "Copying the system"),
    QT_TRANSLATE_NOOP("TnuEngine", "Copying the files"),
    QT_TRANSLATE_NOOP("TnuEngine", "Creating the user account"),
    QT_TRANSLATE_NOOP("TnuEngine", "Configuring the system"),
    QT_TRANSLATE_NOOP("TnuEngine", "Installing the applications"),
    QT_TRANSLATE_NOOP("TnuEngine", "Downloading the applications"),
    QT_TRANSLATE_NOOP("TnuEngine", "Installing packages"),
    QT_TRANSLATE_NOOP("TnuEngine", "Downloading packages"),
    QT_TRANSLATE_NOOP("TnuEngine", "Installing the graphics driver"),
    QT_TRANSLATE_NOOP("TnuEngine", "Flushing disk caches"),
    QT_TRANSLATE_NOOP("TnuEngine", "Finishing the installation"),
    QT_TRANSLATE_NOOP("TnuEngine", "Done: root on %1"),
    QT_TRANSLATE_NOOP("TnuEngine", "Installation complete"),
    QT_TRANSLATE_NOOP("TnuEngine", "Done"),
    QT_TRANSLATE_NOOP("TnuEngine", "too small"),
    QT_TRANSLATE_NOOP("TnuEngine", "Too small"),
    QT_TRANSLATE_NOOP("TnuEngine", "Too small: FreeTNU needs at least 2 GiB"),
    QT_TRANSLATE_NOOP("TnuEngine", "Too small: at least 8 GiB are needed"),
    QT_TRANSLATE_NOOP("TnuEngine", "FreeTNU needs at least 2 GiB"),
    QT_TRANSLATE_NOOP("TnuEngine", "in use"),
    QT_TRANSLATE_NOOP("TnuEngine", "read-only"),
    QT_TRANSLATE_NOOP("TnuEngine", "FreeTNU is running from this disk"),
    QT_TRANSLATE_NOOP("TnuEngine", "The live system is running from this disk"),
    QT_TRANSLATE_NOOP("TnuEngine", "This disk is in use"),
    QT_TRANSLATE_NOOP("TnuEngine", "This disk is read-only"),
    QT_TRANSLATE_NOOP("TnuEngine", "Needs the Linux kernel: its modules cannot run on FreeTNU"),
    QT_TRANSLATE_NOOP("TnuEngine", "FreeTNU has no kernel driver for this device"),
    QT_TRANSLATE_NOOP("TnuEngine", "Works on every computer; the CPU draws the picture"),
};
