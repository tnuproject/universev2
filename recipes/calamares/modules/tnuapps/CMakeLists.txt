# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
calamares_add_plugin(tnuapps
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        TnuAppsPage.cpp
        TnuAppsViewStep.cpp
    SHARED_LIB
)
