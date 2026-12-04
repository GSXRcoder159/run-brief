"""Bank webhook signatures.

The bank sends ``Bank-Signature: t=<unix seconds>,v1=<hex>`` where the hex
value is HMAC-SHA256 over ``"<t>." + raw body`` keyed with the shared secret.
Several ``v1`` entries may be present while the bank rotates secrets.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable

SIGNATURE_HEADER = "Bank-Signature"


class SignatureError(Exception):
    pass


def compute_signature(secret: str, timestamp: int, body: bytes) -> str:
    message = str(timestamp).encode() + b"." + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def sign(secret: str, body: bytes, timestamp: int | None = None) -> str:
    """Build a header value. Used by tests and the local replay tool."""
    ts = int(time.time()) if timestamp is None else timestamp
    return f"t={ts},v1={compute_signature(secret, ts, body)}"


def parse_header(header: str) -> tuple[int, list[str]]:
    timestamp: int | None = None
    signatures: list[str] = []
    for part in header.split(","):
        key, sep, value = part.strip().partition("=")
        if not sep:
            continue
        if key == "t":
            try:
                timestamp = int(value)
            except ValueError:
                raise SignatureError("malformed timestamp") from None
        elif key == "v1":
            signatures.append(value)
    if timestamp is None:
        raise SignatureError("missing timestamp")
    if not signatures:
        raise SignatureError("missing v1 signature")
    return timestamp, signatures


def verify(
    secret: str,
    body: bytes,
    header: str | None,
    tolerance_seconds: int = 300,
    now: Callable[[], float] = time.time,
) -> int:
    """Raise SignatureError unless ``header`` is a valid, fresh signature of ``body``.

    Returns the signed timestamp.
    """
    if not header:
        raise SignatureError("missing signature header")
    timestamp, signatures = parse_header(header)
    if abs(now() - timestamp) > tolerance_seconds:
        raise SignatureError("timestamp outside tolerance")
    expected = compute_signature(secret, timestamp, body)
    if not any(hmac.compare_digest(expected, candidate) for candidate in signatures):
        raise SignatureError("signature mismatch")
    return timestamp
