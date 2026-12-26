"""Config flow, options flow and subentry flows of the Predictive Regulator."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
)

from . import schema
from .const import (
    ABORT_NO_CIRCUITS,
    ABORT_NO_ZONES,
    ABORT_NOT_ENOUGH_ZONES,
    ABORT_UNKNOWN_KIND,
    ABORT_ZONE_REMOVED,
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_FLOOR_SOURCES,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    CONF_SETPOINT,
    CONF_WATER_SOURCES,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    ERROR_DUPLICATE_NAME,
    ERROR_ENTRY_NOT_LOADED,
    ERROR_INVALID_STORED_VALUE,
    ERROR_INVALID_STORED_ZONE_VALUE,
    ERROR_MOVED_PREFIX,
    ERROR_NAME_REQUIRED,
    ERROR_NOT_ON_STEP,
    ERROR_OPEN_STATE_REQUIRED,
    ERROR_RANGE_EXCLUDES_VALUE,
    ERROR_REFUSED_TOO,
    ERROR_SENSOR_ON_SOURCE_LIST,
    ERROR_VALUE_OUT_OF_RANGE,
    ERROR_ZONE_SUFFIX,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
    ZONE_PARAMETER_ERRORS,
)
from .inputs import Quantity
from .installation import (
    DEFAULT_SETTINGS,
    HOME_QUANTITIES,
    SOURCE_DEVICE_KINDS,
    SOURCE_LIST_KEYS,
    InvalidSettings,
    RoomValues,
    ZoneValues,
    circuit_data,
    coupling_data,
    coupling_pairs,
    coupling_title,
    device_data,
    device_entity_ids,
    effective_setpoint,
    home_sources_options,
    listed_quantities,
    normalized_name,
    read_coupling,
    read_device,
    read_device_kind,
    read_open_state,
    read_room,
    read_settings,
    read_zone,
    room_data,
    room_device_reason,
    room_device_zones,
    settings_options,
    source_device_ids,
    source_device_reason,
    stored_device_ids,
    zone_data,
)
from .models import DeviceKind, ExclusionReason, RegulatorSettings
from .parameter_store import setpoint_refusal
from .parameters import PARAMETERS, ParameterGroup
from .registry import Part, RangeEdit, RuleFault, ValueEdit

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from homeassistant.config_entries import ConfigSubentry

    from . import PredictiveRegulatorConfigEntry
    from .parameters import ParameterDefinition
    from .registry import FieldError, ParameterEdit, RegistryState, SkippedPosition

# Steps of the options flow. The step of a group of the home or of a zone is the
# prefix and the value of the group.
_STEP_INIT: Final = "init"
_STEP_SETPOINT: Final = "setpoint"
_STEP_HOME: Final = "home"
_STEP_ZONE: Final = "zone"
_STEP_ZONE_GROUPS: Final = "zone_groups"
_STEP_SOURCES: Final = "sources"
_HOME_GROUP_PREFIX: Final = "home_"
_ZONE_GROUP_PREFIX: Final = "zone_"

# What the texts of the form of a zone name: the zone, and for every field the value
# of the home, under the name of the field with this ending.
_ZONE_NAME: Final = "zone_name"
_HOME_VALUE_SUFFIX: Final = "_home"


class PredictiveRegulatorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single, empty config entry.

    The manifest allows one entry only, so Home Assistant aborts a second flow.
    """

    VERSION = 1
    # Home Assistant calls async_migrate_entry for an entry of a lower one.
    MINOR_VERSION = ENTRY_MINOR_VERSION

    async def async_step_user(
        self, user_input: Mapping[str, object] | None = None
    ) -> ConfigFlowResult:
        """Create the entry without asking anything."""
        return self.async_create_entry(title="Predictive Regulator", data={})  # type: ignore[misc]  # Any from HA API: ConfigFlow.async_create_entry(data: Mapping[str, Any]) -> ConfigFlowResult

    # Home Assistant calls the hook directly, not as a job, so it needs no @callback;
    # the decorator's own type carries Any.
    @staticmethod
    def async_get_options_flow(config_entry: ConfigEntry[object]) -> OptionsFlow:
        """Return the flow of the regulator settings."""
        return PredictiveRegulatorOptionsFlow()

    # Called directly, like async_get_options_flow.
    @classmethod
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry[object]
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the flows of the items of the installation."""
        return {
            SUBENTRY_CIRCUIT: CircuitSubentryFlow,
            SUBENTRY_ZONE: ZoneSubentryFlow,
            SUBENTRY_DEVICE: DeviceSubentryFlow,
            SUBENTRY_ROOM: RoomSubentryFlow,
            SUBENTRY_COUPLING: CouplingSubentryFlow,
        }


def _form_values(
    state: RegistryState,
    definitions: Iterable[ParameterDefinition],
    zone_id: str | None,
) -> dict[str, float]:
    """Return what a form of a place shows, by field.

    The home (zone_id None) shows the values and ranges in force, a zone only its own
    ones: an empty field of a zone stands for the value of the home.
    """
    shown: dict[str, float] = {}
    for definition in definitions:
        key = definition.key
        if zone_id is None:
            value: float | None = state.value(key)
            bounds = state.value_range(key)
        elif (position := state.position(key, zone_id)) is not None:
            value, bounds = position.value, position.value_range
        else:
            continue
        if value is not None:
            shown[schema.parameter_field(key, Part.VALUE)] = value
        if bounds is not None:
            shown[schema.parameter_field(key, Part.LOWER)] = bounds.lower
            shown[schema.parameter_field(key, Part.UPPER)] = bounds.upper
    return shown


def _edits(
    definitions: Iterable[ParameterDefinition],
    current: Mapping[str, float],
    shown: Mapping[str, float],
    entered: Mapping[str, object],
) -> list[ParameterEdit]:
    """Return the changes the administrator made to what the form showed.

    shown is what the form took from the registry when it was last shown, without what
    was entered and refused; current is the same now. A field equal to shown writes
    nothing, so it does not undo a change made while the form was open. An end of a
    range left alone takes the current one. A field missing on one side is empty.
    """
    edits: list[ParameterEdit] = []
    for definition in definitions:
        key = definition.key
        fields = {
            part: schema.parameter_field(key, part)
            for part in schema.parameter_parts(definition)
        }
        changed = {
            part: entered.get(field)
            for part, field in fields.items()
            if entered.get(field) != shown.get(field)
        }
        if Part.VALUE in changed:
            edits.append(ValueEdit(key, changed[Part.VALUE]))
        if Part.LOWER in changed or Part.UPPER in changed:
            lower, upper = (
                changed[part] if part in changed else current.get(fields[part])
                for part in (Part.LOWER, Part.UPPER)
            )
            edits.append(RangeEdit(key, lower, upper))
    return edits


def _refilled(
    shown: Mapping[str, object],
    current: Mapping[str, object],
    entered: Mapping[str, object],
) -> dict[str, object]:
    """Return the fields of a refused form when it is shown again.

    shown is what the form took from the registry when it was last shown, without what
    was entered and refused; current is the same now. A field the administrator changed
    keeps what was entered, or stays empty; any other one follows a change made in the
    meantime.
    """
    filled: dict[str, object] = {}
    for field in {**current, **entered}:
        value = entered.get(field)
        if value == shown.get(field):
            value = current.get(field)
        if value is not None:
            filled[field] = value
    return filled


def _damage_marks(
    skipped: Iterable[SkippedPosition],
    definitions: Iterable[ParameterDefinition],
    zone_id: str | None,
) -> dict[str, str]:
    """Return the errors of the fields whose stored value in a place is damaged.

    zone_id None is the home. A damaged position loses its value and its range, so
    every field of the parameter has the error. A zone damaged as a whole is listed
    with no parameter, so every field of it has the error.
    """
    damaged = {item.key for item in skipped if item.zone_id == zone_id}
    # A field of the home shows the value in force, one of a zone stays empty.
    error = (
        ERROR_INVALID_STORED_VALUE
        if zone_id is None
        else ERROR_INVALID_STORED_ZONE_VALUE
    )
    return {
        schema.parameter_field(item.key, part): error
        for item in definitions
        if None in damaged or item.key in damaged
        for part in schema.parameter_parts(item)
    }


def _error_key(error: FieldError) -> str:
    """Return the translation key of an error of the registry."""
    key: str = error.reason.value
    if error.reason is RuleFault.OUT_OF_RANGE:
        # The value is wrong when it was entered or when the range would move it.
        about_value = error.part is Part.VALUE or error.moved is not None
        key = ERROR_VALUE_OUT_OF_RANGE if about_value else ERROR_RANGE_EXCLUDES_VALUE
    # A mistake in a number entered for a zone has no text of its own: the form of
    # the zone names it.
    if error.zone_id is not None and key in ZONE_PARAMETER_ERRORS:
        key = f"{key}{ERROR_ZONE_SUFFIX}"
    return key if error.moved is None else f"{ERROR_MOVED_PREFIX}{key}"


def _field_errors(
    errors: Iterable[FieldError], zone_titles: Mapping[str, str]
) -> tuple[dict[str, str], dict[str, str]]:
    """Return the errors of the fields and the placeholders their texts name.

    The placeholders are shared by the whole form and named after the error. A field
    whose error needs another number or zone under a name already taken is only marked
    as refused too; its reason comes after the first one is corrected. A second error
    of a field waits the same way. The errors of the home come first.
    """
    shown: dict[str, str] = {}
    placeholders: dict[str, str] = {}
    for error in errors:
        field = schema.parameter_field(error.key, error.part)
        key = _error_key(error)
        named: dict[str, str] = {}
        if error.limit is not None:
            named[f"{key}_limit"] = f"{error.limit:g}"
        if error.moved is not None:
            named[f"{key}_moved"] = f"{error.moved:g}"
        if error.zone_id is not None and key.endswith(ERROR_ZONE_SUFFIX):
            named[f"{key}_zone"] = zone_titles[error.zone_id]
        if field in shown:
            continue
        if any(placeholders.get(name, text) != text for name, text in named.items()):
            shown[field] = ERROR_REFUSED_TOO
            continue
        shown[field] = key
        placeholders |= named
    return shown, placeholders


def _zone_placeholders(
    state: RegistryState,
    definitions: Iterable[ParameterDefinition],
    zone_title: str,
) -> dict[str, str]:
    """Return what the texts of the form of a zone name besides the errors."""
    home = _form_values(state, definitions, None)
    return {_ZONE_NAME: zone_title} | {
        f"{field}{_HOME_VALUE_SUFFIX}": f"{value:g}" for field, value in home.items()
    }


def _device_kinds(entry: PredictiveRegulatorConfigEntry) -> dict[str, DeviceKind]:
    """Return the stored devices of a known kind: subentry_id to kind.

    Also those the model leaves out for now, such as a device of a disabled entity:
    a change of a room or of a source list must not drop them.
    """
    return {
        item.subentry_id: kind
        for item in entry.subentries.values()
        if item.subentry_type == SUBENTRY_DEVICE
        and (kind := read_device_kind(schema.subentry_data(item))) is not None
    }


def _sensor_titles(
    entry: PredictiveRegulatorConfigEntry, quantity: Quantity
) -> dict[str, str]:
    """Return the sensors a list of the quantity can hold: subentry_id to title."""
    kinds = _device_kinds(entry)
    return {
        item.subentry_id: item.title
        for item in entry.subentries.values()
        if kinds.get(item.subentry_id) is SOURCE_DEVICE_KINDS[quantity]
    }


def _source_error(
    entry: PredictiveRegulatorConfigEntry,
    quantity: Quantity,
    device_ids: Sequence[str],
    *,
    edited_id: str | None,
    options: Mapping[str, object],
) -> str | None:
    """Return why the list of the quantity cannot have one of the devices, or None.

    The list is checked against every stored room and every other stored list.
    edited_id is the item whose list this is, None for a new item and for a list of
    the home; options are those with the other lists of the home.
    """
    records = [
        schema.subentry_record(item)
        for item in entry.subentries.values()
        if item.subentry_id != edited_id
    ]
    kinds = _device_kinds(entry)
    in_rooms = room_device_zones(records)
    listed = listed_quantities(records, options, kinds)
    for device_id in device_ids:
        reason = source_device_reason(device_id, quantity, kinds, in_rooms, listed)
        if reason is not None:
            return reason.value
    return None


@dataclass(frozen=True, slots=True)
class _ShownList:
    """The stored list as it was when its form was last shown.

    Not always what the field held: after a refusal a changed field keeps the entered
    sensors.
    """

    # Those of its sensors the field offers, in order.
    sensors: tuple[str, ...]
    # The whole list, as source_device_ids() returns it.
    stored: tuple[str | None, ...] | None


@dataclass(frozen=True, slots=True)
class _ListField:
    """A list field of a form at one step."""

    # What to store when the form is saved; empty when the form opens.
    saved: list[str]
    # What the field holds if the form is shown now.
    suggested: list[str]
    # Why the list cannot be saved, or at the opening what saving would drop.
    error: str | None
    # What to compare the next submit with.
    shown: _ShownList


def _read_list(
    entry: PredictiveRegulatorConfigEntry,
    quantity: Quantity,
    user_input: Mapping[str, object] | None,
    stored: Mapping[str, object] | None,
    shown: _ShownList | None,
    *,
    edited_id: str | None,
    options: Mapping[str, object],
) -> _ListField:
    """Return a list field: what to save, what to show and its error.

    stored is the data that holds the list now, None for a new item; shown is the
    stored list as it was when the form was last shown, None before it was. A field
    that comes back with the offered sensors of that list, in the same order, asks
    for no change, so a list stored in the meantime, for example in another window,
    stays. The list that is to be saved is the one checked. A stored sensor that is
    gone or damaged is not offered, so saving would drop it: the form says it when it
    opens. edited_id and options are those of _source_error.
    """
    offered = _sensor_titles(entry, quantity)
    ids = () if stored is None else source_device_ids(stored, quantity)
    current = [item for item in ids or () if item is not None and item in offered]
    lost = ids is None or any(item not in offered for item in ids)
    dropped = ExclusionReason.MISSING_DEVICE.value if lost else None
    now = _ShownList(tuple(current), ids)
    if user_input is None:
        return _ListField([], current, dropped, now)

    # The panel leaves an empty list out; the selector let only ids through.
    value = user_input.get(SOURCE_LIST_KEYS[quantity])
    entered = (
        [item for item in value if isinstance(item, str)]
        if isinstance(value, list)
        else []
    )
    untouched = shown is not None and tuple(entered) == shown.sensors
    # Not touched here and stored in the meantime: the stored list stays.
    kept = shown is not None and untouched and ids != shown.stored
    saved = current if kept else entered
    # Only a kept list can hold what saving drops; the entered ones were offered.
    error = (
        dropped
        if kept and dropped is not None
        else _source_error(entry, quantity, saved, edited_id=edited_id, options=options)
    )
    suggested = current if untouched else [item for item in entered if item in offered]
    return _ListField(saved, suggested, error, now)


class PredictiveRegulatorOptionsFlow(OptionsFlow):
    """Change the main setpoint, the parameters or the source lists of the home.

    The setpoint and the lists are stored in the options, which fires the update
    listener of the entry and reloads it. Parameters are stored in the parameter
    registry; the flow then ends with the options unchanged, so the entry keeps
    running. An entry that is not loaded has no registry, so the flow saves nothing
    for it.
    """

    # What the open form of a group took from the registry when it was last shown, by
    # field. A field that comes back with another value was changed.
    _shown: dict[str, float]
    # The stored lists of the home as they were when the form was last shown, by
    # quantity.
    _shown_lists: Mapping[Quantity, _ShownList] | None = None
    # The zone chosen at the step of the zones.
    _zone_id: str

    def _loaded_entry(self) -> PredictiveRegulatorConfigEntry | None:
        entry = schema.options_flow_entry(self)
        return entry if entry.state is ConfigEntryState.LOADED else None

    def _target(self, zone_id: str | None) -> PredictiveRegulatorConfigEntry | str:
        """Return the entry to change, or why the flow ends without saving.

        zone_id None is the home. The registry takes a submit with nothing changed
        also for a zone that does not exist, so the zone is checked here.
        """
        entry = self._loaded_entry()
        if entry is None:
            return ERROR_ENTRY_NOT_LOADED
        if zone_id is not None and zone_id not in schema.zone_titles(entry):
            return ABORT_ZONE_REMOVED
        return entry

    def _menu(
        self, step_id: str, options: Sequence[str], zone_id: str | None = None
    ) -> schema.FlowStep:
        target = self._target(zone_id)
        if isinstance(target, str):
            return schema.abort_options(self, target)
        placeholders: dict[str, str] | None = None
        if zone_id is not None:
            # The menu of a zone names it; the other menus have no description.
            placeholders = {_ZONE_NAME: schema.zone_titles(target)[zone_id]}
        return schema.show_options_menu(self, step_id, list(options), placeholders)

    async def async_step_init(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Ask what to change."""
        return self._menu(
            _STEP_INIT, (_STEP_SETPOINT, _STEP_HOME, _STEP_ZONE, _STEP_SOURCES)
        )

    async def async_step_sources(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Show the source lists of the home and store the entered ones."""
        entry = self._loaded_entry()
        if entry is None:
            return schema.abort_options(self, ERROR_ENTRY_NOT_LOADED)
        # Read at every step: the options may change while the form is open.
        options = schema.entry_options(entry)
        shown = self._shown_lists or {}
        fields = {
            quantity: _read_list(
                entry,
                quantity,
                user_input,
                options,
                shown.get(quantity),
                edited_id=None,
                options={},
            )
            for quantity in HOME_QUANTITIES
        }
        errors = {
            SOURCE_LIST_KEYS[quantity]: field.error
            for quantity, field in fields.items()
            if field.error is not None
        }
        if user_input is not None and not errors:
            lists = {quantity: field.saved for quantity, field in fields.items()}
            return schema.create_options(self, home_sources_options(options, lists))
        self._shown_lists = {
            quantity: field.shown for quantity, field in fields.items()
        }
        suggested: dict[str, object] = {
            SOURCE_LIST_KEYS[quantity]: field.suggested
            for quantity, field in fields.items()
            if field.suggested
        }
        outdoor, solar = (_sensor_titles(entry, item) for item in HOME_QUANTITIES)
        return schema.show_options_form(
            self,
            _STEP_SOURCES,
            schema.home_sources_schema(outdoor, solar),
            suggested,
            errors,
        )

    async def async_step_setpoint(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Show the main setpoint and store the entered one."""
        entry = self._loaded_entry()
        if entry is None:
            return schema.abort_options(self, ERROR_ENTRY_NOT_LOADED)
        errors: dict[str, str] = {}
        placeholders: dict[str, str] | None = None
        suggested: Mapping[str, object]
        if user_input is not None:
            suggested = user_input
            entered = read_settings(user_input)
            if isinstance(entered, RegulatorSettings):
                refusal = setpoint_refusal(
                    entry.runtime_data.parameters.state,
                    entered.setpoint,
                    schema.zone_titles(entry),
                )
                if refusal is None:
                    options = settings_options(schema.entry_options(entry), entered)
                    return schema.create_options(self, options)
                errors = {CONF_SETPOINT: refusal.key}
                placeholders = refusal.placeholders
            else:
                # The selector refuses a wrong type or range before this step runs,
                # so a value is refused here for being off the step. The one
                # exception is NaN, which passes its range check and gets the same
                # error.
                errors = dict.fromkeys(entered.keys, ERROR_NOT_ON_STEP)
        else:
            stored = read_settings(schema.entry_options(entry))
            if isinstance(stored, InvalidSettings):
                errors = dict.fromkeys(stored.keys, ERROR_INVALID_STORED_VALUE)
                stored = DEFAULT_SETTINGS
            suggested = settings_options({}, stored)
        return schema.show_options_form(
            self,
            _STEP_SETPOINT,
            schema.setpoint_form_schema(),
            suggested,
            errors,
            placeholders,
        )

    async def async_step_home(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Ask which group of parameters of the home to change."""
        groups = [f"{_HOME_GROUP_PREFIX}{group.value}" for group in ParameterGroup]
        return self._menu(_STEP_HOME, groups)

    async def async_step_home_comfort(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of comfort of the home."""
        return await self._async_group(ParameterGroup.COMFORT, user_input, None)

    async def async_step_home_base(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of the basic control of the home."""
        return await self._async_group(ParameterGroup.BASE, user_input, None)

    async def async_step_home_valve(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of valves and safety of the home."""
        return await self._async_group(ParameterGroup.VALVE, user_input, None)

    async def async_step_home_mass_protection(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the protection of the thermal mass of the home."""
        return await self._async_group(ParameterGroup.MASS_PROTECTION, user_input, None)

    async def async_step_home_model(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of the model and the AI of the home."""
        return await self._async_group(ParameterGroup.MODEL, user_input, None)

    async def async_step_home_input_sources(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the rules of the input sources, which are set for the home only."""
        return await self._async_group(ParameterGroup.INPUT_SOURCES, user_input, None)

    async def async_step_zone(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Ask which zone to change."""
        entry = self._loaded_entry()
        if entry is None:
            return schema.abort_options(self, ERROR_ENTRY_NOT_LOADED)
        titles = schema.zone_titles(entry)
        # A list without options refuses every value, so there is no form to show.
        if not titles:
            return schema.abort_options(self, ABORT_NO_ZONES)
        if user_input is not None:
            self._zone_id = _text(user_input, CONF_ZONE_ID)
            return await self.async_step_zone_groups()
        return schema.show_options_form(
            self, _STEP_ZONE, schema.zone_choice_schema(titles), {}, {}
        )

    async def async_step_zone_groups(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Ask which group of parameters of the zone to change."""
        # A group whose parameters are all of the home only would be an empty form.
        of_zones = {item.group for item in PARAMETERS.values() if not item.home_only}
        groups = [
            f"{_ZONE_GROUP_PREFIX}{group.value}"
            for group in ParameterGroup
            if group in of_zones
        ]
        return self._menu(_STEP_ZONE_GROUPS, groups, self._zone_id)

    async def async_step_zone_comfort(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of comfort of the zone."""
        return await self._async_group(
            ParameterGroup.COMFORT, user_input, self._zone_id
        )

    async def async_step_zone_base(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of the basic control of the zone."""
        return await self._async_group(ParameterGroup.BASE, user_input, self._zone_id)

    async def async_step_zone_valve(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of valves and safety of the zone."""
        return await self._async_group(ParameterGroup.VALVE, user_input, self._zone_id)

    async def async_step_zone_mass_protection(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the protection of the thermal mass of the zone."""
        return await self._async_group(
            ParameterGroup.MASS_PROTECTION, user_input, self._zone_id
        )

    async def async_step_zone_model(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change the parameters of the model and the AI of the zone."""
        return await self._async_group(ParameterGroup.MODEL, user_input, self._zone_id)

    async def _async_group(
        self,
        group: ParameterGroup,
        user_input: Mapping[str, object] | None,
        zone_id: str | None,
    ) -> schema.FlowStep:
        """Show the form of a group of a place and store what was changed.

        zone_id None is the home. A zone has no field for a parameter of the home only.
        Submitting approves every parameter of the form, changed or not, which takes
        its damaged stored value off the list.
        """
        entry = self._target(zone_id)
        if isinstance(entry, str):
            return schema.abort_options(self, entry)
        # Read at every step: a reload gives the entry a new registry.
        registry = entry.runtime_data.parameters
        definitions = [
            item
            for item in PARAMETERS.values()
            if item.group is group and (zone_id is None or not item.home_only)
        ]
        titles = schema.zone_titles(entry)
        refused: dict[str, str] = {}
        placeholders: dict[str, str] | None = None
        current = _form_values(registry.state, definitions, zone_id)
        suggested: Mapping[str, object] = current
        if user_input is not None:
            rejection = await registry.async_change_by_administrator(
                _edits(definitions, current, self._shown, user_input),
                zone_id=zone_id,
                setpoint=effective_setpoint(schema.entry_options(entry)),
                zone_ids=titles,
                confirmed=[item.key for item in definitions],
            )
            if rejection is None:
                # The options as they are now: unchanged, they reload nothing.
                return schema.create_options(self, dict(schema.entry_options(entry)))
            refused, placeholders = _field_errors(rejection.errors, titles)
            suggested = _refilled(self._shown, current, user_input)
        self._shown = current
        # A mark stays until a submit is saved; an error of the field itself wins.
        errors = _damage_marks(registry.skipped, definitions, zone_id) | refused
        prefix = _HOME_GROUP_PREFIX
        if zone_id is not None:
            prefix = _ZONE_GROUP_PREFIX
            named = _zone_placeholders(registry.state, definitions, titles[zone_id])
            placeholders = named | (placeholders or {})
        return schema.show_options_form(
            self,
            f"{prefix}{group.value}",
            schema.parameter_schema(definitions, optional=zone_id is not None),
            suggested,
            errors,
            placeholders,
        )


def _text(user_input: Mapping[str, object], key: str) -> str:
    """Return a field of a form as text; its selector let nothing else through."""
    value = user_input.get(key)
    return value if isinstance(value, str) else ""


def _references(
    filled: Mapping[str, object] | None,
    keys: Collection[str],
    offered: Collection[str],
) -> tuple[dict[str, object], list[str]]:
    """Return the references a form suggests, and the fields whose item is gone.

    filled is the data the form is filled from, entered or stored, or None for a new
    item. An item can be removed after it was stored in another one, or while the
    form is open.
    """
    if filled is None:
        return {}, []
    suggested: dict[str, object] = {
        key: item_id for key in keys if (item_id := _text(filled, key)) in offered
    }
    return suggested, [key for key in keys if key not in suggested]


class _ItemSubentryFlow(ConfigSubentryFlow):
    """Common part of the forms of the items.

    A step with the source "user" adds an item, one with "reconfigure" changes it.
    Storing fires the update listener of the entry, which reloads it.
    """

    # The stored source list as it was when the form was last shown.
    _shown_list: _ShownList | None = None

    def _current(self) -> ConfigSubentry | None:
        """Return the item being changed, None when a new one is added."""
        if self.source != SOURCE_RECONFIGURE:
            return None
        return self._get_reconfigure_subentry()

    def _stored(self, subentry_type: str) -> list[ConfigSubentry]:
        """Return the stored items of a type."""
        return [
            item
            for item in schema.subentry_flow_entry(self).subentries.values()
            if item.subentry_type == subentry_type
        ]

    def _titles(self, subentry_type: str) -> dict[str, str]:
        """Return the items of a type a form can offer: subentry_id to title."""
        return {item.subentry_id: item.title for item in self._stored(subentry_type)}

    def _other_items(self) -> list[ConfigSubentry]:
        """Return the stored items of this type, without the one being changed."""
        current = self._current()
        current_id = None if current is None else current.subentry_id
        return [
            item
            for item in self._stored(self._subentry_type)
            if item.subentry_id != current_id
        ]

    def _name_errors(self, name: str) -> dict[str, str]:
        """Return the error of the name field, if the name cannot be used."""
        normalized = normalized_name(name)
        if not normalized:
            return {CONF_NAME: ERROR_NAME_REQUIRED}
        taken = {normalized_name(item.title) for item in self._other_items()}
        if normalized in taken:
            return {CONF_NAME: ERROR_DUPLICATE_NAME}
        return {}

    def _save(
        self, name: str, data: Mapping[str, object], unique_id: str | None = None
    ) -> schema.FlowStep:
        """Add the item or change the current one."""
        if self.source == SOURCE_RECONFIGURE:
            return schema.update_subentry(self, name.strip(), data, unique_id)
        return schema.create_subentry(self, name.strip(), data, unique_id)


class CircuitSubentryFlow(_ItemSubentryFlow):
    """Add or change a heating circuit."""

    async def async_step_user(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Add a circuit."""
        return self._form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change a circuit."""
        return self._form("reconfigure", user_input)

    def _form(
        self, step_id: str, user_input: Mapping[str, object] | None
    ) -> schema.FlowStep:
        errors: dict[str, str] = {}
        suggested: dict[str, object] = {}
        current = self._current()
        entry = schema.subentry_flow_entry(self)
        water = _read_list(
            entry,
            Quantity.WATER_TEMPERATURE,
            user_input,
            None if current is None else schema.subentry_data(current),
            self._shown_list,
            edited_id=None if current is None else current.subentry_id,
            options=schema.entry_options(entry),
        )
        if user_input is not None:
            name = _text(user_input, CONF_NAME)
            errors = self._name_errors(name)
            suggested = {CONF_NAME: name}
        elif current is not None:
            suggested = {CONF_NAME: current.title}
        if water.error is not None:
            errors[CONF_WATER_SOURCES] = water.error
        if user_input is not None and not errors:
            return self._save(name, circuit_data(water.saved))
        self._shown_list = water.shown
        if water.suggested:
            suggested[CONF_WATER_SOURCES] = water.suggested
        sensors = _sensor_titles(entry, Quantity.WATER_TEMPERATURE)
        return schema.show_subentry_form(
            self, step_id, schema.circuit_schema(sensors), suggested, errors
        )


class ZoneSubentryFlow(_ItemSubentryFlow):
    """Add or change a zone."""

    async def async_step_user(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Add a zone."""
        return self._form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change a zone."""
        return self._form("reconfigure", user_input)

    def _form(
        self, step_id: str, user_input: Mapping[str, object] | None
    ) -> schema.FlowStep:
        circuits = self._titles(SUBENTRY_CIRCUIT)
        # A list without options refuses every value, so there is no form to show.
        if not circuits:
            return schema.abort_subentry(self, ABORT_NO_CIRCUITS)
        errors: dict[str, str] = {}
        suggested: dict[str, object] = {}
        # The data of the zone the form is filled from: entered or stored.
        filled: Mapping[str, object] | None = None
        current = self._current()
        entry = schema.subentry_flow_entry(self)
        floor = _read_list(
            entry,
            Quantity.FLOOR_TEMPERATURE,
            user_input,
            None if current is None else schema.subentry_data(current),
            self._shown_list,
            edited_id=None if current is None else current.subentry_id,
            options=schema.entry_options(entry),
        )
        if user_input is not None:
            name = _text(user_input, CONF_NAME)
            errors = self._name_errors(name)
            filled = user_input
            values = read_zone(filled, circuits)
            if isinstance(values, ZoneValues) and not errors and floor.error is None:
                return self._save(name, zone_data(values, floor.saved))
            suggested = {CONF_NAME: name}
        elif current is not None:
            filled = schema.subentry_data(current)
            suggested = {CONF_NAME: current.title}
        kept, gone = _references(filled, (CONF_CIRCUIT_ID,), circuits)
        suggested |= kept
        errors |= dict.fromkeys(gone, ExclusionReason.MISSING_CIRCUIT.value)
        self._shown_list = floor.shown
        if floor.error is not None:
            errors[CONF_FLOOR_SOURCES] = floor.error
        if floor.suggested:
            suggested[CONF_FLOOR_SOURCES] = floor.suggested
        sensors = _sensor_titles(entry, Quantity.FLOOR_TEMPERATURE)
        return schema.show_subentry_form(
            self,
            step_id,
            schema.zone_schema(circuits, sensors, gone),
            suggested,
            errors,
        )


class DeviceSubentryFlow(_ItemSubentryFlow):
    """Add or change a device: first its kind, then its entity."""

    _kind: DeviceKind

    async def async_step_user(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Ask what the new device is."""
        if user_input is not None:
            kind = read_device_kind(user_input)
            if kind is not None:
                self._kind = kind
                return self._form("entity", None)
        return schema.show_subentry_form(
            self, "user", schema.device_kind_schema(), {}, {}
        )

    async def async_step_entity(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Add a device of the chosen kind."""
        return self._form("entity", user_input)

    async def async_step_reconfigure(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change a device; its kind stays."""
        current = self._get_reconfigure_subentry()
        kind = read_device_kind(schema.subentry_data(current))
        if kind is None:
            return schema.abort_subentry(self, ABORT_UNKNOWN_KIND)
        self._kind = kind
        return self._form("reconfigure", user_input)

    def _form(
        self, step_id: str, user_input: Mapping[str, object] | None
    ) -> schema.FlowStep:
        errors: dict[str, str] = {}
        suggested: dict[str, object] = {}
        if user_input is not None:
            name = _text(user_input, CONF_NAME)
            errors = self._name_errors(name)
            selected = _text(user_input, CONF_ENTITY_ID)
            # The selector may give the registry UUID; the entity_id is stored.
            entity_id = schema.registry_entity_id(self.hass, selected) or selected
            candidate: dict[str, object] = {
                CONF_KIND: self._kind,
                CONF_ENTITY_ID: entity_id,
                CONF_OPEN_STATE: user_input.get(CONF_OPEN_STATE),
            }
            # The schema lets a switch come without the state, and the rules would
            # report that as invalid data of the entity.
            if (
                self._kind is DeviceKind.VALVE_SWITCH
                and read_open_state(candidate) is None
            ):
                errors[CONF_OPEN_STATE] = ERROR_OPEN_STATE_REQUIRED
            else:
                values = read_device(
                    candidate,
                    schema.registry_view(self.hass, [entity_id]),
                    device_entity_ids(map(schema.subentry_record, self._other_items())),
                )
                if isinstance(values, ExclusionReason):
                    errors[CONF_ENTITY_ID] = values.value
                elif not errors:
                    return self._save(name, device_data(values))
            suggested = dict(user_input)
        elif (current := self._current()) is not None:
            suggested = {**schema.subentry_data(current), CONF_NAME: current.title}
        return schema.show_subentry_form(
            self, step_id, schema.device_schema(self._kind), suggested, errors
        )


class RoomSubentryFlow(_ItemSubentryFlow):
    """Add or change a room."""

    async def async_step_user(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Add a room."""
        return self._form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change a room."""
        return self._form("reconfigure", user_input)

    def _device_errors(
        self, values: RoomValues, kinds: Mapping[str, DeviceKind]
    ) -> dict[str, str]:
        """Return the error of the device list, if the room cannot have one of them."""
        # Every stored zone, also one the model leaves out until it has a circuit.
        zones = self._titles(SUBENTRY_ZONE)
        others = room_device_zones(map(schema.subentry_record, self._other_items()))
        for device_id in values.device_ids:
            reason = room_device_reason(device_id, values.zone_id, zones, kinds, others)
            if reason is not None:
                return {CONF_DEVICE_IDS: reason.value}
        entry = schema.subentry_flow_entry(self)
        listed = listed_quantities(
            map(schema.subentry_record, entry.subentries.values()),
            schema.entry_options(entry),
            kinds,
        )
        if any(device_id in listed for device_id in values.device_ids):
            return {CONF_DEVICE_IDS: ERROR_SENSOR_ON_SOURCE_LIST}
        return {}

    def _form(
        self, step_id: str, user_input: Mapping[str, object] | None
    ) -> schema.FlowStep:
        zones = self._titles(SUBENTRY_ZONE)
        if not zones:
            return schema.abort_subentry(self, ABORT_NO_ZONES)
        kinds = _device_kinds(schema.subentry_flow_entry(self))
        # A solar sensor is a source of the home; no room has it.
        devices = {
            device_id: title
            for device_id, title in self._titles(SUBENTRY_DEVICE).items()
            if device_id in kinds and kinds[device_id] is not DeviceKind.SOLAR_SENSOR
        }
        errors: dict[str, str] = {}
        suggested: dict[str, object] = {}
        # The data of the room the form is filled from: entered or stored.
        filled: Mapping[str, object] | None = None
        if user_input is not None:
            name = _text(user_input, CONF_NAME)
            errors = self._name_errors(name)
            # The panel leaves an empty list out.
            filled = {CONF_DEVICE_IDS: [], **user_input}
            values = read_room(filled, zones)
            if isinstance(values, RoomValues):
                errors |= self._device_errors(values, kinds)
                if not errors:
                    return self._save(name, room_data(values))
            suggested = {CONF_NAME: name}
        elif (current := self._current()) is not None:
            filled = schema.subentry_data(current)
            suggested = {CONF_NAME: current.title}
        kept, gone = _references(filled, (CONF_ZONE_ID,), zones)
        suggested |= kept
        errors |= dict.fromkeys(gone, ExclusionReason.MISSING_ZONE.value)
        if filled is not None:
            ids = stored_device_ids(filled)
            # A removed device is not suggested: the list does not offer it.
            if ids is not None:
                suggested[CONF_DEVICE_IDS] = [item for item in ids if item in devices]
            # Saving would drop such a stored device without a word, so the form
            # says it when it opens. Entered devices are checked above.
            if user_input is None:
                if ids is None or any(item not in kinds for item in ids):
                    errors[CONF_DEVICE_IDS] = ExclusionReason.MISSING_DEVICE.value
                elif any(item not in devices for item in ids):
                    errors[CONF_DEVICE_IDS] = ExclusionReason.SOLAR_SENSOR_IN_ROOM.value
        return schema.show_subentry_form(
            self, step_id, schema.room_schema(zones, devices, gone), suggested, errors
        )


class CouplingSubentryFlow(_ItemSubentryFlow):
    """Add or change a thermal coupling of two zones.

    A coupling has no name: its title is made of the titles of its zones, when it is
    stored and again at every setup of the entry. It is the only item with a
    unique_id, made of its pair of zones.
    """

    async def async_step_user(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Add a coupling."""
        return self._form("user", user_input)

    async def async_step_reconfigure(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Change a coupling."""
        return self._form("reconfigure", user_input)

    def _form(
        self, step_id: str, user_input: Mapping[str, object] | None
    ) -> schema.FlowStep:
        zones = self._titles(SUBENTRY_ZONE)
        if len(zones) < 2:
            return schema.abort_subentry(self, ABORT_NOT_ENOUGH_ZONES)
        # The data of the coupling the form is filled from: entered or stored.
        filled: Mapping[str, object] | None = None
        if user_input is not None:
            filled = user_input
        elif (current := self._current()) is not None:
            filled = schema.subentry_data(current)
        suggested, gone = _references(filled, (CONF_ZONE_A, CONF_ZONE_B), zones)
        errors = dict.fromkeys(gone, ExclusionReason.MISSING_ZONE.value)
        if user_input is not None and not gone:
            pairs = coupling_pairs(map(schema.subentry_record, self._other_items()))
            values = read_coupling(user_input, zones, pairs)
            if not isinstance(values, ExclusionReason):
                return self._save(
                    coupling_title(values, zones),
                    coupling_data(values),
                    f"{values.zone_a}_{values.zone_b}",
                )
            errors[CONF_ZONE_B] = values.value
        return schema.show_subentry_form(
            self, step_id, schema.coupling_schema(zones, gone), suggested, errors
        )
