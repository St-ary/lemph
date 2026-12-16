"""Client-side-encrypted private search payloads (RSA-OAEP SHA-256).

The browser encrypts a private search request with the server's public JWK;
the query never appears in URLs or access logs. Only this module holds the
private key material (stored in the data directory with 0600 permissions).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import threading
from pathlib import Path

KEY_FILENAME = "private_search_key.pem"
MAX_PAYLOAD_CHARS = 8192
_LOCK = threading.Lock()
_KEY_CACHE: dict[str, tuple[int, int, int, dict]] = {}


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _read_tlv(data: bytes, pos: int) -> tuple[int, bytes, int]:
    if pos + 2 > len(data):
        raise ValueError("Truncated DER data.")
    tag = data[pos]
    pos += 1
    length = data[pos]
    pos += 1
    if length & 0x80:
        count = length & 0x7F
        if count == 0 or count > 4 or pos + count > len(data):
            raise ValueError("Invalid DER length.")
        length = int.from_bytes(data[pos : pos + count], "big")
        pos += count
    if pos + length > len(data):
        raise ValueError("Truncated DER value.")
    return tag, data[pos : pos + length], pos + length


def _parse_pkcs1_pem(text: str) -> tuple[int, int, int]:
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("-----")]
    der = base64.b64decode("".join(lines))
    tag, seq, _ = _read_tlv(der, 0)
    if tag != 0x30:
        raise ValueError("Unexpected private key container.")
    pos = 0
    _vtag, _version, pos = _read_tlv(seq, pos)
    tag, n_bytes, pos = _read_tlv(seq, pos)
    if tag != 0x02:
        raise ValueError("Missing RSA modulus.")
    tag, e_bytes, pos = _read_tlv(seq, pos)
    if tag != 0x02:
        raise ValueError("Missing RSA exponent.")
    tag, d_bytes, pos = _read_tlv(seq, pos)
    if tag != 0x02:
        raise ValueError("Missing RSA private exponent.")
    n = int.from_bytes(n_bytes, "big")
    e = int.from_bytes(e_bytes, "big")
    d = int.from_bytes(d_bytes, "big")
    if n.bit_length() < 2048 or e <= 0 or d <= 0:
        raise ValueError("Weak or invalid RSA key.")
    return n, e, d


def _load_or_create_key(data_dir: Path) -> tuple[int, int, int, dict]:
    data_dir = Path(data_dir)
    path = data_dir / KEY_FILENAME
    cache_key = str(path)
    with _LOCK:
        cached = _KEY_CACHE.get(cache_key)
        if cached is not None:
            return cached
        data_dir.mkdir(parents=True, exist_ok=True)
        if not path.is_file():
            tmp = data_dir / f".{KEY_FILENAME}.{os.getpid()}.tmp"
            try:
                subprocess.run(
                    ["openssl", "genrsa", "-traditional", "-out", str(tmp), "2048"],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=20,
                )
                os.chmod(tmp, 0o600)
                os.replace(tmp, path)
            finally:
                try:
                    if tmp.exists():
                        tmp.unlink()
                except OSError:
                    pass
        text = path.read_text(encoding="utf-8")
        n, e, d = _parse_pkcs1_pem(text)
        n_len = (n.bit_length() + 7) // 8
        e_len = (e.bit_length() + 7) // 8
        jwk = {
            "kty": "RSA",
            "n": _b64url(n.to_bytes(n_len, "big")),
            "e": _b64url(e.to_bytes(e_len, "big")),
            "alg": "RSA-OAEP-256",
            "ext": True,
            "key_ops": ["encrypt"],
        }
        cached = (n, e, d, jwk)
        _KEY_CACHE[cache_key] = cached
        return cached


def public_key_jwk(data_dir: Path) -> dict:
    _n, _e, _d, jwk = _load_or_create_key(data_dir)
    return dict(jwk)


def _mgf1_sha256(seed: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hashlib.sha256(seed + counter.to_bytes(4, "big")).digest())
        counter += 1
    return bytes(out[:length])


def _xor(left: bytes, right: bytes) -> bytes:
    return bytes(a ^ b for a, b in zip(left, right))


def rsa_oaep_decrypt(n: int, d: int, ciphertext: bytes) -> bytes:
    k = (n.bit_length() + 7) // 8
    h_len = 32
    if len(ciphertext) != k or k < 2 * h_len + 2:
        raise ValueError("Invalid encrypted payload length.")
    value = int.from_bytes(ciphertext, "big")
    if value >= n:
        raise ValueError("Invalid encrypted payload.")
    encoded = pow(value, d, n).to_bytes(k, "big")
    if encoded[0] != 0:
        raise ValueError("Invalid padding.")
    masked_seed = encoded[1 : 1 + h_len]
    masked_db = encoded[1 + h_len :]
    seed = _xor(masked_seed, _mgf1_sha256(masked_db, h_len))
    db = _xor(masked_db, _mgf1_sha256(seed, k - h_len - 1))
    l_hash = hashlib.sha256(b"").digest()
    if db[:h_len] != l_hash:
        raise ValueError("Invalid padding hash.")
    rest = db[h_len:]
    try:
        separator = rest.index(1)
    except ValueError as exc:
        raise ValueError("Invalid padding separator.") from exc
    return rest[separator + 1 :]


def decrypt_search_payload(data_dir: Path, payload: str) -> dict:
    text = str(payload or "").strip()
    if not text or len(text) > MAX_PAYLOAD_CHARS:
        raise ValueError("Invalid encrypted payload.")
    try:
        ciphertext = base64.b64decode(text, validate=True)
    except Exception as exc:
        raise ValueError("Invalid encrypted payload encoding.") from exc
    n, _e, d, _jwk = _load_or_create_key(data_dir)
    plaintext = rsa_oaep_decrypt(n, d, ciphertext)
    try:
        value = json.loads(plaintext.decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid encrypted search request.") from exc
    if not isinstance(value, dict):
        raise ValueError("Invalid encrypted search request.")
    return value


def rsa_oaep_encrypt(jwk: dict, message: bytes) -> bytes:
    """Test helper implementing the same RSA-OAEP SHA-256 encryption as WebCrypto."""
    def decode(value: str) -> bytes:
        padded = value + "=" * ((4 - len(value) % 4) % 4)
        return base64.urlsafe_b64decode(padded.encode("ascii"))

    n = int.from_bytes(decode(jwk["n"]), "big")
    e = int.from_bytes(decode(jwk["e"]), "big")
    k = (n.bit_length() + 7) // 8
    h_len = 32
    if len(message) > k - 2 * h_len - 2:
        raise ValueError("Message too long.")
    l_hash = hashlib.sha256(b"").digest()
    ps = b"\x00" * (k - len(message) - 2 * h_len - 2)
    db = l_hash + ps + b"\x01" + message
    seed = os.urandom(h_len)
    masked_db = _xor(db, _mgf1_sha256(seed, k - h_len - 1))
    masked_seed = _xor(seed, _mgf1_sha256(masked_db, h_len))
    encoded = b"\x00" + masked_seed + masked_db
    return pow(int.from_bytes(encoded, "big"), e, n).to_bytes(k, "big")
