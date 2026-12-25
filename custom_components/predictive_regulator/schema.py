"""Boundary between Home Assistant's untyped API and the typed integration.

Every value of a Home Assistant type that carries ``Any`` (flow results, entry
options, subentry data, the config entry of a flow, the data of a service call)
passes through this module and leaves it narrowed. ``cast`` keeps ``Any`` from
reaching the rest of the code: mypy does not report the operand of a cast, only its
result, so each result is cast to a type without ``Any``. This is the only module of
the integration that uses ``cast``.

The forms and the schemas of the service actions are built here too, from probatio,
which Home Assistant's API expects. The entity registry is read here as well, into
the plain data the rules of the model take, and so are the states and registries of
the sensors, into the snapshot the rules of the inputs take. The data of the
parameter registry file and its storage are defined here too.
"""

from typing import TYPE_CHECKING, TypedDict, cast

import probatio
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    PERCENTAGE,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    Platform,
    UnitOfTemperature,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector
from homeassistant.helpers.storage import Store
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_FLOOR_SOURCES,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    CONF_OUTDOOR_SOURCES,
    CONF_SETPOINT,
    CONF_SOLAR_SOURCES,
    CONF_WATER_SOURCES,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    DOMAIN,
    ISSUE_UNNAMED_ITEM,
    PARAMETERS_STORE_KEY,
    PARAMETERS_STORE_VERSION,
    SETPOINT_LIMITS,
    SETTING_STEP,
    SOURCE_HISTORY_STORE_KEY,
    SOURCE_HISTORY_STORE_VERSION,
    SUBENTRY_ZONE,
)
from .inputs import SCALES, Battery, Measure, SensorSnapshot
from .installation import DEVICE_ENTITIES, RegistryEntity, SubentryRecord
from .models import DeviceKind, OpenState
from .parameters import ParameterUnit
from .registry import Part

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping
    from datetime import datetime

    from homeassistant.config_entries import (
        ConfigSubentry,
        ConfigSubentryFlow,
        OptionsFlow,
    )
    from homeassistant.core import HomeAssistant, ServiceCall, State
    from homeassistant.data_entry_flow import FlowResultType

    from . import PredictiveRegulatorConfigEntry
    from .const import SettingLimits
    from .inputs import SourceId
    from .parameters import Bounds, ParameterDefinition
    from .registry import Position, RegistryState, SkippedPosition
    from .source_history import HistoryState


class FlowStep(TypedDict, total=False):
    """Result of a flow step, as the integration sees it: no field is Any."""

    type: FlowResultType
    flow_id: str
    step_id: str
    errors: dict[str, str] | None
    title: str
    data: Mapping[str, object]
    reason: str


# --- Schemas -----------------------------------------------------------------


def _setting_selector(limits: SettingLimits) -> selector.NumberSelector:
    # The selector refuses values outside min and max before the step runs, but it
    # does not check the step: the step of the config only drives the UI.
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=limits.minimum,
            max=limits.maximum,
            step=SETTING_STEP,
            unit_of_measurement="°C",
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def setpoint_form_schema() -> probatio.Schema:
    """Return the form of the main setpoint; the value comes as a suggestion."""
    fields: dict[probatio.Marker, object] = {
        probatio.Required(CONF_SETPOINT): _setting_selector(SETPOINT_LIMITS)
    }
    return probatio.Schema(fields)


def parameter_parts(definition: ParameterDefinition) -> tuple[Part, ...]:
    """Return the fields of a parameter: its value, of a tuned one also its range."""
    if definition.learning is None:
        return (Part.VALUE,)
    return (Part.VALUE, Part.LOWER, Part.UPPER)


def parameter_field(key: str, part: Part) -> str:
    """Return the name of a field of a parameter in a form."""
    return key if part is Part.VALUE else f"{key}_range_{part.value}"


def _parameter_selector(definition: ParameterDefinition) -> selector.NumberSelector:
    # The limits of a learned parameter are the outermost ones of its range, so they
    # bound the value and both ends of the range. The step only drives the UI.
    config = selector.NumberSelectorConfig(
        min=definition.allowed.lower,
        max=definition.allowed.upper,
        step=definition.step,
        mode=selector.NumberSelectorMode.BOX,
    )
    if definition.unit is not ParameterUnit.FRACTION:
        config["unit_of_measurement"] = definition.unit.value
    return selector.NumberSelector(config)


