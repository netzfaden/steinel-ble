"""Tests for Mesh Time Server encoding."""

import importlib.util
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "steinel_time_sync",
    Path(__file__).parents[1] / "custom_components/steinel_ble/time_sync.py",
)
time_sync = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = time_sync
spec.loader.exec_module(time_sync)


def test_decode_status():
    """Time Status in the format reported by an RS PRO R20 SC."""
    value = time_sync.decode_time_status(bytes.fromhex("4597552f00c000480244"))
    assert value.tai_utc == 37
    assert value.zone_minutes == 60
    assert not value.authority
    # 2025-03-01T10:00:00.75Z
    assert value.unix == pytest.approx(1740823200.75)


def test_unknown_time_is_none():
    assert time_sync.decode_time_status(bytes(5)) is None
    assert time_sync.decode_time_status(bytes(10)) is None


@pytest.mark.parametrize("zone", [-300, 0, 60, 120, 345])
def test_encode_round_trip(zone):
    unix = 1740823200.5
    data = time_sync.encode_time_set(unix, zone)
    assert len(data) == 10
    value = time_sync.decode_time_status(data)
    assert value.unix == pytest.approx(unix, abs=1 / 256)
    assert value.zone_minutes == zone
    assert value.tai_utc == 37


# Daily day/night schedule with the entry layout an RS PRO R20 SC reports.
R20_SCHEDULE = [
    "40fe7f603ce02f000300",  # 06:30:00 scene 3 (day)
    "41fe7f609dfd2f000300",  # 22:14:59 scene 3
    "42fe7f601fe02f000800",  # 22:15:00 scene 8 (night)
    "43fe7f60bafd2f000300",  # 06:29:59 scene 3
]


def _entries():
    return [time_sync.decode_schedule_entry(bytes.fromhex(h)) for h in R20_SCHEDULE]


def test_decode_schedule_entry():
    entry = _entries()[2]
    assert (entry.index, entry.hour, entry.minute, entry.second) == (2, 22, 15, 0)
    assert entry.scene == 8 and entry.action == 2 and entry.day_of_week == 0x7F


@pytest.mark.parametrize(
    ("clock", "scene"),
    [
        ("2025-03-05 20:00:00", 3),
        ("2025-03-05 22:15:00", 8),
        ("2025-03-06 02:00:00", 8),
        ("2025-03-06 06:29:58", 8),
        ("2025-03-06 06:29:59", 3),
        ("2025-03-06 06:30:00", 3),
    ],
)
def test_scheduled_scene(clock, scene):
    from datetime import datetime

    local = datetime.fromisoformat(clock)
    assert time_sync.scheduled_scene(_entries(), local) == scene


def test_weekday_mask_and_wildcards():
    from datetime import datetime

    entries = _entries()
    # Only Sunday (bit 6) for the night entry: Wednesday evening stays day.
    entries[2] = time_sync.ScheduleEntry(**{**entries[2].__dict__, "day_of_week": 64})
    wednesday = datetime.fromisoformat("2025-03-05 23:30:00")
    assert time_sync.scheduled_scene(entries, wednesday) == 3
    # Random/any hour entries are ignored rather than guessed.
    random = time_sync.ScheduleEntry(**{**entries[0].__dict__, "hour": 0x19})
    assert time_sync.scheduled_scene([random], wednesday) is None
