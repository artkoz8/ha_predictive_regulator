"""Typed model of the installation, free of Home Assistant types.

The model is built once per setup of the config entry and never changes while the
entry is loaded: every change of the configuration reloads the entry.

Items refer to each other by subentry_id, which does not change when an item is
renamed.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from .inputs import InputId, Quantity, SourceId


@dataclass(frozen=True, slots=True)
class RegulatorSettings:
    """Main setpoint in °C; every other parameter is in the parameter registry."""

    setpoint: float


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
    # A source of the solar irradiance of the home; no room takes it.
    SOLAR_SENSOR = "solar_sensor"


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
    """Kind of an item of an exclusion.

    A circuit is never left out, and neither is the home: only their source lists
    can be cut down.
    """

    SETTINGS = "settings"
    CIRCUIT = "circuit"
    ZONE = "zone"
    DEVICE = "device"
    ROOM = "room"
    COUPLING = "coupling"
    HOME = "home"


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
    # The domain or the device class of the entity does not fit the device kind, or
    # the kind of a sensor does not fit its source list.
    ENTITY_MISMATCH = "entity_mismatch"
    # Another device uses the entity already.
    DUPLICATE_ENTITY = "duplicate_entity"
    # A zone of a room or of a coupling is not in the model.
    MISSING_ZONE = "missing_zone"
    # A device of a room or of a source list is not in the model; only that
    # reference is left out.
    MISSING_DEVICE = "missing_device"
    # A valve switch of a room serves a room of another zone; only that reference
    # is left out.
    SWITCH_IN_OTHER_ZONE = "switch_in_other_zone"
    # A sensor of a room belongs to another room; only that reference is left out.
    SENSOR_IN_OTHER_ROOM = "sensor_in_other_room"
    # A solar sensor is in a room; only that reference is left out.
    SOLAR_SENSOR_IN_ROOM = "solar_sensor_in_room"
    # A sensor of a source list belongs to a room; only that entry is left out.
    SENSOR_IN_ROOM = "sensor_in_room"
    # A sensor of a source list is on a list of another quantity, which keeps it.
    SENSOR_OF_OTHER_QUANTITY = "sensor_of_other_quantity"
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

    A room with a reference left out stays in the model and has an exclusion too, and
    so does the holder of a source list with an entry left out.
    """

    # subentry_id of the item, SETTINGS_ITEM_ID for the regulator settings, or the
    # key of the stored list for a source list of the home.
    item_id: str
    kind: ItemKind
    reason: ExclusionReason
    # The references behind the reason; none for invalid data or settings, or for a
    # list that cannot be read. A room or a list can lose several devices for
    # different reasons: all of them are listed, and reason is the one of the first.
    references: tuple[Reference, ...] = ()
    # The quantity of the source list the exclusion is about; None for any other.
    source_list: Quantity | None = None


@dataclass(frozen=True, slots=True)
class LogicalInput:
    """A logical input with the sources the regulator may use, the best first."""

    input_id: InputId
    sources: tuple[SourceId, ...] = ()


# An installation with nothing configured has the inputs of the home, with no source.
_EMPTY_HOME_INPUTS: Final = (
    LogicalInput(InputId(Quantity.OUTDOOR_TEMPERATURE)),
    LogicalInput(InputId(Quantity.SOLAR_IRRADIANCE)),
)


@dataclass(frozen=True, slots=True)
class InstallationModel:
    """The installation as the regulator uses it.

    Items keep the order of the subentries. Exclusions list every item left out or
    cut down, at most once each. Every zone of the model has an input of the floor,
    every circuit one of the water, and the home one of the outdoor temperature and
    one of the solar irradiance, also when their lists are empty.
    """

    settings: RegulatorSettings
    circuits: tuple[Circuit, ...] = ()
    zones: tuple[Zone, ...] = ()
    rooms: tuple[Room, ...] = ()
    devices: tuple[Device, ...] = ()
    couplings: tuple[Coupling, ...] = ()
    exclusions: tuple[Exclusion, ...] = ()
    inputs: tuple[LogicalInput, ...] = _EMPTY_HOME_INPUTS
