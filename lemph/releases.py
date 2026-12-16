"""Public app release metadata for in-app update checks."""

from __future__ import annotations

import re

LATEST_VERSION = "1.4.1"
RELEASE_DATE = "2026-12-16"
RELEASE_NOTES = [
    "27 new everyday sites across world news, science, books, food, sports, entertainment, and automotive coverage (768 new documents; 175 sources and 19,107 documents indexed).",
    "Removed the retired source and all associated handling, UI markers, metadata, and docs; Lemph now indexes only mainstream and everyday sources.",
    "Search polish: startup caches now prebuild the spelling vocabulary and related-search suggestions so typo fixes and related chips appear faster.",
    "Updated Lemph Browser 1.4.1 for Linux, Windows, and Android (versionCode 7).",
]
DOWNLOAD_PATHS = {
    "windows": "/downloads/windows",
    "linux": "/downloads/linux",
    "android": "/downloads/android",
}


def version_tuple(raw: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", str(raw or ""))
    if not parts:
        return (0,)
    return tuple(int(part) for part in parts[:4])


def compare_versions(left: str, right: str) -> int:
    a = version_tuple(left)
    b = version_tuple(right)
    length = max(len(a), len(b))
    a = a + (0,) * (length - len(a))
    b = b + (0,) * (length - len(b))
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def update_payload(version: str = "", platform: str = "") -> dict:
    platform = (platform or "").strip().lower()
    if platform == "darwin":
        platform = "macos"
    download_url = DOWNLOAD_PATHS.get(platform, "/downloads")
    current = (version or "").strip()
    update_available = bool(current) and compare_versions(current, LATEST_VERSION) < 0
    return {
        "latestVersion": LATEST_VERSION,
        "releasedAt": RELEASE_DATE,
        "currentVersion": current,
        "platform": platform,
        "updateAvailable": update_available,
        "downloadUrl": download_url,
        "downloads": dict(DOWNLOAD_PATHS),
        "notes": RELEASE_NOTES,
    }
