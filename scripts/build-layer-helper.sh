#!/bin/sh
# 构建 Wayland layer-shell helper（需 KDE LayerShellQt + Qt6 开发包）。
# Arch: sudo pacman -S layer-shell-qt qt6-base
cd "$(dirname "$0")/.." || exit 1
g++ -shared -fPIC -O2 -o src/console_pet/libpethelper.so scripts/layer_helper.cpp \
  $(pkg-config --cflags Qt6Gui) -lLayerShellQtInterface -lQt6Gui -lQt6Core || exit 1
echo "✓ built src/console_pet/libpethelper.so"