def parameter_schema(
    definitions: Iterable[ParameterDefinition], *, optional: bool
) -> probatio.Schema:
    """Return the form of a group of parameters; values come as suggestions.

    The fields of a zone are optional, with no default: only then does a cleared field
    send no key.
    """
    fields: dict[probatio.Marker, object] = {}
    for definition in definitions:
        number = _parameter_selector(definition)
        for part in parameter_parts(definition):
            name = parameter_field(definition.key, part)
            marker = probatio.Optional(name) if optional else probatio.Required(name)
            fields[marker] = number
    return probatio.Schema(fields)


def zone_choice_schema(zone_names: Mapping[str, str]) -> probatio.Schema:
    """Return the choice of the zone to set; zone_names maps subentry_id to title."""
    fields: dict[probatio.Marker, object] = {
        probatio.Required(CONF_ZONE_ID): _item_selector(zone_names)
    }
    return probatio.Schema(fields)


def set_setpoint_schema() -> probatio.Schema:
    """Return the schema of the action that changes the setpoint.

    It validates the value with the selector of the form, so both refuse the same
    range. The selector reads true and false as 1 and 0, which are outside it.
    """
    fields: dict[probatio.Marker, object] = {
        probatio.Required(CONF_SETPOINT): _setting_selector(SETPOINT_LIMITS)
    }
    return probatio.Schema(fields)


def _name_field() -> dict[probatio.Marker, object]:
    return {probatio.Required(CONF_NAME): selector.TextSelector()}


def circuit_schema(sensor_names: Mapping[str, str]) -> probatio.Schema:
    """Return the form of a heating circuit; sensor_names are those of its water."""
    fields = _name_field()
    fields |= _list_field(CONF_WATER_SOURCES, sensor_names)
    return probatio.Schema(fields)


def home_sources_schema(
    outdoor_names: Mapping[str, str], solar_names: Mapping[str, str]
) -> probatio.Schema:
    """Return the form of the source lists of the home."""
    fields = _list_field(CONF_OUTDOOR_SOURCES, outdoor_names)
    fields |= _list_field(CONF_SOLAR_SOURCES, solar_names)
    return probatio.Schema(fields)


def _item_selector(
    names: Mapping[str, str], *, multiple: bool = False
) -> selector.SelectSelector:
    """Return a list of items; names maps subentry_id to the title."""
    options = [
        selector.SelectOptionDict(value=item_id, label=name)
        for item_id, name in names.items()
    ]
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            multiple=multiple,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _list_field(
    key: str, sensor_names: Mapping[str, str]
) -> dict[probatio.Marker, object]:
    """Return the field of a source list; the order of choosing is its order."""
    # Optional: the list may be empty, and the panel selects the first option of a
    # required list.
    return {probatio.Optional(key): _item_selector(sensor_names, multiple=True)}


def _reference(key: str, gone: Collection[str]) -> probatio.Marker:
    """Return the field of a required reference to an item.

    When the item it held is gone, the field is optional and the step refuses a form
    without a choice: the panel selects the first option of a required list, which
    would silently put another item in place of the gone one.
    """
    return probatio.Optional(key) if key in gone else probatio.Required(key)


def zone_schema(
    circuit_names: Mapping[str, str],
    sensor_names: Mapping[str, str],
    gone: Collection[str] = (),
) -> probatio.Schema:
    """Return the form of a zone; both mappings give the title of a subentry_id.

    sensor_names are those of the floor list. gone holds the fields whose item no
    longer exists.
    """
    fields = _name_field()
    fields[_reference(CONF_CIRCUIT_ID, gone)] = _item_selector(circuit_names)
    fields |= _list_field(CONF_FLOOR_SOURCES, sensor_names)
    return probatio.Schema(fields)


def room_schema(
    zone_names: Mapping[str, str],
    device_names: Mapping[str, str],
    gone: Collection[str] = (),
) -> probatio.Schema:
    """Return the form of a room; both mappings give the title of a subentry_id.

    gone holds the fields whose item no longer exists.
    """
    fields = _name_field()
    fields[_reference(CONF_ZONE_ID, gone)] = _item_selector(zone_names)
    # Optional: a room may have no device, and the panel selects the first option
    # of a required list.
    fields[probatio.Optional(CONF_DEVICE_IDS)] = _item_selector(
        device_names, multiple=True
    )
    return probatio.Schema(fields)


