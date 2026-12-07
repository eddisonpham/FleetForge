"""Keyed random function (docs/07 section 2).

Every random choice in the core is a pure function of (master seed, stream, keys).
There is no generator state, so draws can never depend on consumption order.
"""

from __future__ import annotations

import hashlib
from typing import Final

STREAM_DEMAND: Final = "demand"
STREAM_GRASP: Final = "grasp"
STREAM_ONSET: Final = "onset"
STREAM_MARK: Final = "mark"
STREAM_SENSOR: Final = "sensor"
STREAM_CTRL: Final = "ctrl"

_DOMAIN_PREFIX: Final = b"FFv1"


def encode_draw(master_seed: int, stream: str, keys: tuple[int, ...]) -> bytes:
    """Return the exact byte string hashed by :func:`draw` (docs/07 section 2 step 1)."""
    stream_bytes = stream.encode("utf-8")
    if len(stream_bytes) > 255:
        raise ValueError("stream name must fit in one byte of UTF-8")
    if len(keys) > 255:
        raise ValueError("at most 255 keys are supported")
    payload = bytearray(_DOMAIN_PREFIX)
    payload += int(master_seed).to_bytes(8, "big", signed=False)
    payload.append(len(stream_bytes))
    payload += stream_bytes
    payload.append(len(keys))
    for key in keys:
        payload += int(key).to_bytes(8, "big", signed=True)
    return bytes(payload)


def draw(master_seed: int, stream: str, *keys: int) -> int:
    """Return an unsigned 64-bit keyed draw (docs/07 section 2).

    Deterministic across platforms and independent of any other draw.
    """
    payload = encode_draw(master_seed, stream, tuple(keys))
    digest = hashlib.blake2b(payload, digest_size=8).digest()
    return int.from_bytes(digest, "big", signed=False)


def draw_mod(master_seed: int, stream: str, n: int, *keys: int) -> int:
    """Return ``draw(...) % n``; ``n`` must be positive."""
    if n <= 0:
        raise ValueError("modulus must be positive")
    return draw(master_seed, stream, *keys) % n


__all__ = [
    "STREAM_CTRL",
    "STREAM_DEMAND",
    "STREAM_GRASP",
    "STREAM_MARK",
    "STREAM_ONSET",
    "STREAM_SENSOR",
    "draw",
    "draw_mod",
    "encode_draw",
]
