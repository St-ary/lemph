#!/usr/bin/env bash
# Run the release build (or debug build) of Lemph Browser.
set -euo pipefail
cd "$(dirname "$0")/.."
BIN="target/release/lemph-browser"
[ -x "$BIN" ] || BIN="target/debug/lemph-browser"
exec "$BIN" "$@"
