"""Tiny HTTP client with retries, timeouts, gzip decoding, and sane defaults."""

from __future__ import annotations

import gzip
import http.client
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from dataclasses import dataclass
from typing import Any

USER_AGENT = "LemphEngine/1.0 (+https://lemph.stary.lol; research crawler)"
BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


class HttpError(Exception):
    def __init__(self, url: str, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.url = url
        self.status = status


@dataclass
class Response:
    url: str
    status: int
    headers: dict[str, str]
    body: bytes
    elapsed: float

    @property
    def text(self) -> str:
        charset = "utf-8"
        ctype = self.headers.get("content-type", "")
        if "charset=" in ctype:
            charset = ctype.split("charset=", 1)[1].split(";", 1)[0].strip().strip("\"'") or "utf-8"
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8-sig", errors="replace"))


def _decode_body(data: bytes, encoding: str) -> bytes:
    encoding = (encoding or "").lower()
    try:
        if "gzip" in encoding:
            return gzip.decompress(data)
        if "deflate" in encoding:
            try:
                return zlib.decompress(data)
            except zlib.error:
                return zlib.decompress(data, -zlib.MAX_WBITS)
    except Exception:
        return data
    return data


def request(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    timeout: float = 35.0,
    retries: int = 2,
    backoff: float = 1.2,
    max_bytes: int | None = None,
    accept: str | None = "application/json, text/plain, */*",
    ua: str = USER_AGENT,
    data: bytes | None = None,
) -> Response:
    """Perform an HTTP request, retrying transient failures."""
    req_headers = {
        "User-Agent": ua,
        "Accept": accept or "*/*",
        "Accept-Encoding": "gzip, deflate",
    }
    if headers:
        req_headers.update(headers)
    attempt = 0
    last_error: Exception | None = None
    while attempt <= retries:
        started = time.monotonic()
        try:
            req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                # Decode first, then apply the byte cap so a compressed stream is
                # never sliced mid-frame (which would make gzip decoding fail).
                raw = resp.read()
                raw = _decode_body(raw, resp.headers.get("Content-Encoding", ""))
                if max_bytes is not None and len(raw) > max_bytes:
                    raw = raw[:max_bytes]
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                return Response(resp.geturl(), getattr(resp, "status", 200), hdrs, raw, time.monotonic() - started)
        except urllib.error.HTTPError as exc:
            last_error = exc
            status = exc.code
            retry_after = 0.0
            try:
                retry_after = float(exc.headers.get("Retry-After", "0") or 0)
            except (TypeError, ValueError):
                retry_after = 0.0
            if status in (429, 500, 502, 503, 504) and attempt < retries:
                sleep = min(20.0, max(retry_after, backoff * (2**attempt)))
                time.sleep(sleep)
                attempt += 1
                continue
            raise HttpError(url, f"HTTP {status} for {url}", status) from exc
        except (urllib.error.URLError, TimeoutError, socket.timeout, http.client.HTTPException, ConnectionError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(backoff * (2**attempt))
                attempt += 1
                continue
            reason = getattr(exc, "reason", exc)
            raise HttpError(url, f"Request failed for {url}: {str(reason)[:160]}") from exc
    raise HttpError(url, f"Request failed for {url}: {str(last_error)[:160]}")


def get_text(url: str, **kwargs: Any) -> str:
    return request(url, **kwargs).text


def get_bytes(url: str, **kwargs: Any) -> bytes:
    return request(url, **kwargs).body


def get_json(url: str, **kwargs: Any) -> Any:
    kwargs.setdefault("accept", "application/json, */*")
    return request(url, **kwargs).json()


def quote(value: str, safe: str = "") -> str:
    return urllib.parse.quote(value, safe=safe)


def with_query(url: str, params: dict[str, Any]) -> str:
    if not params:
        return url
    parts = urllib.parse.urlsplit(url)
    existing = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    existing.extend((k, str(v)) for k, v in params.items() if v is not None)
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(existing), parts.fragment)
    )
