"""Evaluation of the sensors and the logical inputs in the control cycle.

Every sensor of the model is read once, then every input takes its source from the
readings of its list. A failure of one of them is logged and that one counts as
without a value, so it stops no other.
"""

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from . import schema
from .inputs import (
    Measure,
    Quantity,
    Selection,
    SourceId,
    SourceKind,
    number_missing_since,
    select_source,
    sensor_reading,
)
from .models import DeviceKind
from .parameters import (
    FLOOR_QUALITY_THRESHOLD,
    OUTDOOR_QUALITY_THRESHOLD,
    SILENCE_LIMIT,
    SOLAR_QUALITY_THRESHOLD,
    WATER_QUALITY_THRESHOLD,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from homeassistant.core import HomeAssistant

    from .inputs import InputId, Reading, SensorSnapshot
    from .models import Device, InstallationModel, LogicalInput
    from .parameter_store import ParameterRegistry

_LOGGER = logging.getLogger(__name__)

# What each kind of device measures; a valve switch is no sensor.
_MEASURES: Final[Mapping[DeviceKind, Measure]] = {
    DeviceKind.TEMPERATURE_SENSOR: Measure.TEMPERATURE,
    DeviceKind.HUMIDITY_SENSOR: Measure.HUMIDITY,
    DeviceKind.SOLAR_SENSOR: Measure.IRRADIANCE,
}

_THRESHOLDS: Final[Mapping[Quantity, str]] = {
    Quantity.FLOOR_TEMPERATURE: FLOOR_QUALITY_THRESHOLD,
    Quantity.WATER_TEMPERATURE: WATER_QUALITY_THRESHOLD,
    Quantity.OUTDOOR_TEMPERATURE: OUTDOOR_QUALITY_THRESHOLD,
    Quantity.SOLAR_IRRADIANCE: SOLAR_QUALITY_THRESHOLD,
}


@dataclass(frozen=True, slots=True)
class SensorState:
    """What one evaluation found about a sensor of the model."""

    # subentry_id of the device of the regulator.
    device_id: str
    entity_id: str
    # None: the evaluation of the sensor failed.
    snapshot: SensorSnapshot | None
    # None: no valid reading.
    reading: Reading | None
    # Since when the sensor has no correct number; None: it has one.
    missing_since: datetime | None


@dataclass(frozen=True, slots=True)
class Evaluation:
    """The sensors and the inputs as one cycle found them."""

    time: datetime
    # Every sensor of the model by subentry_id; no valve switch.
    sensors: Mapping[str, SensorState]
    # Every input of the model.
    inputs: Mapping[InputId, Selection]


class InputMonitor:
    """Evaluate the sensors and inputs of a loaded entry.

    It remembers since when a sensor has no correct number, so a reload of the entry
    counts that time from the start.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        model: InstallationModel,
        parameters: ParameterRegistry,
    ) -> None:
        self._hass = hass
        self._model = model
        self._parameters = parameters
        # By sensor and entity.
        self._missing_since: dict[tuple[str, str], datetime] = {}

    def evaluate(self, now: datetime) -> Evaluation:
        """Return the sensors and inputs as they are now."""
        # Read at every evaluation: a change of a parameter reloads nothing.
        values = self._parameters.state
        silence_limit = timedelta(minutes=values.value(SILENCE_LIMIT))
        sensors = {
            device.subentry_id: self._sensor(
                device, measure, now=now, silence_limit=silence_limit
            )
            for device in self._model.devices
            if (measure := _MEASURES.get(device.kind)) is not None
        }
        readings = {
            state.reading.source: state.reading
            for state in sensors.values()
            if state.reading is not None
        }
        inputs = {
            item.input_id: self._input(
                item,
                readings,
                threshold=values.value(_THRESHOLDS[item.input_id.quantity]),
            )
            for item in self._model.inputs
        }
        return Evaluation(now, sensors, inputs)

    def _sensor(
        self,
        device: Device,
        measure: Measure,
        *,
        now: datetime,
        silence_limit: timedelta,
    ) -> SensorState:
        key = (device.subentry_id, device.entity_id)
        source = SourceId(SourceKind.SENSOR, device.subentry_id, device.entity_id)
        since = self._missing_since.get(key)
        try:
            snapshot = schema.sensor_snapshot(self._hass, device.entity_id, measure)
            since = number_missing_since(snapshot, since, now=now)
            reading = sensor_reading(
                snapshot, source, now=now, silence_limit=silence_limit
            )
        except Exception:
            _LOGGER.exception("The sensor %s cannot be evaluated", device.entity_id)
            # What was remembered stays, so that the failure changes nothing of it.
            return SensorState(*key, None, None, since)
        if since is None:
            self._missing_since.pop(key, None)
        else:
            self._missing_since[key] = since
        return SensorState(*key, snapshot, reading, since)

    def _input(
        self,
        logical_input: LogicalInput,
        readings: Mapping[SourceId, Reading],
        *,
        threshold: float,
    ) -> Selection:
        try:
            return select_source(
                [readings.get(source) for source in logical_input.sources],
                threshold=threshold,
            )
        except Exception:
            _LOGGER.exception("The input %s cannot be chosen", logical_input.input_id)
            return Selection(value=None, measurement=None)
