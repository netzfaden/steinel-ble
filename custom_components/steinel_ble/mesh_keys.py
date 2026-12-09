"""Bluetooth Mesh key index packing (Mesh Protocol 1.1, section 4.3.1.1)."""

from __future__ import annotations


def unpack_key_indexes(data: bytes) -> list[int]:
    """Unpack 12-bit key indexes: two per three octets, a last one in two."""
    if len(data) % 3 == 1:
        raise ValueError(f"Truncated key index list: {data.hex()}")
    indexes: list[int] = []
    offset = 0
    while len(data) - offset >= 3:
        value = int.from_bytes(data[offset : offset + 3], "little")
        indexes += [value & 0x0FFF, value >> 12]
        offset += 3
    if offset < len(data):
        indexes.append(int.from_bytes(data[offset:], "little") & 0x0FFF)
    return indexes
