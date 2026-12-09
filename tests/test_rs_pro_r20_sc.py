"""RS PRO R20 SC (product 6952): light status publications on an imported mesh."""

from __future__ import annotations

import asyncio

import pytest
from test_import_setup import integration as integration
from test_l270_support import lamp as lamp


@pytest.fixture
def r20(lamp):
    """An imported R20 SC: light 0x12, LC 0x13, sensors 0x14/0x15 -> 0x13."""
    lamp.entry.data.update(
        product_id=6952,
        existing_mesh=True,
        unicast_address=0x12,
        source_address=0x7F01,
    )
    lamp.coordinator.entry.options = {"report_light_changes": True}
    mesh = lamp.mesh
    lamp.coordinator.elements = [
        mesh.ElementComposition(0x12, {0x1000, 0x1300, 0x1200}, set()),
        mesh.ElementComposition(0x13, {0x1000, 0x130F, 0x1310}, set()),
        mesh.ElementComposition(0x14, {0x1100, 0x1101}, set()),
        mesh.ElementComposition(0x15, {0x1100, 0x1101}, set()),
    ]
    original = lamp.node.request.side_effect

    lamp.bound = {}

    async def reply(dst, opcode, parameters, expected, **kwargs):
        if opcode == 0x804B:  # SIG Model App Get
            key = int.from_bytes(parameters[:2], "little")
            packed = lamp.bound.get(key, b"\x00\x00")
            return dst, b"\x00" + parameters + packed
        _src, status = await original(256, opcode, parameters, expected, **kwargs)
        return dst, status

    lamp.node.request.side_effect = reply
    return lamp


def _writes(lamp):
    return [
        call.args[2]
        for call in lamp.node.request.await_args_list
        if call.args[1] == 0x03
    ]


def test_unpublished_light_models_report_to_home_assistant(r20):
    asyncio.run(r20.coordinator._async_setup_status_publications())
    assert _writes(r20) == [
        bytes.fromhex("1200017f0000ff00000013"),
        bytes.fromhex("1300017f0000ff00000f13"),
    ]
    # Sensor -> LC routing of the app is never touched.
    assert all(key[0] in (0x12, 0x13) for key in r20.publications)


def test_app_configured_publication_is_left_alone(r20):
    r20.publications[(0x12, 0x1300)] = bytes.fromhex("120001c00000ff00000013")
    asyncio.run(r20.coordinator._async_setup_status_publications())
    assert _writes(r20) == [bytes.fromhex("1300017f0000ff00000f13")]
    record = r20.coordinator.model_publications["0012_1300"]
    assert record["skipped"] and record["current_target"] == 0xC001


def test_existing_publication_to_home_assistant_is_not_rewritten(r20):
    asyncio.run(r20.coordinator._async_setup_status_publications())
    asyncio.run(r20.coordinator._async_setup_status_publications())
    assert len(_writes(r20)) == 2


def test_disabled_by_default(r20):
    r20.coordinator.entry.options = {}
    asyncio.run(r20.coordinator._async_setup_status_publications())
    assert r20.node.request.await_count == 0


@pytest.mark.parametrize(
    "changes", [{"product_id": 7643}, {"existing_mesh": False}, {"source_address": 0}]
)
def test_other_setups_are_not_configured(r20, changes):
    r20.entry.data.update(changes)
    asyncio.run(r20.coordinator._async_setup_status_publications())
    assert _writes(r20) == []


def test_publication_uses_the_bound_app_key_index(r20):
    r20.bound[0x12] = b"\x05\x00"  # AppKey index 5
    asyncio.run(r20.coordinator._async_setup_status_publications())
    assert _writes(r20)[0] == bytes.fromhex("1200017f0500ff00000013")


def test_ambiguous_app_key_binding_is_not_published(r20):
    r20.bound[0x12] = b"\x00\x10\x00"  # AppKey indexes 0 and 1
    asyncio.run(r20.coordinator._async_setup_status_publications())
    assert _writes(r20) == [bytes.fromhex("1300017f0000ff00000f13")]
