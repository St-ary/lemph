#!/usr/bin/env bash
# Build the Windows and Linux setup files and their downloadable components.
# Requires: Rust/Cargo build deps for the browser, mingw-w64, NSIS (makensis),
# Python/Pillow for the icon (only to regenerate icons).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# Ensure the Windows package has the latest README/portable build.
( cd browser && ./scripts/build-windows.sh >/dev/null )

rm -rf downloads/components
mkdir -p downloads/components/windows downloads/components/linux installer/build

# Direct downloads (portable packages).
cp browser/dist/lemph-browser-linux-x86_64 downloads/lemph-browser-linux-x86_64
cp browser/dist/lemph-browser-windows-x86_64.zip downloads/lemph-browser-windows-x86_64.zip
cp browser/dist/lemph-browser-android-1.4.0.apk downloads/lemph-browser-android-1.4.0.apk

# Windows setup components.
cp browser/dist/lemph-browser-windows-x86_64/lemph-browser.exe downloads/components/windows/lemph-browser.exe
cp browser/dist/lemph-browser-windows-x86_64/WebView2Loader.dll downloads/components/windows/WebView2Loader.dll
cp installer/README-Windows.txt downloads/components/windows/README-Windows.txt
cp installer/lemph-browser.ico downloads/components/windows/lemph-browser.ico

# Linux setup components.
cp browser/dist/lemph-browser-linux-x86_64 downloads/components/linux/lemph-browser
cp installer/README-Linux.txt downloads/components/linux/README-Linux.txt
cp installer/lemph-browser.png downloads/components/linux/lemph-browser.png
( cd downloads/components/linux && sha256sum lemph-browser README-Linux.txt lemph-browser.png > manifest.txt )

# Build Windows download helper (urlmon, wide-char paths).
x86_64-w64-mingw32-gcc -O2 -municode -o installer/build/lemph-download.exe installer/windows/download-helper.c -lurlmon -lole32 -lshell32
# Build Windows NSIS setup.
makensis \
  -DHELPER="$ROOT/installer/build/lemph-download.exe" \
  -DICON="$ROOT/installer/lemph-browser.ico" \
  -DOUT="$ROOT/downloads/lemph-browser-setup-windows.exe" \
  "$ROOT/installer/windows/lemph-setup.nsi"

# Linux setup script.
cp installer/linux/lemph-browser-setup.sh downloads/lemph-browser-setup-linux.sh
chmod 755 downloads/lemph-browser-setup-linux.sh
chmod 644 downloads/lemph-browser-setup-windows.exe

echo "Built:"
ls -lh downloads/lemph-browser-setup-windows.exe downloads/lemph-browser-setup-linux.sh downloads/lemph-browser-windows-x86_64.zip downloads/lemph-browser-linux-x86_64 downloads/lemph-browser-android-1.4.0.apk