def coupling_schema(
    zone_names: Mapping[str, str], gone: Collection[str] = ()
) -> probatio.Schema:
    """Return the form of a coupling; zone_names maps subentry_id to the title.

    The panel selects the first zone on both sides of a new coupling; the step
    refuses a pair of one zone. gone holds the fields whose zone no longer exists.
    """
    fields: dict[probatio.Marker, object] = {
        _reference(key, gone): _item_selector(zone_names)
        for key in (CONF_ZONE_A, CONF_ZONE_B)
    }
    return probatio.Schema(fields)


def device_kind_schema() -> probatio.Schema:
    """Return the first step of adding a device: what it is."""
    kinds = selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[kind.value for kind in DeviceKind],
            mode=selector.SelectSelectorMode.LIST,
            translation_key="device_kind",
        )
    )
    fields: dict[probatio.Marker, object] = {probatio.Required(CONF_KIND): kinds}
    return probatio.Schema(fields)


def device_schema(kind: DeviceKind) -> probatio.Schema:
    """Return the form of a device of the kind.

    The selector only narrows the list the UI offers: it does not check the domain
    or the device class of the entity, the rules of the model do.
    """
    required = DEVICE_ENTITIES[kind]
    entity_filter = selector.EntityWithDeviceFilterSelectorConfig(
        domain=required.domain
    )
    if required.device_class is not None:
        entity_filter["device_class"] = required.device_class
    fields = _name_field()
    fields[probatio.Required(CONF_ENTITY_ID)] = selector.EntitySelector(
        selector.EntitySelectorConfig(filter=entity_filter)
    )
    if kind is DeviceKind.VALVE_SWITCH:
        # No default: which state opens the valve depends on the wiring. Optional,
        # because the panel selects the first option of a required list; the step
        # refuses a form without a choice.
        fields[probatio.Optional(CONF_OPEN_STATE)] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[state.value for state in OpenState],
                mode=selector.SelectSelectorMode.LIST,
                translation_key="open_state",
            )
        )
    return probatio.Schema(fields)


# --- Reading HA objects that carry Any ---------------------------------------


def entry_options(entry: PredictiveRegulatorConfigEntry) -> Mapping[str, object]:
    """Return the options of the entry as a read-only mapping of objects."""
    return cast("Mapping[str, object]", entry.options)


def subentry_data(subentry: ConfigSubentry) -> Mapping[str, object]:
    """Return the data of a subentry as a read-only mapping of objects."""
    return cast("Mapping[str, object]", subentry.data)


def subentry_record(subentry: ConfigSubentry) -> SubentryRecord:
    """Return a subentry as the plain data the rules of the model take."""
    return SubentryRecord(
        subentry_id=subentry.subentry_id,
        subentry_type=subentry.subentry_type,
        title=subentry.title,
        data=subentry_data(subentry),
    )


def options_flow_entry(flow: OptionsFlow) -> PredictiveRegulatorConfigEntry:
    """Return the entry of an options flow."""
    return cast("PredictiveRegulatorConfigEntry", flow.config_entry)


def subentry_flow_entry(flow: ConfigSubentryFlow) -> PredictiveRegulatorConfigEntry:
    """Return the entry of a subentry flow."""
    return cast("PredictiveRegulatorConfigEntry", flow._get_entry())


def zone_titles(entry: PredictiveRegulatorConfigEntry) -> dict[str, str]:
    """Return every zone, also one the model leaves out: subentry_id to title.

    A zone with an empty title is named as the repair issues name it.
    """
    return {
        item.subentry_id: item.title if item.title.strip() else ISSUE_UNNAMED_ITEM
        for item in entry.subentries.values()
        if item.subentry_type == SUBENTRY_ZONE
    }


def registry_entity_id(hass: HomeAssistant, entity_id_or_uuid: str) -> str | None:
    """Return the entity_id for the value of an entity selector.

    An entity_id comes back unchanged, even one the registry does not know; None
    means a UUID the registry does not know.
    """
    return er.async_resolve_entity_id(er.async_get(hass), entity_id_or_uuid)


def registry_view(
    hass: HomeAssistant, entity_ids: Iterable[str]
) -> dict[str, RegistryEntity]:
    """Return what the model needs of those entities that are in the registry."""
    registry = er.async_get(hass)
    view: dict[str, RegistryEntity] = {}
    for entity_id in entity_ids:
        if (entry := registry.async_get(entity_id)) is None:
            continue
        # Keyed by entity_id: the registry also finds an entry by its UUID, which
        # is not a valid stored value.
        view[entry.entity_id] = RegistryEntity(
            domain=entry.domain,
            device_class=entry.device_class or entry.original_device_class,
            disabled=entry.disabled,
        )
    return view


