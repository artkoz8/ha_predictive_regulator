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
    ABORT_UNKNOWN_KIND,
    CONF_CIRCUIT_ID,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    DOMAIN,
    ERROR_DUPLICATE_NAME,
    ERROR_NAME_REQUIRED,
    ERROR_NOT_ON_STEP,
    ERROR_OPEN_STATE_REQUIRED,
    SUBENTRY_CIRCUIT,
    SUBENTRY_DEVICE,
    SUBENTRY_ZONE,
)
from .installation import (
    DEFAULT_SETTINGS,
    ZoneValues,
    device_data,
    device_entity_ids,
    normalized_name,
    read_device,
    read_device_kind,
    read_open_state,
    read_settings,
    read_zone,
    settings_options,
    zone_data,
)
from .models import DeviceKind, ExclusionReason, RegulatorSettings

if TYPE_CHECKING:
    from collections.abc import Mapping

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
        stored = read_settings(schema.entry_options(schema.options_flow_entry(self)))
        current = stored if isinstance(stored, RegulatorSettings) else DEFAULT_SETTINGS
        return schema.show_options_form(
            self, schema.options_schema(), settings_options(current), errors
        )


def _text(user_input: Mapping[str, object], key: str) -> str:
    """Return a field of a form as text; its selector let nothing else through."""
    value = user_input.get(key)
    return value if isinstance(value, str) else ""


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

    def _other_items(self) -> list[ConfigSubentry]:
        """Return the stored items of this type, without the one being changed."""
        current = self._current()
        current_id = None if current is None else current.subentry_id
        return [
            item
            for item in schema.subentry_flow_entry(self).subentries.values()
            if item.subentry_type == self._subentry_type
            and item.subentry_id != current_id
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

    def _save(self, name: str, data: Mapping[str, object]) -> schema.FlowStep:
        """Add the item or change the current one."""
        if self.source == SOURCE_RECONFIGURE:
            return schema.update_subentry(self, name.strip(), data)
        return schema.create_subentry(self, name.strip(), data)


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

    def _circuit_names(self) -> dict[str, str]:
        """Return the circuits a zone can belong to: subentry_id to title."""
        return {
            item.subentry_id: item.title
            for item in schema.subentry_flow_entry(self).subentries.values()
            if item.subentry_type == SUBENTRY_CIRCUIT
        }

    def _form(
        self, step_id: str, user_input: Mapping[str, object] | None
    ) -> schema.FlowStep:
        circuits = self._circuit_names()
        # A list without options refuses every value, so there is no form to show.
        if not circuits:
            return schema.abort_subentry(self, ABORT_NO_CIRCUITS)
        errors: dict[str, str] = {}
        suggested: dict[str, object] = {}
        if user_input is not None:
            name = _text(user_input, CONF_NAME)
            errors = self._name_errors(name)
            # The form offers existing circuits only, but one can be removed while
            # the form is open.
            values = read_zone(user_input, circuits)
            suggested = dict(user_input)
            if isinstance(values, ExclusionReason):
                errors[CONF_CIRCUIT_ID] = values.value
                # The list no longer offers it.
                suggested.pop(CONF_CIRCUIT_ID, None)
            elif not errors:
                return self._save(name, zone_data(values))
        elif (current := self._current()) is not None:
            suggested = {CONF_NAME: current.title}
            stored = read_zone(schema.subentry_data(current), circuits)
            # A removed circuit is not suggested: the list does not offer it.
            if isinstance(stored, ZoneValues):
                suggested.update(zone_data(stored))
        return schema.show_subentry_form(
            self, step_id, schema.zone_schema(circuits), suggested, errors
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
