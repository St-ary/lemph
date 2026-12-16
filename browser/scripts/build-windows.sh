#!/usr/bin/env bash
# Cross-build the Windows 64-bit package from Linux (mingw-w64 + Rust target).
set -euo pipefail
cd "$(dirname "$0")/.."
cargo build --release --target x86_64-pc-windows-gnu
OUT="dist/lemph-browser-windows-x86_64"
rm -rf "$OUT"
mkdir -p "$OUT"
cp target/x86_64-pc-windows-gnu/release/lemph-browser.exe "$OUT/"
DLL=$(find target/x86_64-pc-windows-gnu/release/build -path '*/out/x64/WebView2Loader.dll' | head -1 || true)
if [ -n "$DLL" ]; then cp "$DLL" "$OUT/"; else echo "WebView2Loader.dll not found; set it up per wry/windows build docs" >&2; fi
cp packaging/README-Windows.txt "$OUT/README-Windows.txt"
rm -f dist/lemph-browser-windows-x86_64.zip
( cd dist && zip -qr lemph-browser-windows-x86_64.zip lemph-browser-windows-x86_64 )
echo "Built $OUT and dist/lemph-browser-windows-x86_64.zip"
