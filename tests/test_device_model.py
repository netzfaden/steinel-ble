"""Device registry model names for known STEINEL product IDs."""

from __future__ import annotations

import types

import pytest
from test_import_setup import integration as integration


@pytest.mark.parametrize(
    ("product_id", "model"),
    [
        (6952, "RS PRO R20 SC"),
        ("6939", "L 830 SC"),
        (1234, "Connect product 1234"),
        (None, "Connect Bluetooth Mesh"),
    ],
)
def test_device_model_name(integration, product_id, model):
    data = {"address": "AA:BB:CC:DD:EE:FF"}
    if product_id is not None:
        data["product_id"] = product_id
    entry = types.SimpleNamespace(entry_id="t", title="Lamp", options={}, data=data)
    coordinator = integration.coordinator.SteinelCoordinator(
        types.SimpleNamespace(data={}), entry
    )
    info = coordinator.device_info
    assert info["model"] == model
    assert info.get("model_id") == (None if product_id is None else str(product_id))
