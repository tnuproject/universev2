# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
calamares_add_plugin(tnudisk
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        TnuDiskPage.cpp
        TnuDiskViewStep.cpp
    SHARED_LIB
)