def loaded_entry(hass: HomeAssistant) -> PredictiveRegulatorConfigEntry | None:
    """Return the loaded entry of the integration, which allows one entry only."""
    entries = cast(
        "list[PredictiveRegulatorConfigEntry]",
        hass.config_entries.async_loaded_entries(DOMAIN),
    )
    return entries[0] if entries else None


def service_setpoint(call: ServiceCall) -> float:
    """Return the setpoint of a call that passed set_setpoint_schema."""
    return cast("Mapping[str, float]", call.data)[CONF_SETPOINT]


# --- States and registries of the sensors ------------------------------------

_NO_READING = (STATE_UNAVAILABLE, STATE_UNKNOWN)
_BATTERY_CLASS = "battery"
_REPORTING_DOMAINS = (Platform.SENSOR, Platform.BINARY_SENSOR)


def _number(state: State, units: Collection[str]) -> tuple[float, str] | None:
    """Return the number of a state in one of the units, with its unit."""
    unit = cast("Mapping[str, object]", state.attributes).get(ATTR_UNIT_OF_MEASUREMENT)
    # A state set by hand can carry anything as its unit.
    if not isinstance(unit, str) or unit not in units:
        return None
    try:
        return float(state.state), unit
    except ValueError:
        return None


def _measured_value(state: State, measure: Measure) -> float | None:
    """Return the number of the state in the unit of the measure.

    A temperature in °F or K is converted; the other measures have one unit.
    """
    if measure is not Measure.TEMPERATURE:
        read = _number(state, (SCALES[measure].unit,))
        return None if read is None else read[0]
    read = _number(state, tuple(UnitOfTemperature))
    if read is None:
        return None
    return TemperatureConverter.convert(read[0], read[1], UnitOfTemperature.CELSIUS)


def _last_report(
    hass: HomeAssistant, registry: er.EntityRegistry, sensor: er.RegistryEntry
) -> datetime | None:
    """Return the last report of the own device of the sensor; None: none.

    Only sensors and binary sensors of the integration of the sensor count, so that a
    helper somebody added to the device is no sign of life. Neither does a parent
    device: it would keep a dead sensor alive for ever. An entity without a device
    counts only itself.
    """
    entities = [sensor]
    if sensor.device_id is not None:
        entities = [
            item
            for item in er.async_entries_for_device(registry, sensor.device_id)
            if item.config_entry_id == sensor.config_entry_id
            and item.domain in _REPORTING_DOMAINS
        ]
    reports = [
        state.last_reported
        for item in entities
        if (state := hass.states.get(item.entity_id)) is not None
        and state.state not in _NO_READING
    ]
    return max(reports, default=None)


def _battery(
    hass: HomeAssistant, registry: er.EntityRegistry, sensor: er.RegistryEntry
) -> Battery:
    """Return the enabled battery entities of the device and of its parent device.

    An integration may give the battery an entity of its own, on either of them, also
    another integration than that of the sensor.
    """
    if sensor.device_id is None:
        return Battery()
    device_ids = [sensor.device_id]
    device = dr.async_get(hass).async_get(sensor.device_id)
    if isinstance(device, dr.ChildDeviceEntry):
        device_ids.append(device.parent_device_id)
    percents: list[float | None] = []
    low_flags: list[bool | None] = []
    for device_id in device_ids:
        for item in er.async_entries_for_device(registry, device_id):
            if (item.device_class or item.original_device_class) != _BATTERY_CLASS:
                continue
            state = hass.states.get(item.entity_id)
            if item.domain == Platform.SENSOR:
                read = None if state is None else _number(state, (PERCENTAGE,))
                percents.append(None if read is None else read[0])
            elif item.domain == Platform.BINARY_SENSOR:
                # On means that the battery is low.
                value = None if state is None else state.state
                low_flags.append({STATE_ON: True, STATE_OFF: False}.get(value or ""))
    return Battery(tuple(percents), tuple(low_flags))


def sensor_snapshot(
    hass: HomeAssistant, entity_id: str, measure: Measure
) -> SensorSnapshot:
    """Return what the states and the registries say about the sensor now."""
    registry = er.async_get(hass)
    sensor = registry.async_get(entity_id)
    if sensor is None:
        return SensorSnapshot(measure, None, None, False, Battery())
    state = hass.states.get(entity_id)
    return SensorSnapshot(
        measure=measure,
        value=None if state is None else _measured_value(state, measure),
        last_report=_last_report(hass, registry, sensor),
        entity_usable=not sensor.disabled,
        battery=_battery(hass, registry, sensor),
    )


