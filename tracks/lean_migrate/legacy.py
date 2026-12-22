"""Unbounded-integer reference with the Rust port's input domain."""


def compute_overage(usage: int) -> int:
    if type(usage) is not int or not 0 <= usage <= 0xFFFFFFFF:
        raise ValueError("usage must be an unsigned 32-bit integer")
    return max(usage - 100, 0)
