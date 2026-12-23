"""Building the installation model from the stored configuration.

Nothing here reads Home Assistant: the input is plain data that can be serialised,
so the rules run and are tested without hass. No input makes these functions raise;
an invalid item becomes an exclusion of the model instead.
"""

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from .const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_OPEN_STATE,
    CONF_SETPOINT,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    OFFSET_LOWER_LIMITS,
    OFFSET_UPPER_LIMITS,
    SETPOINT_LIMITS,
    SETTING_DECIMALS,
    SETTING_STEP,
    SETTING_STEP_TOLERANCE,
    SETTINGS_LIMITS,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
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
    OpenState,
    Reference,
    RegulatorSettings,
    Room,
    Zone,
)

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
}


DEFAULT_SETTINGS = RegulatorSettings(
    setpoint=SETPOINT_LIMITS.default,
    offset_lower=OFFSET_LOWER_LIMITS.default,
    offset_upper=OFFSET_UPPER_LIMITS.default,
)


def is_on_step(value: float) -> bool:
    """Return whether the value is a multiple of the setting step.

    A sum such as 18.1 + 0.1 gives 18.200000000000003, so the check allows a tiny
    distance from the multiple instead of comparing exactly. NaN, an infinity and
    a number too large to count its steps are off the step.
    """
    try:
        steps = value / SETTING_STEP
    except OverflowError:
        return False
    if not math.isfinite(steps):
        return False
    return abs(steps - round(steps)) < SETTING_STEP_TOLERANCE


def _setting_value(
    raw: Mapping[str, object], key: str, limits: SettingLimits
) -> float | None:
    """Return the setting under the key, its default when missing, None if invalid."""
    if key not in raw:
        return limits.default
    value = raw[key]
    # bool is an int in Python, but true and false are not temperatures.
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    # A negated range refuses NaN too, which compares false with any bound.
    if not limits.minimum <= value <= limits.maximum:
        return None
    if not is_on_step(value):
        return None
    return round(float(value), SETTING_DECIMALS)


def read_settings(raw: Mapping[str, object]) -> RegulatorSettings | InvalidSettings:
    """Return the settings, or the keys of every invalid value.

    A missing key takes its default. A present value must be a number (not a bool)
    within the range of its setting and on the step; it is rounded to the step.
    """
    setpoint = _setting_value(raw, CONF_SETPOINT, SETPOINT_LIMITS)
    offset_lower = _setting_value(raw, CONF_OFFSET_LOWER, OFFSET_LOWER_LIMITS)
    offset_upper = _setting_value(raw, CONF_OFFSET_UPPER, OFFSET_UPPER_LIMITS)
    if setpoint is None or offset_lower is None or offset_upper is None:
        return InvalidSettings(
            keys=tuple(
                key
                for key, limits in SETTINGS_LIMITS.items()
                if _setting_value(raw, key, limits) is None
            )
        )
    return RegulatorSettings(
        setpoint=setpoint, offset_lower=offset_lower, offset_upper=offset_upper
    )


def settings_options(settings: RegulatorSettings) -> dict[str, object]:
    """Return the settings in the stored form of the entry options."""
    return {
        CONF_SETPOINT: settings.setpoint,
        CONF_OFFSET_LOWER: settings.offset_lower,
        CONF_OFFSET_UPPER: settings.offset_upper,
    }


def settings_with_setpoint(
    raw: Mapping[str, object], setpoint: float
) -> RegulatorSettings | InvalidSettings:
    """Return the stored settings with a new setpoint, or the keys still invalid.

    The new setpoint replaces the stored one, even an invalid one, and passes the
    same rules, so it comes back rounded to the step. An invalid stored bound of the
    offset is reported, not replaced by its default.
    """
    return read_settings({**raw, CONF_SETPOINT: setpoint})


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


def zone_data(values: ZoneValues) -> dict[str, object]:
    """Return the values of a zone in the stored form of the subentry data."""
    return {CONF_CIRCUIT_ID: values.circuit_id}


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


def _each_once(items: Iterable[str]) -> tuple[str, ...]:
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
    )
