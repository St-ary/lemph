#!/usr/bin/env python3
"""Build the checked extension catalog and bundles from extensions/src."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lemph.extstore import build_store  # noqa: E402


def main() -> int:
    base = Path(__file__).resolve().parent
    catalog = build_store(base / "src", base)
    print(f"Built {catalog['count']} checked extensions in {base}")
    for item in catalog["extensions"]:
        print(f"  - {item['id']} {item['version']} ({item['size']} bytes, {item['checksum'][:12]}…)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
