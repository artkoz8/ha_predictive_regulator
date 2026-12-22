"""Typed model of the installation, free of Home Assistant types.

The model is built once per setup of the config entry and never changes while the
entry is loaded: every change of the configuration reloads the entry.

Items refer to each other by subentry_id, which does not change when an item is
renamed.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final


@dataclass(frozen=True, slots=True)
class RegulatorSettings:
    """Main setpoint and bounds of the comfort correction, in °C."""

    setpoint: float
    # Lowest correction below the setpoint, at most 0.
    offset_lower: float
    # Highest correction above the setpoint, at least 0.
    offset_upper: float


@dataclass(frozen=True, slots=True)
class Circuit:
    """A heating circuit."""

    subentry_id: str
    name: str


@dataclass(frozen=True, slots=True)
class Zone:
    """A zone, heated by exactly one circuit."""

    subentry_id: str
    name: str
    circuit_id: str


class DeviceKind(StrEnum):
    """What a device of the regulator is; set when it is added, never changed."""

    VALVE_SWITCH = "valve_switch"
    TEMPERATURE_SENSOR = "temperature_sensor"
    HUMIDITY_SENSOR = "humidity_sensor"


class OpenState(StrEnum):
    """State of the switch of a valve in which the valve is open."""

    ON = "on"
    OFF = "off"


@dataclass(frozen=True, slots=True)
class Device:
    """A device of the regulator: one entity of Home Assistant in one role."""

    subentry_id: str
    name: str
    kind: DeviceKind
    entity_id: str
    # Set for a valve switch, None for a sensor.
    open_state: OpenState | None


class ItemKind(StrEnum):
    """Kind of a configured item of the installation."""

    SETTINGS = "settings"
    CIRCUIT = "circuit"
    ZONE = "zone"
    DEVICE = "device"


class ExclusionReason(StrEnum):
    """Why a configured item is left out of the model."""

    # A stored setting has a wrong type, is out of range or is off the step; the
    # defaults then replace all settings.
    INVALID_SETTINGS = "invalid_settings"
    # A field of the stored data of an item is missing or has no allowed value.
    INVALID_DATA = "invalid_data"
    # The circuit of a zone is not in the model.
    MISSING_CIRCUIT = "missing_circuit"
    # The entity of a device is not in the entity registry.
    MISSING_ENTITY = "missing_entity"
    # The entity is disabled in the registry, so it never has a state.
    ENTITY_DISABLED = "entity_disabled"
    # The domain or the device class of the entity does not fit the device kind.
    ENTITY_MISMATCH = "entity_mismatch"
    # Another device uses the entity already.
    DUPLICATE_ENTITY = "duplicate_entity"


# Identifier of the regulator settings in exclusions; items use their subentry_id.
SETTINGS_ITEM_ID: Final = "settings"


@dataclass(frozen=True, slots=True)
class Exclusion:
    """A configured item left out of the model, with the reason."""

    # subentry_id of the item, or SETTINGS_ITEM_ID for the regulator settings.
    item_id: str
    kind: ItemKind
    reason: ExclusionReason


@dataclass(frozen=True, slots=True)
class InstallationModel:
    """The installation as the regulator uses it.

    Rooms and couplings are not configurable yet, so their tuples are always empty.
    Items keep the order of the subentries. Exclusions list every item left out, at
    most once each.
    """

    settings: RegulatorSettings
    circuits: tuple[Circuit, ...] = ()
    zones: tuple[Zone, ...] = ()
    rooms: tuple[()] = ()
    devices: tuple[Device, ...] = ()
    couplings: tuple[()] = ()
    exclusions: tuple[Exclusion, ...] = ()
