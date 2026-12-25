"""Building the installation model from the stored configuration.

Nothing here reads Home Assistant: the input is plain data that can be serialised,
so the rules run and are tested without hass. No input makes these functions raise;
an invalid item becomes an exclusion of the model instead.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from .const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_FLOOR_SOURCES,
    CONF_KIND,
    CONF_OPEN_STATE,
    CONF_OUTDOOR_SOURCES,
    CONF_SETPOINT,
    CONF_SOLAR_SOURCES,
    CONF_WATER_SOURCES,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    SETPOINT_LIMITS,
    SETTING_STEP,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
from .inputs import InputId, Quantity, SourceId, SourceKind
from .models import (
    SETTINGS_ITEM_ID,
    Circuit,
    Coupling,
    Device,
    DeviceKind,
    Exclusion,
    ExclusionReason,
    InstallationModel,
    ItemKind,
    LogicalInput,
    OpenState,
    Reference,
    RegulatorSettings,
    Room,
    Zone,
)
from .parameters import Bounds, NumberFault, read_number

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from .const import SettingLimits


@dataclass(frozen=True, slots=True)
class SubentryRecord:
    """A stored config subentry, as plain data."""

    subentry_id: str
    subentry_type: str
    title: str
    data: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class RegistryEntity:
    """What the model needs of one entity in the entity registry of HA."""

    domain: str
    # device_class, or original_device_class when the user set none.
    device_class: str | None
    disabled: bool


@dataclass(frozen=True, slots=True)
class InvalidSettings:
    """Keys of the settings whose values are invalid, in the order of the form."""

    keys: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ZoneValues:
    """Valid values of the data of a zone."""

    circuit_id: str


@dataclass(frozen=True, slots=True)
class DeviceValues:
    """Valid values of the data of a device."""

    kind: DeviceKind
    entity_id: str
    open_state: OpenState | None


@dataclass(frozen=True, slots=True)
class RoomValues:
    """Valid values of the data of a room; its devices are checked one by one."""

    zone_id: str
    device_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CouplingValues:
    """Valid values of the data of a coupling; zone_a is the lower subentry_id."""

    zone_a: str
    zone_b: str


@dataclass(frozen=True, slots=True)
class EntityRequirement:
    """What the entity of a device kind must be."""

    domain: str
    # None: any class, or none.
    device_class: str | None


DEVICE_ENTITIES: Final[Mapping[DeviceKind, EntityRequirement]] = {
    DeviceKind.VALVE_SWITCH: EntityRequirement(domain="switch", device_class=None),
    DeviceKind.TEMPERATURE_SENSOR: EntityRequirement(
        domain="sensor", device_class="temperature"
    ),
    DeviceKind.HUMIDITY_SENSOR: EntityRequirement(
        domain="sensor", device_class="humidity"
    ),
    # W/m². A light sensor in lux has the class illuminance and is not taken.
    DeviceKind.SOLAR_SENSOR: EntityRequirement(
        domain="sensor", device_class="irradiance"
    ),
}


# The key of the stored source list of each quantity.
SOURCE_LIST_KEYS: Final[Mapping[Quantity, str]] = {
    Quantity.FLOOR_TEMPERATURE: CONF_FLOOR_SOURCES,
    Quantity.WATER_TEMPERATURE: CONF_WATER_SOURCES,
    Quantity.OUTDOOR_TEMPERATURE: CONF_OUTDOOR_SOURCES,
    Quantity.SOLAR_IRRADIANCE: CONF_SOLAR_SOURCES,
}

# The kind of sensor a list of each quantity takes.
SOURCE_DEVICE_KINDS: Final[Mapping[Quantity, DeviceKind]] = {
    Quantity.FLOOR_TEMPERATURE: DeviceKind.TEMPERATURE_SENSOR,
    Quantity.WATER_TEMPERATURE: DeviceKind.TEMPERATURE_SENSOR,
    Quantity.OUTDOOR_TEMPERATURE: DeviceKind.TEMPERATURE_SENSOR,
    Quantity.SOLAR_IRRADIANCE: DeviceKind.SOLAR_SENSOR,
}

# The lists of the home are in the options, in this order.
HOME_QUANTITIES: Final = (Quantity.OUTDOOR_TEMPERATURE, Quantity.SOLAR_IRRADIANCE)
# The quantity of the list in the data of an item of a type.
_LIST_HOLDERS: Final[Mapping[str, Quantity]] = {
    SUBENTRY_ZONE: Quantity.FLOOR_TEMPERATURE,
    SUBENTRY_CIRCUIT: Quantity.WATER_TEMPERATURE,
}


DEFAULT_SETTINGS = RegulatorSettings(setpoint=SETPOINT_LIMITS.default)


def _setting_value(
    raw: Mapping[str, object], key: str, limits: SettingLimits
) -> float | None:
    """Return the setting under the key, its default when missing, None if invalid."""
    if key not in raw:
        return limits.default
    value = read_number(raw[key], Bounds(limits.minimum, limits.maximum), SETTING_STEP)
    return None if isinstance(value, NumberFault) else value


def read_settings(raw: Mapping[str, object]) -> RegulatorSettings | InvalidSettings:
    """Return the settings, or the keys of every invalid value.

    A missing key takes its default. A present value must be a number (not a bool)
    within the range of its setting and on the step; it is rounded to the step. Keys
    of no setting are ignored.
    """
    setpoint = _setting_value(raw, CONF_SETPOINT, SETPOINT_LIMITS)
    if setpoint is None:
        return InvalidSettings(keys=(CONF_SETPOINT,))
    return RegulatorSettings(setpoint=setpoint)


def effective_setpoint(raw: Mapping[str, object]) -> float:
    """Return the setpoint in use: the stored one, the default when it is invalid."""
    settings = read_settings(raw)
    if isinstance(settings, InvalidSettings):
        return DEFAULT_SETTINGS.setpoint
    return settings.setpoint


def settings_options(
    options: Mapping[str, object], settings: RegulatorSettings
) -> dict[str, object]:
    """Return the entry options with the settings replaced.

    The other options, such as the source lists of the home, stay as they are.
    """
    return {**options, CONF_SETPOINT: settings.setpoint}


# --- Items: one set of rules for the forms and the model --------------------------


def normalized_name(name: str) -> str:
    """Return the form of a name in which two names of one item type are compared.

    Letter case and spaces at the ends or repeated inside do not tell names apart.
    Only the forms require unique names: the model refers to items by subentry_id.
    """
    return " ".join(name.split()).casefold()


def read_zone(
    data: Mapping[str, object], circuit_ids: Collection[str]
) -> ZoneValues | ExclusionReason:
    """Return the values of a zone, or why they make no zone."""
    circuit_id = data.get(CONF_CIRCUIT_ID)
    if not isinstance(circuit_id, str):
        return ExclusionReason.INVALID_DATA
    if circuit_id not in circuit_ids:
        return ExclusionReason.MISSING_CIRCUIT
    return ZoneValues(circuit_id=circuit_id)


def zone_data(
    values: ZoneValues, floor_sources: Sequence[str] = ()
) -> dict[str, object]:
    """Return a zone and its floor list in the stored form of the subentry data."""
    data: dict[str, object] = {CONF_CIRCUIT_ID: values.circuit_id}
    return data | source_list_data(Quantity.FLOOR_TEMPERATURE, floor_sources)


def circuit_data(water_sources: Sequence[str]) -> dict[str, object]:
    """Return the water list in the stored form of the data of a circuit."""
    return source_list_data(Quantity.WATER_TEMPERATURE, water_sources)


def read_device_kind(data: Mapping[str, object]) -> DeviceKind | None:
    """Return the kind of a device, or None when the stored one is unknown."""
    value = data.get(CONF_KIND)
    return next((kind for kind in DeviceKind if kind == value), None)


def read_open_state(data: Mapping[str, object]) -> OpenState | None:
    """Return the state that means an open valve, or None when there is none."""
    value = data.get(CONF_OPEN_STATE)
    return next((state for state in OpenState if state == value), None)


def read_device(
    data: Mapping[str, object],
    registry_view: Mapping[str, RegistryEntity],
    claimed_entity_ids: Collection[str],
) -> DeviceValues | ExclusionReason:
    """Return the values of a device, or why they make no device.

    claimed_entity_ids are entities other devices have, because an entity makes at
    most one device: the form passes those of every other stored device, the model
    those of the devices it accepted. A valve switch needs the state that means
    open; a sensor has none, so a stored one is not read.
    """
    kind = read_device_kind(data)
    entity_id = data.get(CONF_ENTITY_ID)
    if kind is None or not isinstance(entity_id, str):
        return ExclusionReason.INVALID_DATA
    open_state: OpenState | None = None
    if kind is DeviceKind.VALVE_SWITCH:
        open_state = read_open_state(data)
        if open_state is None:
            return ExclusionReason.INVALID_DATA
    entity = registry_view.get(entity_id)
    if entity is None:
        return ExclusionReason.MISSING_ENTITY
    if entity.disabled:
        return ExclusionReason.ENTITY_DISABLED
    required = DEVICE_ENTITIES[kind]
    if entity.domain != required.domain or (
        required.device_class is not None
        and entity.device_class != required.device_class
    ):
        return ExclusionReason.ENTITY_MISMATCH
    if entity_id in claimed_entity_ids:
        return ExclusionReason.DUPLICATE_ENTITY
    return DeviceValues(kind=kind, entity_id=entity_id, open_state=open_state)


def device_data(values: DeviceValues) -> dict[str, object]:
    """Return the values of a device in the stored form of the subentry data."""
    data: dict[str, object] = {
        CONF_KIND: values.kind.value,
        CONF_ENTITY_ID: values.entity_id,
    }
    if values.open_state is not None:
        data[CONF_OPEN_STATE] = values.open_state.value
    return data


def device_entity_ids(subentries: Iterable[SubentryRecord]) -> list[str]:
    """Return the entity_ids the devices among the subentries refer to."""
    return [
        entity_id
        for record in subentries
        if record.subentry_type == SUBENTRY_DEVICE
        and isinstance(entity_id := record.data.get(CONF_ENTITY_ID), str)
    ]


def _each_once[T](items: Iterable[T]) -> tuple[T, ...]:
    """Return the items without repeats, in the order of their first occurrence."""
    # Not dict.fromkeys: its value type is Any.
    return tuple({item: item for item in items})


def stored_device_ids(data: Mapping[str, object]) -> tuple[str, ...] | None:
    """Return the devices of a room, each once, or None if they are no list of ids."""
    value = data.get(CONF_DEVICE_IDS)
    if not isinstance(value, list):
        return None
    device_ids = [item for item in value if isinstance(item, str)]
    if len(device_ids) != len(value):
        return None
    return _each_once(device_ids)


def read_room(
    data: Mapping[str, object], zone_ids: Collection[str]
) -> RoomValues | ExclusionReason:
    """Return the values of a room, or why they make no room.

    The devices are only read here; room_device_reason checks each of them.
    """
    zone_id = data.get(CONF_ZONE_ID)
    device_ids = stored_device_ids(data)
    if not isinstance(zone_id, str) or device_ids is None:
        return ExclusionReason.INVALID_DATA
    if zone_id not in zone_ids:
        return ExclusionReason.MISSING_ZONE
    return RoomValues(zone_id=zone_id, device_ids=device_ids)


def room_device_reason(
    device_id: str,
    zone_id: str,
    zone_ids: Collection[str],
    device_kinds: Mapping[str, DeviceKind],
    zones_of_device: Mapping[str, Collection[str]],
) -> ExclusionReason | None:
    """Return why a room of the zone cannot have the device, or None if it can.

    zones_of_device holds, for every device of another room, the zones of those
    rooms: the form passes all other stored rooms, the model the rooms before this
    one. A valve switch may serve rooms of one zone, a sensor belongs to one room.
    zone_ids are the zones that exist: the form passes every stored zone, the model
    those it accepted. A room whose zone is gone keeps its sensors, but does not hold
    a valve switch: its zone never comes back.
    """
    kind = device_kinds.get(device_id)
    if kind is None:
        return ExclusionReason.MISSING_DEVICE
    if kind is DeviceKind.SOLAR_SENSOR:
        return ExclusionReason.SOLAR_SENSOR_IN_ROOM
    zones = zones_of_device.get(device_id, ())
    if kind is DeviceKind.VALVE_SWITCH:
        if any(other != zone_id and other in zone_ids for other in zones):
            return ExclusionReason.SWITCH_IN_OTHER_ZONE
    elif zones:
        return ExclusionReason.SENSOR_IN_OTHER_ROOM
    return None


def room_device_zones(subentries: Iterable[SubentryRecord]) -> dict[str, set[str]]:
    """Return, for every device of a room among the subentries, the zones of its rooms.

    A zone that is gone is returned too; room_device_reason tells what it holds.
    """
    zones: dict[str, set[str]] = {}
    for record in subentries:
        zone_id = record.data.get(CONF_ZONE_ID)
        if record.subentry_type != SUBENTRY_ROOM or not isinstance(zone_id, str):
            continue
        for device_id in stored_device_ids(record.data) or ():
            zones.setdefault(device_id, set()).add(zone_id)
    return zones


def room_data(values: RoomValues) -> dict[str, object]:
    """Return the values of a room in the stored form of the subentry data."""
    return {CONF_ZONE_ID: values.zone_id, CONF_DEVICE_IDS: list(values.device_ids)}


def _source_device_id(item: object) -> str | None:
    """Return the sensor of an entry of a source list, None if it names none.

    Only sensors are sources so far, so an entry of another kind of source is one
    the regulator cannot use.
    """
    if not isinstance(item, dict):
        return None
    # Typed: a value of a dict read from HA is Any.
    kind: object = item.get(CONF_KIND)
    device_id: object = item.get(CONF_DEVICE_ID)
    if kind != SourceKind.SENSOR or not isinstance(device_id, str):
        return None
    return device_id


def source_device_ids(
    data: Mapping[str, object], quantity: Quantity
) -> tuple[str | None, ...] | None:
    """Return the sensor of every entry of the stored list of a quantity, in order.

    A missing list is empty; None means that the stored value is no list. An entry
    that names no sensor is None.
    """
    value = data.get(SOURCE_LIST_KEYS[quantity], [])
    if not isinstance(value, list):
        return None
    return tuple(_source_device_id(item) for item in value)


def source_list_data(
    quantity: Quantity, device_ids: Sequence[str]
) -> dict[str, object]:
    """Return a source list in the stored form; an empty one is not stored."""
    if not device_ids:
        return {}
    entries = [
        {CONF_KIND: SourceKind.SENSOR.value, CONF_DEVICE_ID: device_id}
        for device_id in _each_once(device_ids)
    ]
    return {SOURCE_LIST_KEYS[quantity]: entries}


def home_sources_options(
    options: Mapping[str, object], lists: Mapping[Quantity, Sequence[str]]
) -> dict[str, object]:
    """Return the entry options with the given source lists of the home replaced.

    The other options, such as the setpoint, stay as they are.
    """
    replaced = {SOURCE_LIST_KEYS[quantity] for quantity in lists}
    data = {key: value for key, value in options.items() if key not in replaced}
    for quantity, device_ids in lists.items():
        data |= source_list_data(quantity, device_ids)
    return data


def source_device_reason(
    device_id: str,
    quantity: Quantity,
    device_kinds: Mapping[str, DeviceKind],
    room_device_ids: Collection[str],
    quantities_of_device: Mapping[str, Collection[Quantity]],
) -> ExclusionReason | None:
    """Return why a list of the quantity cannot have the device, or None if it can.

    A sensor has one role: a room, or the lists of one quantity. room_device_ids are
    the devices of the stored rooms, which win over the lists. quantities_of_device
    holds the quantities of the lists a sensor is on: the form passes those of every
    other stored list, the model those of the lists before this one.
    """
    kind = device_kinds.get(device_id)
    if kind is None:
        return ExclusionReason.MISSING_DEVICE
    if kind is not SOURCE_DEVICE_KINDS[quantity]:
        return ExclusionReason.ENTITY_MISMATCH
    # A room does not take a solar sensor, so none holds it.
    if kind is not DeviceKind.SOLAR_SENSOR and device_id in room_device_ids:
        return ExclusionReason.SENSOR_IN_ROOM
    if any(other is not quantity for other in quantities_of_device.get(device_id, ())):
        return ExclusionReason.SENSOR_OF_OTHER_QUANTITY
    return None


def listed_quantities(
    subentries: Iterable[SubentryRecord],
    options: Mapping[str, object],
    device_kinds: Mapping[str, DeviceKind],
) -> dict[str, set[Quantity]]:
    """Return, for every sensor on a stored list, the quantities of its lists.

    Every stored list counts, also one of a zone the model leaves out. An entry with
    a device of a kind its list cannot take is not counted.
    """
    places = [
        (quantity, record.data)
        for record in subentries
        if (quantity := _LIST_HOLDERS.get(record.subentry_type)) is not None
    ]
    places += [(quantity, options) for quantity in HOME_QUANTITIES]
    listed: dict[str, set[Quantity]] = {}
    for quantity, data in places:
        for device_id in source_device_ids(data, quantity) or ():
            if device_id is None:
                continue
            if device_kinds.get(device_id) is SOURCE_DEVICE_KINDS[quantity]:
                listed.setdefault(device_id, set()).add(quantity)
    return listed


def coupling_pair(zone_a: str, zone_b: str) -> CouplingValues:
    """Return the two zones as a pair in the stored order."""
    lower, higher = sorted((zone_a, zone_b))
    return CouplingValues(zone_a=lower, zone_b=higher)


def read_coupling(
    data: Mapping[str, object],
    zone_ids: Collection[str],
    claimed_pairs: Collection[CouplingValues],
) -> CouplingValues | ExclusionReason:
    """Return the values of a coupling, or why they make no coupling.

    claimed_pairs are the zones of other couplings: the form passes those of every
    other stored coupling, the model those of the couplings it accepted.
    """
    zone_a = data.get(CONF_ZONE_A)
    zone_b = data.get(CONF_ZONE_B)
    if not isinstance(zone_a, str) or not isinstance(zone_b, str):
        return ExclusionReason.INVALID_DATA
    if zone_a not in zone_ids or zone_b not in zone_ids:
        return ExclusionReason.MISSING_ZONE
    if zone_a == zone_b:
        return ExclusionReason.SAME_ZONE
    pair = coupling_pair(zone_a, zone_b)
    if pair in claimed_pairs:
        return ExclusionReason.DUPLICATE_COUPLING
    return pair


def coupling_pairs(subentries: Iterable[SubentryRecord]) -> set[CouplingValues]:
    """Return the pairs of zones the couplings among the subentries refer to."""
    return {
        coupling_pair(zone_a, zone_b)
        for record in subentries
        if record.subentry_type == SUBENTRY_COUPLING
        and isinstance(zone_a := record.data.get(CONF_ZONE_A), str)
        and isinstance(zone_b := record.data.get(CONF_ZONE_B), str)
    }


def coupling_data(values: CouplingValues) -> dict[str, object]:
    """Return the values of a coupling in the stored form of the subentry data."""
    return {CONF_ZONE_A: values.zone_a, CONF_ZONE_B: values.zone_b}


def coupling_title(values: CouplingValues, zone_titles: Mapping[str, str]) -> str:
    """Return the title of a coupling, made of the titles of its zones.

    Stripped as the forms store every title: a zone renamed by the command of HA can
    have an empty one.
    """
    return f"{zone_titles[values.zone_a]} - {zone_titles[values.zone_b]}".strip()


def coupling_titles(subentries: Sequence[SubentryRecord]) -> dict[str, str]:
    """Return the title of every coupling of two stored zones, by subentry_id.

    Every stored zone counts, also one the model leaves out, and no pair is claimed,
    so a duplicate coupling gets its title too. A coupling of a removed zone, of one
    zone with itself or with damaged data is not returned: it keeps its title.
    """
    zone_titles = _titles(subentries, SUBENTRY_ZONE)
    titles: dict[str, str] = {}
    for record in subentries:
        if record.subentry_type != SUBENTRY_COUPLING:
            continue
        values = read_coupling(record.data, zone_titles, ())
        if isinstance(values, CouplingValues):
            titles[record.subentry_id] = coupling_title(values, zone_titles)
    return titles


# --- The references the model leaves out -------------------------------------------


def _titles(subentries: Sequence[SubentryRecord], subentry_type: str) -> dict[str, str]:
    """Return the title of every stored item of a type, left out or not."""
    return {
        record.subentry_id: record.title
        for record in subentries
        if record.subentry_type == subentry_type
    }


def _referred(
    data: Mapping[str, object], key: str, titles: Mapping[str, str]
) -> str | None:
    """Return the title of the item referred to under the key, None if it is gone."""
    item_id = data.get(key)
    return titles.get(item_id) if isinstance(item_id, str) else None


def _device_references(
    reason: ExclusionReason,
    data: Mapping[str, object],
    claimed: Mapping[str, str],
) -> tuple[Reference, ...]:
    """Return the entity a left out device refers to, and who has it already.

    claimed maps an entity_id to the title of the device that has it.
    """
    entity_id = data.get(CONF_ENTITY_ID)
    if reason is ExclusionReason.INVALID_DATA or not isinstance(entity_id, str):
        return ()
    holders = (
        (claimed[entity_id],) if reason is ExclusionReason.DUPLICATE_ENTITY else ()
    )
    return (Reference(reason, entity_id, holders),)


def _coupling_references(
    reason: ExclusionReason,
    data: Mapping[str, object],
    zone_ids: Collection[str],
    zone_titles: Mapping[str, str],
    claimed: Mapping[CouplingValues, str],
) -> tuple[Reference, ...]:
    """Return the zones, or the other coupling, that keep a coupling out.

    claimed maps a pair of zones to the title of the coupling that has it.
    """
    zone_a = data.get(CONF_ZONE_A)
    zone_b = data.get(CONF_ZONE_B)
    if not isinstance(zone_a, str) or not isinstance(zone_b, str):
        return ()
    if reason is ExclusionReason.DUPLICATE_COUPLING:
        return (Reference(reason, holders=(claimed[coupling_pair(zone_a, zone_b)],)),)
    if reason is ExclusionReason.SAME_ZONE:
        return (Reference(reason, zone_titles.get(zone_a)),)
    return tuple(
        Reference(reason, zone_titles.get(zone_id))
        for zone_id in _each_once((zone_a, zone_b))
        if zone_id not in zone_ids
    )


def _build_rooms(
    subentries: Sequence[SubentryRecord],
    zone_ids: Collection[str],
    device_kinds: Mapping[str, DeviceKind],
    exclusions: list[Exclusion],
) -> tuple[tuple[Room, ...], dict[str, list[str]]]:
    """Return the rooms, without the references they cannot have.

    Of two rooms that cannot share a device, the first in the order of the
    subentries keeps it. A room with references left out stays and gets one
    exclusion that lists all of them. The second value maps a zone to the devices
    left out of its rooms.
    """
    rooms: list[Room] = []
    zones_of_device: dict[str, set[str]] = {}
    left_out: dict[str, list[str]] = {}
    zone_titles = _titles(subentries, SUBENTRY_ZONE)
    device_titles = _titles(subentries, SUBENTRY_DEVICE)
    for record in subentries:
        if record.subentry_type != SUBENTRY_ROOM:
            continue
        values = read_room(record.data, zone_ids)
        if isinstance(values, ExclusionReason):
            references = (
                (Reference(values, _referred(record.data, CONF_ZONE_ID, zone_titles)),)
                if values is ExclusionReason.MISSING_ZONE
                else ()
            )
            exclusions.append(
                Exclusion(record.subentry_id, ItemKind.ROOM, values, references)
            )
            continue
        kept: list[str] = []
        dropped: list[Reference] = []
        for device_id in values.device_ids:
            reason = room_device_reason(
                device_id, values.zone_id, zone_ids, device_kinds, zones_of_device
            )
            if reason is None:
                kept.append(device_id)
                continue
            # A switch is held by the rooms of other zones, a sensor by any room.
            # No room of the model holds a device the model does not have.
            holders = tuple(
                room.name
                for room in rooms
                if device_id in room.device_ids
                and (
                    reason is ExclusionReason.SENSOR_IN_OTHER_ROOM
                    or room.zone_id != values.zone_id
                )
            )
            dropped.append(Reference(reason, device_titles.get(device_id), holders))
            left_out.setdefault(values.zone_id, []).append(device_id)
        if dropped:
            exclusions.append(
                Exclusion(
                    record.subentry_id,
                    ItemKind.ROOM,
                    dropped[0].reason,
                    tuple(dropped),
                )
            )
        for device_id in kept:
            zones_of_device.setdefault(device_id, set()).add(values.zone_id)
        rooms.append(
            Room(record.subentry_id, record.title, values.zone_id, tuple(kept))
        )
    return tuple(rooms), left_out


def _build_couplings(
    subentries: Sequence[SubentryRecord],
    zone_ids: Collection[str],
    exclusions: list[Exclusion],
) -> tuple[Coupling, ...]:
    """Return the couplings; of two with the same zones the first one stays."""
    couplings: list[Coupling] = []
    claimed: dict[CouplingValues, str] = {}
    zone_titles = _titles(subentries, SUBENTRY_ZONE)
    for record in subentries:
        if record.subentry_type != SUBENTRY_COUPLING:
            continue
        values = read_coupling(record.data, zone_ids, claimed)
        if isinstance(values, ExclusionReason):
            references = _coupling_references(
                values, record.data, zone_ids, zone_titles, claimed
            )
            exclusions.append(
                Exclusion(record.subentry_id, ItemKind.COUPLING, values, references)
            )
            continue
        claimed[values] = record.title
        couplings.append(Coupling(record.subentry_id, values.zone_a, values.zone_b))
    return tuple(couplings)


def _with_devices(
    zone: Zone,
    rooms: Sequence[Room],
    device_kinds: Mapping[str, DeviceKind],
    left_out: Sequence[str],
) -> Zone:
    """Return the zone with the devices of its rooms, each once."""
    device_ids = _each_once(
        device_id
        for room in rooms
        if room.zone_id == zone.subentry_id
        for device_id in room.device_ids
    )

    def _of_kind(kind: DeviceKind) -> tuple[str, ...]:
        return tuple(item for item in device_ids if device_kinds[item] is kind)

    return replace(
        zone,
        switch_ids=_of_kind(DeviceKind.VALVE_SWITCH),
        temperature_sensor_ids=_of_kind(DeviceKind.TEMPERATURE_SENSOR),
        humidity_sensor_ids=_of_kind(DeviceKind.HUMIDITY_SENSOR),
        # A sensor left out of one room may still come from another of the zone.
        excluded_device_ids=_each_once(
            item for item in left_out if item not in device_ids
        ),
    )


def _build_inputs(
    subentries: Sequence[SubentryRecord],
    options: Mapping[str, object],
    zones: Sequence[Zone],
    circuits: Sequence[Circuit],
    devices: Sequence[Device],
    exclusions: list[Exclusion],
) -> tuple[LogicalInput, ...]:
    """Return the inputs of the zones, the circuits and the home with their sources.

    A sensor of a room is on no list, also of a room the model leaves out. A sensor
    is on the lists of one quantity: of two the one built first keeps it, in the order
    floor, water, outdoor temperature, solar irradiance. A repeated entry is dropped
    without a word. A list with entries left out, or one that cannot be read, gets
    one exclusion.
    """
    data_of = {record.subentry_id: record.data for record in subentries}
    floors = [
        (
            InputId(Quantity.FLOOR_TEMPERATURE, zone.subentry_id),
            ItemKind.ZONE,
            zone.subentry_id,
            data_of[zone.subentry_id],
        )
        for zone in zones
    ]
    waters = [
        (
            InputId(Quantity.WATER_TEMPERATURE, circuit.subentry_id),
            ItemKind.CIRCUIT,
            circuit.subentry_id,
            data_of[circuit.subentry_id],
        )
        for circuit in circuits
    ]
    home = [
        (InputId(quantity), ItemKind.HOME, SOURCE_LIST_KEYS[quantity], options)
        for quantity in HOME_QUANTITIES
    ]

    by_id = {device.subentry_id: device for device in devices}
    device_kinds = {device.subentry_id: device.kind for device in devices}
    device_titles = _titles(subentries, SUBENTRY_DEVICE)
    room_device_ids = room_device_zones(subentries)
    claimed: dict[str, set[Quantity]] = {}
    inputs: list[LogicalInput] = []
    for input_id, item_kind, item_id, data in (*floors, *waters, *home):
        quantity = input_id.quantity
        stored = source_device_ids(data, quantity)
        sources: list[SourceId] = []
        dropped: list[Reference] = []
        for device_id in _each_once(stored or ()):
            if device_id is None:
                dropped.append(Reference(ExclusionReason.INVALID_DATA))
                continue
            reason = source_device_reason(
                device_id, quantity, device_kinds, room_device_ids, claimed
            )
            if reason is None:
                entity_id = by_id[device_id].entity_id
                sources.append(SourceId(SourceKind.SENSOR, device_id, entity_id))
                claimed.setdefault(device_id, set()).add(quantity)
                continue
            holders = (
                _room_titles(subentries, device_id)
                if reason is ExclusionReason.SENSOR_IN_ROOM
                else ()
            )
            dropped.append(Reference(reason, device_titles.get(device_id), holders))
        inputs.append(LogicalInput(input_id, tuple(sources)))
        if stored is None or dropped:
            reason = dropped[0].reason if dropped else ExclusionReason.INVALID_DATA
            exclusions.append(
                Exclusion(item_id, item_kind, reason, tuple(dropped), quantity)
            )
    return tuple(inputs)


def _room_titles(
    subentries: Sequence[SubentryRecord], device_id: str
) -> tuple[str, ...]:
    """Return the titles of the stored rooms that have the device."""
    return tuple(
        record.title
        for record in subentries
        if record.subentry_type == SUBENTRY_ROOM
        and device_id in (stored_device_ids(record.data) or ())
    )


def build_model(
    subentries: Sequence[SubentryRecord],
    options: Mapping[str, object],
    registry_view: Mapping[str, RegistryEntity],
) -> InstallationModel:
    """Return the model of the installation; never raises.

    registry_view maps an entity_id to its data in the entity registry. An invalid
    item is left out and reported as an exclusion; invalid stored settings are
    replaced as a whole by the defaults. Of two devices with one entity, the first
    in the order of the subentries stays. A room or a coupling of a zone that is not
    in the model is left out too. Subentries of other types are not read.
    """
    exclusions: list[Exclusion] = []
    settings = read_settings(options)
    if isinstance(settings, InvalidSettings):
        settings = DEFAULT_SETTINGS
        exclusions.append(
            Exclusion(
                item_id=SETTINGS_ITEM_ID,
                kind=ItemKind.SETTINGS,
                reason=ExclusionReason.INVALID_SETTINGS,
            )
        )

    circuits = tuple(
        Circuit(subentry_id=record.subentry_id, name=record.title)
        for record in subentries
        if record.subentry_type == SUBENTRY_CIRCUIT
    )
    circuit_ids = {circuit.subentry_id for circuit in circuits}

    zones: list[Zone] = []
    devices: list[Device] = []
    references: tuple[Reference, ...]
    # entity_id to the title of the device that has it.
    claimed: dict[str, str] = {}
    for record in subentries:
        if record.subentry_type == SUBENTRY_ZONE:
            zone = read_zone(record.data, circuit_ids)
            if isinstance(zone, ExclusionReason):
                # Circuits are never left out, so a missing one was removed.
                references = (
                    (Reference(zone),)
                    if zone is ExclusionReason.MISSING_CIRCUIT
                    else ()
                )
                exclusions.append(
                    Exclusion(record.subentry_id, ItemKind.ZONE, zone, references)
                )
                continue
            zones.append(Zone(record.subentry_id, record.title, zone.circuit_id))
        elif record.subentry_type == SUBENTRY_DEVICE:
            device = read_device(record.data, registry_view, claimed)
            if isinstance(device, ExclusionReason):
                references = _device_references(device, record.data, claimed)
                exclusions.append(
                    Exclusion(record.subentry_id, ItemKind.DEVICE, device, references)
                )
                continue
            claimed[device.entity_id] = record.title
            devices.append(
                Device(
                    subentry_id=record.subentry_id,
                    name=record.title,
                    kind=device.kind,
                    entity_id=device.entity_id,
                    open_state=device.open_state,
                )
            )

    zone_ids = {zone.subentry_id for zone in zones}
    device_kinds = {device.subentry_id: device.kind for device in devices}
    rooms, left_out = _build_rooms(subentries, zone_ids, device_kinds, exclusions)
    couplings = _build_couplings(subentries, zone_ids, exclusions)
    inputs = _build_inputs(subentries, options, zones, circuits, devices, exclusions)

    return InstallationModel(
        settings=settings,
        circuits=circuits,
        zones=tuple(
            _with_devices(zone, rooms, device_kinds, left_out.get(zone.subentry_id, []))
            for zone in zones
        ),
        rooms=rooms,
        devices=tuple(devices),
        couplings=couplings,
        exclusions=tuple(exclusions),
        inputs=inputs,
    )
