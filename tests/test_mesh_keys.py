"""Tests for packed 12-bit Mesh key index lists."""

import importlib.util
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "steinel_mesh_keys",
    Path(__file__).parents[1] / "custom_components/steinel_ble/mesh_keys.py",
)
mesh_keys = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mesh_keys
spec.loader.exec_module(mesh_keys)


@pytest.mark.parametrize(
    ("data", "indexes"),
    [
        (b"", []),
        (b"\x00\x00", [0]),
        (b"\x05\x00", [5]),
        (b"\x01\x20\x00", [1, 2]),
        (b"\x01\x20\x00\xff\x0f", [1, 2, 0xFFF]),
    ],
)
def test_unpack_key_indexes(data, indexes):
    assert mesh_keys.unpack_key_indexes(data) == indexes


def test_truncated_list_is_rejected():
    with pytest.raises(ValueError):
        mesh_keys.unpack_key_indexes(b"\x01")
