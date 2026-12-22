# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
calamares_add_plugin(tnuinstall
    TYPE job
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        TnuInstallJob.cpp
        InstallConfig.cpp
    SHARED_LIB
)
