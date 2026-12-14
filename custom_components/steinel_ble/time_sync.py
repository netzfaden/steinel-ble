"""Bluetooth Mesh Time Server encoding (Mesh Model 1.1, section 5.1.1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

# Mesh TAI seconds count from 2000-01-01T00:00:00 TAI.
MESH_TAI_EPOCH_UNIX = 946684800
# TAI-UTC since 2017-01-01; no leap second has been scheduled since.
DEFAULT_TAI_UTC = 37


@dataclass(frozen=True)
class MeshTime:
    """A decoded Time Status."""

    unix: float
    zone_minutes: int
    tai_utc: int
    authority: bool
    uncertainty: int


def decode_time_status(data: bytes) -> MeshTime | None:
    """Return the device clock, or None while TAI seconds are unknown (0)."""
    if len(data) < 10:
        return None
    tai_seconds = int.from_bytes(data[:5], "little")
    if tai_seconds == 0:
        return None
    flags = int.from_bytes(data[7:9], "little")
    tai_utc = (flags >> 1) - 255
    return MeshTime(
        unix=MESH_TAI_EPOCH_UNIX + tai_seconds + data[5] / 256 - tai_utc,
        zone_minutes=(data[9] - 64) * 15,
        tai_utc=tai_utc,
        authority=bool(flags & 1),
        uncertainty=data[6],
    )


def encode_time_set(
    unix: float, zone_minutes: int, tai_utc: int = DEFAULT_TAI_UTC
) -> bytes:
    """Encode Time Set parameters for a UTC timestamp and local zone offset."""
    tai = unix - MESH_TAI_EPOCH_UNIX + tai_utc
    seconds = int(tai)
    subsecond = int((tai - seconds) * 256) & 0xFF
    zone = max(0, min(0xFF, round(zone_minutes / 15) + 64))
    flags = ((tai_utc + 255) << 1) & 0xFFFF  # Time Authority 0: not a GPS clock.
    return (
        seconds.to_bytes(5, "little")
        + bytes((subsecond, 0))  # Uncertainty: 0 (unit 10 ms).
        + flags.to_bytes(2, "little")
        + bytes((zone,))
    )


@dataclass(frozen=True)
class ScheduleEntry:
    """A Scheduler Action entry (Mesh Model 1.1, section 5.1.4.2)."""

    index: int
    year: int
    month: int
    day: int
    hour: int
    minute: int
    second: int
    day_of_week: int
    action: int
    transition: int
    scene: int


SCHEDULER_ACTION_SCENE_RECALL = 0x2
_SCHEDULE_FIELDS = (
    ("index", 4),
    ("year", 7),
    ("month", 12),
    ("day", 5),
    ("hour", 5),
    ("minute", 6),
    ("second", 6),
    ("day_of_week", 7),
    ("action", 4),
    ("transition", 8),
    ("scene", 16),
)


def decode_schedule_entry(data: bytes) -> ScheduleEntry:
    """Unpack the 80-bit little-endian Scheduler Register entry."""
    if len(data) != 10:
        raise ValueError(f"Scheduler Action Status must be 10 bytes: {data.hex()}")
    value = int.from_bytes(data, "little")
    fields: dict[str, int] = {}
    for name, bits in _SCHEDULE_FIELDS:
        fields[name] = value & ((1 << bits) - 1)
        value >>= bits
    return ScheduleEntry(**fields)


def scheduled_scene(entries: list[ScheduleEntry], local: datetime) -> int | None:
    """Return the scene the scheduler would have recalled last before `local`.

    Only daily or weekly entries with a fixed time (any year, month and day)
    are considered; entries with random or repeating times are ignored, as is
    a schedule that contains none of the former.
    """
    candidates: list[tuple[datetime, int]] = []
    for entry in entries:
        if (
            entry.action != SCHEDULER_ACTION_SCENE_RECALL
            or entry.scene == 0
            or entry.year != 0x64
            or entry.month != 0xFFF
            or entry.day != 0
            or entry.hour > 23
            or entry.minute > 59
            or entry.second > 59
            or not entry.day_of_week
        ):
            continue
        for days_back in range(8):
            day = local - timedelta(days=days_back)
            if not entry.day_of_week & (1 << day.weekday()):
                continue
            moment = day.replace(
                hour=entry.hour,
                minute=entry.minute,
                second=entry.second,
                microsecond=0,
            )
            if moment <= local:
                candidates.append((moment, entry.scene))
                break
    if not candidates:
        return None
    return max(candidates)[1]