# --- Parameter registry file -------------------------------------------------

# The written form; registry.read_state() takes apart what comes back, so nothing
# here is trusted on reading.


class StoredPosition(TypedDict):
    """Own value and range of one parameter in one place."""

    value: float | None
    range: list[float] | None
    value_source: str | None
    range_source: str | None
    changed_at: str
    changed_version: int


class StoredRecord(TypedDict):
    """One change of the history."""

    version: int
    time: str
    key: str | None
    zone_id: str | None
    old_value: float | None
    new_value: float | None
    old_range: list[float] | None
    new_range: list[float] | None
    source: str


class StoredSkipped(TypedDict):
    """A damaged position the administrator has not approved yet."""

    key: str | None
    zone_id: str | None
    raw: object


class StoredRegistry(TypedDict):
    """Data of the registry file; every section is there, also an empty one."""

    registry_id: str
    version: int
    home: dict[str, StoredPosition]
    zones: dict[str, dict[str, StoredPosition]]
    history: list[StoredRecord]
    skipped: list[StoredSkipped]
    # Name of the damaged file the registry replaced, until the home is approved.
    rebuilt_from: str | None


def parameter_store(hass: HomeAssistant) -> Store[StoredRegistry]:
    """Return the storage of the parameter registry."""
    # The bound of the type variable of Store carries Any.
    return cast(
        "Store[StoredRegistry]",
        Store(hass, PARAMETERS_STORE_VERSION, PARAMETERS_STORE_KEY, atomic_writes=True),
    )


async def async_load_stored(store: Store[StoredRegistry]) -> object:
    """Return the data of the file, which may be anything: HA does not check it."""
    return await store.async_load()


def _stored_bounds(bounds: Bounds | None) -> list[float] | None:
    return None if bounds is None else [bounds.lower, bounds.upper]


def _stored_positions(
    positions: Mapping[str, Position],
) -> dict[str, StoredPosition]:
    return {
        key: StoredPosition(
            value=position.value,
            range=_stored_bounds(position.value_range),
            value_source=(
                None if position.value_source is None else position.value_source.value
            ),
            range_source=(
                None if position.range_source is None else position.range_source.value
            ),
            changed_at=position.changed_at.isoformat(),
            changed_version=position.changed_version,
        )
        for key, position in positions.items()
    }


def stored_registry(
    state: RegistryState,
    skipped: Iterable[SkippedPosition],
    rebuilt_from: str | None,
) -> StoredRegistry:
    """Return the registry as the data of its file."""
    return StoredRegistry(
        registry_id=state.registry_id,
        version=state.version,
        home=_stored_positions(state.home),
        zones={
            zone_id: _stored_positions(positions)
            for zone_id, positions in state.zones.items()
        },
        history=[
            StoredRecord(
                version=record.version,
                time=record.time.isoformat(),
                key=record.key,
                zone_id=record.zone_id,
                old_value=record.old_value,
                new_value=record.new_value,
                old_range=_stored_bounds(record.old_range),
                new_range=_stored_bounds(record.new_range),
                source=record.source.value,
            )
            for record in state.history
        ],
        skipped=[
            StoredSkipped(key=item.key, zone_id=item.zone_id, raw=item.raw)
            for item in skipped
        ],
        rebuilt_from=rebuilt_from,
    )


# --- Source history file -----------------------------------------------------

# The written form; source_history.read_history() takes apart what comes back.


class StoredSource(TypedDict):
    """One source of an input."""

    kind: str
    device_id: str
    entity_id: str


class StoredLastSource(TypedDict):
    """The last source of an input."""

    quantity: str
    owner_id: str | None
    source: StoredSource


class StoredChange(TypedDict):
    """One change of the source of an input; None: no value."""

    time: str
    quantity: str
    owner_id: str | None
    old: StoredSource | None
    new: StoredSource | None


class StoredSourceHistory(TypedDict):
    """Data of the history file."""

    last: list[StoredLastSource]
    changes: list[StoredChange]


def source_history_store(hass: HomeAssistant) -> Store[StoredSourceHistory]:
    """Return the storage of the history of the sources."""
    # Serialized in the executor: the file holds up to a thousand changes. The data
    # handed to a save is built for it and never changed afterwards.
    return cast(
        "Store[StoredSourceHistory]",
        Store(
            hass,
            SOURCE_HISTORY_STORE_VERSION,
            SOURCE_HISTORY_STORE_KEY,
            atomic_writes=True,
            serialize_in_event_loop=False,
        ),
    )


