"""Checked extension store packages for Lemph Browser."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

EXTENSIONS_DIR = Path(__file__).resolve().parent.parent / "extensions"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,46}[a-z0-9]$")
_VERSION_RE = re.compile(r"^[0-9]+(?:\.[0-9]+){1,3}(?:[-+][A-Za-z0-9.-]+)?$")
_FILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,79}$")
_MAX_FILE_BYTES = 512 * 1024
_MAX_TOTAL_BYTES = 1024 * 1024
_MAX_FILES = 12
_RISKY_PATTERNS = (
    (r"\beval\s*\(", "eval()"),
    (r"\bnew\s+Function\b", "new Function"),
    (r"document\.cookie", "document.cookie"),
    (r"\bXMLHttpRequest\b", "XMLHttpRequest"),
    (r"\bfetch\s*\(", "fetch()"),
    (r"\bWebSocket\s*\(", "WebSocket"),
    (r"\bsendBeacon\s*\(", "sendBeacon()"),
)


def canonical_files_payload(files: dict[str, str]) -> bytes:
    """Canonical byte representation hashed for package integrity checks."""
    chunks: list[bytes] = []
    for name in sorted(files):
        chunks.append((name + "\n").encode("utf-8"))
        chunks.append(str(files[name]).encode("utf-8"))
        chunks.append(b"\n")
    return b"".join(chunks)


def compute_checksum(files: dict[str, str]) -> str:
    return hashlib.sha256(canonical_files_payload(files)).hexdigest()


def validate_bundle(bundle: Any) -> dict[str, Any]:
    """Run local structural and safety checks on an extension bundle."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[str] = []
    if not isinstance(bundle, dict):
        return {"ok": False, "errors": ["Bundle must be a JSON object."], "warnings": [], "checks": []}

    ext_id = str(bundle.get("id") or "")
    name = str(bundle.get("name") or "").strip()
    version = str(bundle.get("version") or "").strip()
    description = str(bundle.get("description") or "").strip()
    matches = bundle.get("matches")
    run_at = str(bundle.get("runAt") or "document_end")
    files = bundle.get("files")
    checksum = str(bundle.get("checksum") or "").strip().lower()

    if not _ID_RE.match(ext_id):
        errors.append("Invalid extension id.")
    if not name or len(name) > 80:
        errors.append("Name is missing or too long.")
    if not _VERSION_RE.match(version):
        errors.append("Version must look like 1.0.0.")
    if not description or len(description) > 300:
        errors.append("Description is missing or too long.")
    if not isinstance(matches, list) or not matches or any(not isinstance(m, str) or not m.strip() for m in matches):
        errors.append("Matches must be a non-empty list of patterns.")
    if run_at not in ("document_start", "document_end"):
        errors.append("runAt must be document_start or document_end.")
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "checks": checks}
    checks.append("Fields and id")

    if not isinstance(files, dict) or not files:
        errors.append("Bundle has no files.")
        return {"ok": False, "errors": errors, "warnings": warnings, "checks": checks}
    if len(files) > _MAX_FILES:
        errors.append("Too many files in bundle.")
    total_bytes = 0
    clean_files: dict[str, str] = {}
    for raw_name, content in files.items():
        file_name = str(raw_name)
        if not _FILE_RE.match(file_name) or ".." in file_name or file_name.startswith("/"):
            errors.append(f"Unsafe file path: {file_name[:80]}")
            continue
        if not isinstance(content, str):
            errors.append(f"File is not text: {file_name[:80]}")
            continue
        raw = content.encode("utf-8", errors="replace")
        if len(raw) > _MAX_FILE_BYTES:
            errors.append(f"File is too large: {file_name}")
            continue
        total_bytes += len(raw)
        clean_files[file_name] = content
    if total_bytes > _MAX_TOTAL_BYTES:
        errors.append("Bundle is too large.")
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "checks": checks}
    checks.append("File paths and sizes")

    # Script scan on JS (and inline CSS should not carry script URLs).
    risky_hits: list[str] = []
    for file_name, content in clean_files.items():
        if not file_name.endswith((".js", ".css")):
            continue
        source = content
        for pattern, label in _RISKY_PATTERNS:
            if re.search(pattern, source):
                risky_hits.append(f"{file_name}: {label}")
    if risky_hits:
        errors.extend(f"Risky script pattern ({hit})" for hit in risky_hits[:6])
    else:
        checks.append("Package script scan")

    try:
        manifest = json.loads(clean_files.get("manifest.json", ""))
    except Exception:
        errors.append("manifest.json is missing or invalid JSON.")
        manifest = None
    if isinstance(manifest, dict):
        if str(manifest.get("name") or "").strip() != name:
            errors.append("Manifest name does not match package metadata.")
        if str(manifest.get("version") or "").strip() != version:
            errors.append("Manifest version does not match package metadata.")
        if str(manifest.get("description") or "").strip() != description:
            errors.append("Manifest description does not match package metadata.")
        manifest_matches = manifest.get("matches") or []
        if list(manifest_matches) != list(matches):
            errors.append("Manifest matches do not match package metadata.")
        referenced: list[str] = []
        for key in ("js", "css"):
            items = manifest.get(key) or []
            if not isinstance(items, list):
                errors.append(f"Manifest {key} must be a list.")
                continue
            for item in items:
                name_value = str(item)
                referenced.append(name_value)
                if name_value not in clean_files:
                    errors.append(f"Manifest references a missing file: {name_value[:80]}")
        for file_name in clean_files:
            if file_name != "manifest.json" and file_name not in referenced:
                warnings.append(f"File is not referenced by the manifest: {file_name[:80]}")
        checks.append("Manifest match")
    elif manifest is not None:
        errors.append("manifest.json must contain an object.")

    computed = compute_checksum(clean_files)
    if not checksum or computed != checksum:
        errors.append("Checksum does not match package contents.")
    else:
        checks.append("Checksum match")

    return {"ok": not errors, "errors": errors, "warnings": warnings, "checks": checks}


