"""FTPS storage client for the remote archive.

The archive on the remote box is the copy of record for crawled documents and
their metadata. Search runs from a local SQLite FTS5 index that can be rebuilt
from the remote manifests and records.
"""

from __future__ import annotations

import ftplib
import io
import ssl
import time
from pathlib import Path

from .config import Settings


class StorageError(Exception):
    pass


class StorageNotConfigured(StorageError):
    pass


class RemoteNotFound(StorageError):
    pass


class RemoteArchive:
    """Small persistent FTPS client scoped to the configured archive root."""

    def __init__(self, settings: Settings, *, timeout: int = 45) -> None:
        self.settings = settings
        self.timeout = timeout
        self._ftp: ftplib.FTP_TLS | None = None
        self._known_dirs: set[str] = set()

    # -- connection -----------------------------------------------------
    def _connect(self) -> ftplib.FTP_TLS:
        if not self.settings.remote_configured:
            raise StorageNotConfigured("The remote archive is not configured.")
        context = ssl.create_default_context()
        if self.settings.ftps_ca:
            try:
                context.load_verify_locations(cafile=self.settings.ftps_ca)
            except Exception as exc:
                raise StorageError(f"Could not load the archive CA chain: {exc}") from exc
        try:
            ftp = ftplib.FTP_TLS(context=context, timeout=self.timeout)
            ftp.connect(self.settings.ftps_host, self.settings.ftps_port)
            ftp.login(self.settings.ftps_user, self.settings.ftps_password)
            ftp.prot_p()
            ftp.set_pasv(True)
        except Exception as exc:
            raise StorageError(f"Could not connect to the archive: {str(exc)[:180]}") from exc
        self._ftp = ftp
        self._known_dirs = set()
        return ftp

    def connect(self) -> "RemoteArchive":
        if self._ftp is None:
            self._connect()
        self._ensure_base()
        return self

    def close(self) -> None:
        ftp, self._ftp = self._ftp, None
        if ftp is not None:
            try:
                ftp.quit()
            except Exception:
                try:
                    ftp.close()
                except Exception:
                    pass

    def __enter__(self) -> "RemoteArchive":
        return self.connect()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _reconnect(self) -> None:
        self.close()
        self._connect()
        self._ensure_base()

    def _ftp_or_raise(self) -> ftplib.FTP_TLS:
        if self._ftp is None:
            self._connect()
            self._ensure_base()
        assert self._ftp is not None
        return self._ftp

    def _full(self, relative: str) -> str:
        root = self.settings.remote_root
        rel = (relative or "").strip("/")
        return f"{root}/{rel}" if rel else root

    # -- directory helpers ---------------------------------------------
    def _mkdirs(self, directories: str) -> None:
        ftp = self._ftp_or_raise()
        current = ""
        for part in [p for p in directories.strip("/").split("/") if p]:
            current = f"{current}/{part}" if current else part
            if current in self._known_dirs:
                continue
            try:
                ftp.mkd(current)
            except ftplib.error_perm as exc:
                # 550 almost always means the folder already exists. Never call
                # cwd() here: changing the session's working directory would make
                # every later relative STOR/RETR path resolve from the wrong place.
                text = str(exc)
                if not text.startswith("550"):
                    raise StorageError(f"Could not create archive folder {current}: {text[:120]}") from exc
            self._known_dirs.add(current)

    def _ensure_path(self, remote_relative: str) -> None:
        full = self._full(remote_relative)
        parent = full.rsplit("/", 1)[0] if "/" in full else ""
        if parent:
            self._mkdirs(parent)

    def _ensure_base(self) -> None:
        self._mkdirs(self.settings.remote_root)
        self._mkdirs(self._full("sources"))
        self._mkdirs(self._full("index"))
        self._mkdirs(self._full("metadata"))

    # -- primitives -----------------------------------------------------
    def upload_bytes(self, relative: str, data: bytes, *, attempts: int = 2) -> int:
        """Upload bytes atomically (tmp file -> verified size -> rename)."""
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                return self._upload_once(relative, data)
            except StorageError:
                raise
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < attempts:
                    time.sleep(1.0)
                    try:
                        self._reconnect()
                    except Exception:
                        pass
        raise StorageError(f"Archive upload failed for {relative}: {str(last_exc)[:180]}")

    def _upload_once(self, relative: str, data: bytes) -> int:
        ftp = self._ftp_or_raise()
        self._ensure_path(relative)
        target = self._full(relative)
        tmp = target + ".uploading"
        try:
            ftp.storbinary(f"STOR {tmp}", io.BytesIO(data), blocksize=65536)
            try:
                remote_size = ftp.size(tmp)
            except Exception:
                remote_size = None
            if remote_size is not None and remote_size != len(data):
                raise StorageError(f"Archive upload verification failed for {relative}.")
            try:
                ftp.delete(target)
            except ftplib.error_perm:
                pass  # target may not exist yet
            ftp.rename(tmp, target)
        except StorageError:
            try:
                ftp.delete(tmp)
            except Exception:
                pass
            raise
        return len(data)

    def read_bytes(self, relative: str, *, attempts: int = 2) -> bytes:
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                ftp = self._ftp_or_raise()
                target = self._full(relative)
                buf = io.BytesIO()
                try:
                    ftp.retrbinary(f"RETR {target}", buf.write, blocksize=65536)
                except ftplib.error_perm as exc:
                    if str(exc).startswith("550"):
                        raise RemoteNotFound(f"Archive object not found: {relative}") from exc
                    raise
                return buf.getvalue()
            except RemoteNotFound:
                raise
            except StorageError:
                raise
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < attempts:
                    time.sleep(1.0)
                    try:
                        self._reconnect()
                    except Exception:
                        pass
        raise StorageError(f"Archive read failed for {relative}: {str(last_exc)[:180]}")

    def read_text(self, relative: str) -> str:
        return self.read_bytes(relative).decode("utf-8", errors="replace")

    def download_to(self, relative: str, local_path: Path, *, attempts: int = 2) -> int:
        """Download a remote object to a local path, streaming to a temp file."""
        local_path = Path(local_path)
        local_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = local_path.with_name(local_path.name + ".part")
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                ftp = self._ftp_or_raise()
                target = self._full(relative)
                with tmp.open("wb") as handle:
                    try:
                        ftp.retrbinary(f"RETR {target}", handle.write, blocksize=65536)
                    except ftplib.error_perm as exc:
                        if str(exc).startswith("550"):
                            raise RemoteNotFound(f"Archive object not found: {relative}") from exc
                        raise
                tmp.replace(local_path)
                return local_path.stat().st_size
            except RemoteNotFound:
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
                raise
            except StorageError:
                raise
            except Exception as exc:
                last_exc = exc
                try:
                    tmp.unlink(missing_ok=True)
                except Exception:
                    pass
                if attempt + 1 < attempts:
                    time.sleep(1.0)
                    try:
                        self._reconnect()
                    except Exception:
                        pass
        raise StorageError(f"Archive download failed for {relative}: {str(last_exc)[:180]}")

    def list_dir(self, relative: str = "", *, facts: bool = False):
        """List a remote directory. Returns [(name, type)] or names when facts=False."""
        ftp = self._ftp_or_raise()
        target = self._full(relative)
        entries: list[tuple[str, str]] = []
        try:
            for name, info in ftp.mlsd(target, facts=["type"]):
                if name in (".", ".."):
                    continue
                entries.append((name, info.get("type", "file")))
        except Exception:
            try:
                names = ftp.nlst(target)
            except Exception as exc:
                if "550" in str(exc):
                    return []
                raise
            for raw in names:
                name = raw.rsplit("/", 1)[-1]
                if name in (".", ".."):
                    continue
                entries.append((name, "file"))
        if facts:
            return entries
        return [name for name, _ in entries]

    def exists(self, relative: str) -> bool:
        ftp = self._ftp_or_raise()
        try:
            ftp.size(self._full(relative))
            return True
        except Exception:
            pass
        try:
            parent, _, name = self._full(relative).rpartition("/")
            return name in self.list_dir(parent, facts=False) or name in [
                n.rsplit("/", 1)[-1] for n in self.list_dir(parent, facts=False)
            ]
        except Exception:
            return False
