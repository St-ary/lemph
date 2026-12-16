#!/usr/bin/env bash
# Run the desktop browser unit tests.
set -euo pipefail
cd "$(dirname "$0")/.."
exec cargo test "$@"
