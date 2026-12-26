"""Rules of the logical inputs and of the sensors, free of Home Assistant types.

The caller passes a snapshot of a sensor and what it remembers from earlier
evaluations. Every time has a time zone. No value of a snapshot makes these
functions raise.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from .parameters import Bounds

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime, timedelta

# A sensor measures, so nothing makes its reading less trustworthy.
SENSOR_QUALITY: Final = 1.0

# Levels of a battery in percent. The issue appears below the first one and goes
# from the second one on, so a level moving around the first does not make it blink.
BATTERY_LOW_BELOW: Final = 5.0
BATTERY_RECOVERED_AT: Final = 20.0
# A number outside is no reading of a battery.
_PERCENT: Final = Bounds(0.0, 100.0)


class Quantity(StrEnum):
    """What a logical input tells the regulator."""

    FLOOR_TEMPERATURE = "floor_temperature"
    WATER_TEMPERATURE = "water_temperature"
    OUTDOOR_TEMPERATURE = "outdoor_temperature"
    SOLAR_IRRADIANCE = "solar_irradiance"


@dataclass(frozen=True, slots=True)
class InputId:
    """A logical input: a quantity of a zone, of a circuit or of the home."""

    quantity: Quantity
    # subentry_id of the zone or of the circuit; None for the home.
    owner_id: str | None = None


class Measure(StrEnum):
    """What a sensor measures; the number of its snapshot is in the unit of it."""

    TEMPERATURE = "temperature"
    HUMIDITY = "humidity"
    IRRADIANCE = "irradiance"


@dataclass(frozen=True, slots=True)
class Scale:
    """The unit of a measure and the numbers that are physically possible."""

    unit: str
    limits: Bounds


SCALES: Final[Mapping[Measure, Scale]] = {
    Measure.TEMPERATURE: Scale("°C", Bounds(-60.0, 120.0)),
    Measure.HUMIDITY: Scale("%", Bounds(0.0, 100.0)),
    Measure.IRRADIANCE: Scale("W/m²", Bounds(0.0, 2000.0)),
}


class SourceKind(StrEnum):
    """Where the value of an input comes from."""

    SENSOR = "sensor"
    WEATHER_SERVICE = "weather_service"
    VIRTUAL = "virtual"
    HEATING_CURVE = "heating_curve"

    @property
    def measured(self) -> bool:
        """Return whether the value is a measurement.

        Only a sensor is named, so a kind added later is not measured either.
        """
        return self is SourceKind.SENSOR


@dataclass(frozen=True, slots=True)
class SourceId:
    """One source; another entity of the same device is another source."""

    kind: SourceKind
    # subentry_id of the device of the regulator.
    device_id: str
    entity_id: str


@dataclass(frozen=True, slots=True)
class Reading:
    """What a source gives. No value is no reading, never a reading with holes."""

    value: float
    # From 0 to 1.
    quality: float
    # For a sensor the last report of its own device.
    read_at: datetime
    source: SourceId


@dataclass(frozen=True, slots=True)
class Battery:
    """The enabled battery entities of a sensor, one item each; None: no reading."""

    percents: tuple[float | None, ...] = ()
    # Of the yes/no entities: True means that the battery is low.
    low_flags: tuple[bool | None, ...] = ()


@dataclass(frozen=True, slots=True)
class SensorSnapshot:
    """What one evaluation knows about a sensor."""

    measure: Measure
    # None: no number in a unit of the measure.
    value: float | None
    # Last report of any entity of the own device of the sensor; None: none.
    last_report: datetime | None
    # The entity of the sensor is in the registry and enabled.
    entity_usable: bool
    battery: Battery


def _correct_value(sensor: SensorSnapshot) -> float | None:
    """Return the number of a usable entity when it is physically possible.

    NaN and the infinities lie in no limits.
    """
    value = sensor.value
    if not sensor.entity_usable or value is None:
        return None
    return value if SCALES[sensor.measure].limits.holds(value) else None


def _valid_value(
    sensor: SensorSnapshot, *, now: datetime, silence_limit: timedelta
) -> tuple[float, datetime] | None:
    """Return the correct number and the time of the last report, when fresh.

    A report as old as the limit, and one ahead of the clock, is fresh.
    """
    value = _correct_value(sensor)
    read_at = sensor.last_report
    if value is None or read_at is None or now - read_at > silence_limit:
        return None
    return value, read_at


def sensor_reading(
    sensor: SensorSnapshot,
    source: SourceId,
    *,
    now: datetime,
    silence_limit: timedelta,
) -> Reading | None:
    """Return the reading of the sensor, or None when it has no valid one."""
    valid = _valid_value(sensor, now=now, silence_limit=silence_limit)
    if valid is None:
        return None
    value, read_at = valid
    return Reading(value=value, quality=SENSOR_QUALITY, read_at=read_at, source=source)


@dataclass(frozen=True, slots=True)
class Selection:
    """What an input takes from its list; None: no value."""

    value: Reading | None
    # The first valid reading of a sensor, for the lockout.
    measurement: Reading | None


def select_source(readings: Sequence[Reading | None], *, threshold: float) -> Selection:
    """Choose from the readings in the order of the list; None: no valid reading.

    The value is the first reading of a quality not below the threshold. The
    threshold does not apply to the measurement.
    """
    valid = [reading for reading in readings if reading is not None]
    return Selection(
        value=next((r for r in valid if r.quality >= threshold), None),
        measurement=next((r for r in valid if r.source.kind.measured), None),
    )


def number_missing_since(
    sensor: SensorSnapshot, since: datetime | None, *, now: datetime
) -> datetime | None:
    """Return since when the sensor has no correct number; None: it has one.

    since is what the previous evaluation of the sensor returned. The times of the
    states of Home Assistant do not serve: every change of a state moves them, also
    one from -127 to -126.
    """
    if _correct_value(sensor) is not None:
        return None
    return now if since is None else since


def silence_issue(
    sensor: SensorSnapshot,
    *,
    missing_since: datetime | None,
    active: bool,
    now: datetime,
    silence_limit: timedelta,
) -> bool:
    """Return whether the sensor is to have the issue about silence.

    missing_since is the result of number_missing_since(); active says that the
    issue exists already. With a correct number the issue appears when the device
    is silent for longer than the limit. Without one only the time without a number
    counts, however long ago the device reported. It appears at once for a gone or
    disabled entity and stays until the sensor has a valid reading.
    """
    if _valid_value(sensor, now=now, silence_limit=silence_limit) is not None:
        return False
    if active or not sensor.entity_usable:
        return True
    start = missing_since if _correct_value(sensor) is None else sensor.last_report
    return start is not None and now - start > silence_limit


def battery_issue(battery: Battery, *, active: bool) -> bool:
    """Return whether the sensor is to have the issue about its battery.

    The lowest percent decides; the yes/no entities speak when there is none. The
    issue appears from the entities that have a reading, but an existing one (active)
    goes only when all of them have one. A sensor without a battery entity has no
    issue.
    """
    if not battery.percents and not battery.low_flags:
        return False
    levels = [
        level
        for level in battery.percents
        if level is not None and _PERCENT.holds(level)
    ]
    flags = [flag for flag in battery.low_flags if flag is not None]
    if not active:
        return min(levels) < BATTERY_LOW_BELOW if levels else any(flags)
    if len(levels) < len(battery.percents) or len(flags) < len(battery.low_flags):
        return True
    return min(levels) < BATTERY_RECOVERED_AT if levels else any(flags)
