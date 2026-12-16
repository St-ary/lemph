#!/usr/bin/env bash
# Build Lemph Browser (desktop) with Cargo.
set -euo pipefail
cd "$(dirname "$0")/.."
exec cargo build --release "$@"
