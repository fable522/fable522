"""Keyed randomness: every random quantity is a deterministic function of (world key, label).

Common random numbers across policies: the n-th attempt at the same thing has the same outcome
regardless of which policy asks, and policies cannot shift the stream by consuming draws.
"""
import hashlib
import struct

_SCALE = 1.0 / 18446744073709551616.0  # 2**-64


def u(key: bytes, *label) -> float:
    h = hashlib.sha256(key + repr(label).encode()).digest()
    return struct.unpack(">Q", h[:8])[0] * _SCALE


def world_key(family: str, stream: str, index: int, secret: bytes = b"") -> bytes:
    return hashlib.sha256(f"{family}|{stream}|{index}".encode() + secret).digest()


def cat(x: float, probs) -> int:
    acc = 0.0
    for i, p in enumerate(probs):
        acc += p
        if x < acc:
            return i
    return len(probs) - 1
