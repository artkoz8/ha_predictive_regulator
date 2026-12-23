"""Config flow, options flow and subentry flows of the Predictive Regulator."""

from typing import TYPE_CHECKING

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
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
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    DOMAIN,
    ERROR_DUPLICATE_NAME,
    ERROR_INVALID_STORED_VALUE,
    ERROR_NAME_REQUIRED,
    ERROR_NOT_ON_STEP,
    ERROR_OPEN_STATE_REQUIRED,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
from .installation import (
    DEFAULT_SETTINGS,
    InvalidSettings,
    RoomValues,
    ZoneValues,
    coupling_data,
    coupling_pairs,
    coupling_title,
    device_data,
    device_entity_ids,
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
    stored_device_ids,
    zone_data,
)
from .models import DeviceKind, ExclusionReason, RegulatorSettings

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from homeassistant.config_entries import ConfigSubentry


class PredictiveRegulatorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single, empty config entry.

    The manifest allows one entry only, so Home Assistant aborts a second flow.
    """

    VERSION = 1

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


class PredictiveRegulatorOptionsFlow(OptionsFlow):
    """Change the setpoint and the bounds of the comfort correction.

    Storing the options fires the update listener of the entry, which reloads it.
    """

    async def async_step_init(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Show the current settings and store the entered ones."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entered = read_settings(user_input)
            if isinstance(entered, RegulatorSettings):
                return schema.create_options(self, settings_options(entered))
            # The selectors refuse a wrong type or range before this step runs, so
            # a value is refused here for being off the step. The one exception is
            # NaN, which passes their range check and gets the same error.
            errors = dict.fromkeys(entered.keys, ERROR_NOT_ON_STEP)
            return schema.show_options_form(
                self, schema.options_schema(), user_input, errors
            )
        raw = schema.entry_options(schema.options_flow_entry(self))
        stored = read_settings(raw)
        if isinstance(stored, InvalidSettings):
            errors = dict.fromkeys(stored.keys, ERROR_INVALID_STORED_VALUE)
            # Without the invalid values the same rules give the valid ones, and
            # the defaults in the places of the others.
            stored = read_settings(
                {key: value for key, value in raw.items() if key not in errors}
            )
        current = stored if isinstance(stored, RegulatorSettings) else DEFAULT_SETTINGS
        return schema.show_options_form(
            self, schema.options_schema(), settings_options(current), errors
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
        if user_input is not None:
            name = _text(user_input, CONF_NAME)
            errors = self._name_errors(name)
            if not errors:
                data: dict[str, object] = {}
                return self._save(name, data)
            suggested = dict(user_input)
        elif (current := self._current()) is not None:
            suggested = {CONF_NAME: current.title}
        return schema.show_subentry_form(
            self, step_id, schema.circuit_schema(), suggested, errors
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
        if user_input is not None:
            name = _text(user_input, CONF_NAME)
            errors = self._name_errors(name)
            filled = user_input
            values = read_zone(filled, circuits)
            if isinstance(values, ZoneValues) and not errors:
                return self._save(name, zone_data(values))
            suggested = {CONF_NAME: name}
        elif (current := self._current()) is not None:
            filled = schema.subentry_data(current)
            suggested = {CONF_NAME: current.title}
        kept, gone = _references(filled, (CONF_CIRCUIT_ID,), circuits)
        suggested |= kept
        errors |= dict.fromkeys(gone, ExclusionReason.MISSING_CIRCUIT.value)
        return schema.show_subentry_form(
            self, step_id, schema.zone_schema(circuits, gone), suggested, errors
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

    def _device_kinds(self) -> dict[str, DeviceKind]:
        """Return the devices a room can have: subentry_id to kind.

        Every stored device with a known kind, also one the model leaves out for
        now, such as a device of a disabled entity: a change of the room must not
        drop it.
        """
        return {
            item.subentry_id: kind
            for item in self._stored(SUBENTRY_DEVICE)
            if (kind := read_device_kind(schema.subentry_data(item))) is not None
        }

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
        return {}

    def _form(
        self, step_id: str, user_input: Mapping[str, object] | None
    ) -> schema.FlowStep:
        zones = self._titles(SUBENTRY_ZONE)
        if not zones:
            return schema.abort_subentry(self, ABORT_NO_ZONES)
        kinds = self._device_kinds()
        devices = {
            device_id: title
            for device_id, title in self._titles(SUBENTRY_DEVICE).items()
            if device_id in kinds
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
                suggested[CONF_DEVICE_IDS] = [item for item in ids if item in kinds]
            # Saving would drop such a stored device without a word, so the form
            # says it when it opens. Entered devices are checked above.
            if user_input is None and (
                ids is None or any(item not in kinds for item in ids)
            ):
                errors[CONF_DEVICE_IDS] = ExclusionReason.MISSING_DEVICE.value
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
