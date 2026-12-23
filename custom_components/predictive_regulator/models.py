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
    """A zone, heated by exactly one circuit.

    Its devices are those of all its rooms, each listed once, in the order of the
    rooms. The tuples hold subentry_ids of devices.

    excluded_device_ids are the devices its rooms refer to but the zone does not
    get, also devices that no longer exist. The tuple does not say whether such a
    device was a switch or a sensor.
    """

    subentry_id: str
    name: str
    circuit_id: str
    switch_ids: tuple[str, ...] = ()
    temperature_sensor_ids: tuple[str, ...] = ()
    humidity_sensor_ids: tuple[str, ...] = ()
    excluded_device_ids: tuple[str, ...] = ()

    @property
    def controlled(self) -> bool:
        """Return whether the zone has a valve switch the regulator can drive."""
        return bool(self.switch_ids)


@dataclass(frozen=True, slots=True)
class Room:
    """A room, part of exactly one zone; its circuit is the one of the zone."""

    subentry_id: str
    name: str
    zone_id: str
    # subentry_ids of its devices, each listed once. A valve switch may serve
    # several rooms of one zone, a sensor belongs to one room.
    device_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Coupling:
    """Thermal influence between two different zones, without a direction."""

    subentry_id: str
    # zone_a is the lower subentry_id, so that values for each direction can be
    # added later.
    zone_a: str
    zone_b: str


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
    """Kind of an item that can be left out of the model; a circuit never is."""

    SETTINGS = "settings"
    ZONE = "zone"
    DEVICE = "device"
    ROOM = "room"
    COUPLING = "coupling"


class ExclusionReason(StrEnum):
    """Why a configured item, or one reference of it, is left out of the model."""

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
    # A zone of a room or of a coupling is not in the model.
    MISSING_ZONE = "missing_zone"
    # A device of a room is not in the model; only that reference is left out.
    MISSING_DEVICE = "missing_device"
    # A valve switch of a room serves a room of another zone; only that reference
    # is left out.
    SWITCH_IN_OTHER_ZONE = "switch_in_other_zone"
    # A sensor of a room belongs to another room; only that reference is left out.
    SENSOR_IN_OTHER_ROOM = "sensor_in_other_room"
    # Both sides of a coupling are one zone.
    SAME_ZONE = "same_zone"
    # Another coupling has the same two zones, in either order.
    DUPLICATE_COUPLING = "duplicate_coupling"


# Identifier of the regulator settings in exclusions; items use their subentry_id.
SETTINGS_ITEM_ID: Final = "settings"


@dataclass(frozen=True, slots=True)
class Reference:
    """A reference of an item that the model cannot use, with what names it."""

    reason: ExclusionReason
    # What is referred to: the title of an item, or the entity_id of a device.
    # None when nothing names it: the item was removed, or the reason names only
    # the holders.
    name: str | None = None
    # Titles of the items that have it already, when the reason is a conflict.
    holders: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Exclusion:
    """A configured item left out of the model, with the reason.

    A room with a reference left out stays in the model and has an exclusion too.
    """

    # subentry_id of the item, or SETTINGS_ITEM_ID for the regulator settings.
    item_id: str
    kind: ItemKind
    reason: ExclusionReason
    # The references behind the reason; none for invalid data or settings. A room
    # can lose several devices for different reasons: all of them are listed, and
    # reason is the one of the first.
    references: tuple[Reference, ...] = ()


@dataclass(frozen=True, slots=True)
class InstallationModel:
    """The installation as the regulator uses it.

    Items keep the order of the subentries. Exclusions list every item left out or
    cut down, at most once each.
    """

    settings: RegulatorSettings
    circuits: tuple[Circuit, ...] = ()
    zones: tuple[Zone, ...] = ()
    rooms: tuple[Room, ...] = ()
    devices: tuple[Device, ...] = ()
    couplings: tuple[Coupling, ...] = ()
    exclusions: tuple[Exclusion, ...] = ()