async def async_load_stored_history(store: Store[StoredSourceHistory]) -> object:
    """Return the data of the file, which may be anything: HA does not check it."""
    return await store.async_load()


def _stored_source(source: SourceId) -> StoredSource:
    return StoredSource(
        kind=source.kind.value,
        device_id=source.device_id,
        entity_id=source.entity_id,
    )


def stored_source_history(state: HistoryState) -> StoredSourceHistory:
    """Return the history as the data of its file."""
    return StoredSourceHistory(
        last=[
            StoredLastSource(
                quantity=input_id.quantity.value,
                owner_id=input_id.owner_id,
                source=_stored_source(source),
            )
            for input_id, source in state.last.items()
        ],
        changes=[
            StoredChange(
                time=change.time.isoformat(),
                quantity=change.input_id.quantity.value,
                owner_id=change.input_id.owner_id,
                old=None if change.old is None else _stored_source(change.old),
                new=None if change.new is None else _stored_source(change.new),
            )
            for change in state.changes
        ],
    )


# --- Flow results ------------------------------------------------------------


def show_options_form(
    flow: OptionsFlow,
    step_id: str,
    schema: probatio.Schema,
    suggested: Mapping[str, object],
    errors: dict[str, str],
    placeholders: Mapping[str, str] | None = None,
) -> FlowStep:
    """Show an options form filled with the suggested values.

    placeholders are what the texts of the errors name.
    """
    filled = flow.add_suggested_values_to_schema(schema, suggested)
    return cast(
        "FlowStep",
        flow.async_show_form(
            step_id=step_id,
            data_schema=filled,
            errors=errors,
            description_placeholders=placeholders,
        ),
    )


def show_options_menu(
    flow: OptionsFlow,
    step_id: str,
    menu_options: list[str],
    placeholders: Mapping[str, str] | None = None,
) -> FlowStep:
    """Show a menu of the options flow; each option is the id of a step.

    placeholders are what the description of the menu names; its title takes none.
    """
    return cast(
        "FlowStep",
        flow.async_show_menu(
            step_id=step_id,
            menu_options=menu_options,
            description_placeholders=placeholders,
        ),
    )


def abort_options(flow: OptionsFlow, reason: str) -> FlowStep:
    """Finish the options flow without saving."""
    return cast("FlowStep", flow.async_abort(reason=reason))


def create_options(flow: OptionsFlow, data: Mapping[str, object]) -> FlowStep:
    """Finish the options flow; Home Assistant stores data as the entry options."""
    return cast("FlowStep", flow.async_create_entry(data=data))


def show_subentry_form(
    flow: ConfigSubentryFlow,
    step_id: str,
    schema: probatio.Schema,
    suggested: Mapping[str, object],
    errors: dict[str, str],
) -> FlowStep:
    """Show a form of an item filled with the suggested values."""
    filled = flow.add_suggested_values_to_schema(schema, suggested)
    return cast(
        "FlowStep",
        flow.async_show_form(step_id=step_id, data_schema=filled, errors=errors),
    )


def create_subentry(
    flow: ConfigSubentryFlow,
    title: str,
    data: Mapping[str, object],
    unique_id: str | None = None,
) -> FlowStep:
    """Finish a flow that adds an item; Home Assistant stores it as a subentry."""
    return cast(
        "FlowStep",
        flow.async_create_entry(title=title, data=data, unique_id=unique_id),
    )


def update_subentry(
    flow: ConfigSubentryFlow,
    title: str,
    data: Mapping[str, object],
    unique_id: str | None = None,
) -> FlowStep:
    """Replace the title, data and unique_id of the changed item, finish the flow.

    None is the stored unique_id of every item that has none. The update listener
    of the entry then reloads it.
    """
    return cast(
        "FlowStep",
        flow.async_update_and_abort(
            subentry_flow_entry(flow),
            flow._get_reconfigure_subentry(),
            title=title,
            data=data,
            unique_id=unique_id,
            # The default reason has the same key, but Home Assistant then shows its
            # own general text instead of the one of the integration.
            reason="reconfigure_successful",
        ),
    )


def abort_subentry(flow: ConfigSubentryFlow, reason: str) -> FlowStep:
    """Finish a flow of an item without saving."""
    return cast("FlowStep", flow.async_abort(reason=reason))