def build_store(src_dir: Path, out_dir: Path) -> dict:
    """Build catalog.json and bundles/<id>.json from extension source folders."""
    entries: list[dict] = []
    bundles: list[dict] = []
    for folder in sorted(p for p in Path(src_dir).iterdir() if p.is_dir()):
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        meta_path = folder / "store.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
        files: dict[str, str] = {}
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.parent != folder:
                continue
            if path.name in ("store.json",):
                continue
            if path.suffix.lower() not in (".json", ".js", ".css"):
                continue
            files[path.name] = path.read_text(encoding="utf-8")
        ext_id = str(manifest.get("id") or meta.get("id") or folder.name)
        bundle = {
            "id": ext_id,
            "name": manifest.get("name", ext_id),
            "version": manifest.get("version", "0.0.0"),
            "author": meta.get("author", "Lemph"),
            "category": meta.get("category", "Tools"),
            "description": manifest.get("description", ""),
            "matches": manifest.get("matches", ["<all_urls>"]),
            "runAt": manifest.get("runAt", "document_end"),
            "permissions": meta.get("permissions", []),
            "updatedAt": meta.get("updatedAt", "2026-12-15"),
            "files": files,
        }
        bundle["checksum"] = compute_checksum(files)
        checked = validate_bundle(bundle)
        if not checked["ok"]:
            raise SystemExit(f"Extension {ext_id} failed checks: {checked['errors']}")
        bundle["checks"] = checked["checks"]
        size = sum(len(v.encode("utf-8")) for v in files.values())
        bundle["size"] = size
        entries.append({
            "id": bundle["id"],
            "name": bundle["name"],
            "version": bundle["version"],
            "author": bundle["author"],
            "category": bundle["category"],
            "description": bundle["description"],
            "matches": bundle["matches"],
            "permissions": bundle["permissions"],
            "updatedAt": bundle["updatedAt"],
            "size": size,
            "checksum": bundle["checksum"],
            "checked": True,
            "checks": checked["checks"],
            "warnings": checked["warnings"],
        })
        bundles.append(bundle)
    out = Path(out_dir)
    (out / "bundles").mkdir(parents=True, exist_ok=True)
    for bundle in bundles:
        (out / "bundles" / f"{bundle['id']}.json").write_text(
            json.dumps(bundle, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    catalog = {
        "version": 1,
        "updatedAt": "2026-12-15",
        "count": len(entries),
        "extensions": entries,
    }
    (out / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return catalog


class ExtensionStore:
    """Read-only catalog and bundle source for the public store API."""

    def __init__(self, directory: Path | str | None = None) -> None:
        self.directory = Path(directory) if directory else EXTENSIONS_DIR
        self.catalog = self._load_catalog()

    def _load_catalog(self) -> dict:
        try:
            catalog = json.loads((self.directory / "catalog.json").read_text(encoding="utf-8"))
            if isinstance(catalog, dict) and isinstance(catalog.get("extensions"), list):
                return catalog
        except Exception:
            pass
        return {"version": 1, "updatedAt": "", "count": 0, "extensions": []}

    def catalog_payload(self) -> dict:
        return self.catalog

    def bundle(self, ext_id: str) -> dict | None:
        if not _ID_RE.match(ext_id or ""):
            return None
        path = self.directory / "bundles" / f"{ext_id}.json"
        try:
            bundle = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        return bundle if isinstance(bundle, dict) else None
