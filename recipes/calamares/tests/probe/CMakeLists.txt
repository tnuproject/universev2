# SPDX-FileCopyrightText: 2026 The FreeTNU project
# SPDX-License-Identifier: BSD-2-Clause
cmake_minimum_required(VERSION 3.16)
project(tnuprobe CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_AUTOMOC ON)
find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets Network)

# a Qt plugin that tells the test where the widgets are
add_library(tnuprobe MODULE probe.cpp)
target_link_libraries(tnuprobe Qt6::Widgets Qt6::Network)

# the configuration file and the keymap table of the tnuinstall module
add_executable(configtest configtest.cpp ../../modules/tnuinstall/InstallConfig.cpp)
target_include_directories(configtest PRIVATE ../../modules/tnuinstall)
target_link_libraries(configtest Qt6::Core)
