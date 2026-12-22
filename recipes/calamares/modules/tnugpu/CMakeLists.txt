# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
calamares_add_plugin(tnugpu
    TYPE viewmodule
    EXPORT_MACRO PLUGINDLLEXPORT_PRO
    SOURCES
        TnuGpuPage.cpp
        TnuGpuViewStep.cpp
    SHARED_LIB
)
