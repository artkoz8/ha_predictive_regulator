"""The Predictive Regulator integration."""

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from awesomeversion import AwesomeVersion
from homeassistant import const as ha_const
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CoreState
from homeassistant.exceptions import (
    ConfigEntryError,
    ServiceValidationError,
    Unauthorized,
    UnknownUser,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.translation import async_get_translations

from . import schema
from .const import (
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_SETPOINT,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    ERROR_ENTRY_NOT_LOADED,
    ERROR_NOT_ON_STEP,
    ISSUE_ITEM_PREFIX,
    ISSUE_PARAMETER_PREFIX,
    ISSUE_UNSUPPORTED_HA_VERSION,
    MIN_HA_VERSION,
    SERVICE_SET_SETPOINT,
    SUBENTRY_CIRCUIT,
    SUBENTRY_ZONE,
)
from .input_monitor import InputMonitor
from .installation import (
    InvalidSettings,
    build_model,
    coupling_titles,
    device_entity_ids,
    effective_setpoint,
    read_settings,
    settings_options,
)
from .issues import (
    FormNames,
    async_delete_issues,
    async_drop_sensor_issues,
    async_report_exclusions,
    async_report_parameters,
    async_report_sensors,
)
from .parameter_store import async_load_registry, setpoint_refusal
from .parameters import CYCLE_INTERVAL, PARAMETERS, NumberFault, read_number
from .registry import Source, ValueEdit
from .source_history import async_load_history

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping
    from datetime import datetime

    from homeassistant.core import HomeAssistant, ServiceCall

    from .input_monitor import Evaluation
    from .models import InstallationModel
    from .parameter_store import ParameterRegistry
    from .source_history import SourceHistory

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)  # type: ignore[misc]  # Any from HA API: config_entry_only_config_schema(domain: str) -> Callable[[dict], dict]


@dataclass(slots=True)
class RuntimeData:
    """State of a loaded config entry."""

    # Frozen; a change of the configuration reloads the entry with a new model.
    model: InstallationModel
    # Saved in its own file; a change of a parameter does not reload the entry.
    parameters: ParameterRegistry
    # The changes of the sources of the inputs, in a file of their own.
    history: SourceHistory
    cycle_count: int = 0
    last_cycle_at: datetime | None = None
    # The sensors and inputs of the last cycle; None before the first evaluation.
    evaluation: Evaluation | None = None


type PredictiveRegulatorConfigEntry = ConfigEntry[RuntimeData]


class _CycleTimer:
    """The one timer of the control cycle."""

    def __init__(
        self,
        hass: HomeAssistant,
        action: Callable[[datetime], Coroutine[object, object, None]],
    ) -> None:
        self._hass = hass
        self._action = action
        self._interval: timedelta | None = None
        self._cancel: Callable[[], None] | None = None

    def set_interval(self, interval: timedelta) -> None:
        """Run the action at the interval; the same interval keeps the timer.

        A new interval counts from now. The new timer is registered before the old
        one is cancelled, so the cycle never stays without one.
        """
        if interval == self._interval:
            return
        cancel = async_track_time_interval(
            self._hass, self._action, interval, name=f"{DOMAIN} cycle"
        )
        self.cancel()
        self._interval = interval
        self._cancel = cancel

    def cancel(self) -> None:
        """Stop the current timer."""
        if self._cancel is not None:
            self._cancel()
            self._cancel = None


def is_supported_ha_version(current: str, minimum: str) -> bool:
    """Return whether Home Assistant version `current` is at least `minimum`."""
    return AwesomeVersion(current) >= AwesomeVersion(minimum)


# The config is typed as a read-only mapping of objects instead of HA's ConfigType
# (dict[str, Any]), so that no value from it can be used without narrowing.
async def async_setup(hass: HomeAssistant, config: Mapping[str, object]) -> bool:
    """Register the actions, unless Home Assistant is older than the minimum."""
    # Read at call time, not at import, so the running version is the one checked.
    current = ha_const.__version__
    if not is_supported_ha_version(current, MIN_HA_VERSION):
        _LOGGER.error(
            "Home Assistant %s is older than %s, the minimum version of this "
            "integration; the integration does not start",
            current,
            MIN_HA_VERSION,
        )
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_UNSUPPORTED_HA_VERSION,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=ISSUE_UNSUPPORTED_HA_VERSION,
            translation_placeholders={
                "required_version": MIN_HA_VERSION,
                "current_version": current,
            },
        )
        return False
    # Deleting also drops an earlier "ignore", so a later downgrade is reported again.
    ir.async_delete_issue(hass, DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION)
    # Not async_register_admin_service: it lets through calls without a user.
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SETPOINT,
        _async_set_setpoint,
        schema=schema.set_setpoint_schema(),
    )
    return True


async def _async_require_admin(call: ServiceCall) -> None:
    """Refuse the call unless an administrator is behind it.

    A call without a user, such as one from an automation, is refused too. So is a
    system account: Home Assistant gives administrator rights to those of its cloud
    and of the Supervisor, and anyone may be behind them.
    """
    if call.context.user_id is None:
        raise Unauthorized(context=call.context)
    user = await call.hass.auth.async_get_user(call.context.user_id)
    if user is None:
        raise UnknownUser(context=call.context)
    if user.system_generated or not user.is_admin:
        raise Unauthorized(context=call.context)


async def _async_set_setpoint(call: ServiceCall) -> None:
    """Store a new main setpoint; the update listener then reloads the entry."""
    await _async_require_admin(call)
    entry = schema.loaded_entry(call.hass)
    if entry is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key=ERROR_ENTRY_NOT_LOADED
        )
    changed = read_settings({CONF_SETPOINT: schema.service_setpoint(call)})
    if isinstance(changed, InvalidSettings):
        # The schema refuses a setpoint out of range, so only its step is left.
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key=ERROR_NOT_ON_STEP
        )
    refusal = setpoint_refusal(
        entry.runtime_data.parameters.state,
        changed.setpoint,
        schema.zone_titles(entry),
    )
    if refusal is not None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key=refusal.key,
            translation_placeholders=refusal.placeholders,
        )
    # The options as they are now: the source lists of the home are in them too.
    options = settings_options(schema.entry_options(entry), changed)
    call.hass.config_entries.async_update_entry(entry, options=options)


def _async_refresh_coupling_titles(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Give every coupling of two stored zones their current titles.

    A title given by hand is replaced too. Home Assistant writes only a title that
    differs. Call before the update listener is registered: the write would reload
    the entry once more.
    """
    records = [schema.subentry_record(item) for item in entry.subentries.values()]
    for subentry_id, title in coupling_titles(records).items():
        hass.config_entries.async_update_subentry(
            entry, entry.subentries[subentry_id], title=title
        )


def _offset_edits(options: Mapping[str, object]) -> list[ValueEdit]:
    """Return the bounds of the offset the options hold, each one on its own.

    An invalid one is left out, so the parameter keeps its default.
    """
    edits: list[ValueEdit] = []
    for key in (CONF_OFFSET_LOWER, CONF_OFFSET_UPPER):
        if key not in options:
            continue
        definition = PARAMETERS[key]
        value = read_number(options[key], definition.allowed, definition.step)
        if isinstance(value, NumberFault):
            _LOGGER.warning(
                "The stored %s %r is invalid; it takes its default", key, options[key]
            )
            continue
        edits.append(ValueEdit(key, value))
    return edits


async def async_migrate_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Move the bounds of the offset from the options to the parameter registry.

    The options lose them only after the file of the registry was read back with them.
    Until then a failure raises and leaves the entry as it was.
    """
    # A higher minor version comes from a newer integration: nothing to move.
    if entry.minor_version >= ENTRY_MINOR_VERSION:
        return
    options = schema.entry_options(entry)
    parameters = await async_load_registry(hass, entry)
    rejection = await parameters.async_change_by_administrator(
        _offset_edits(options),
        zone_id=None,
        setpoint=effective_setpoint(options),
        zone_ids=schema.zone_titles(entry),
        source=Source.MIGRATION,
    )
    if rejection is not None:
        # No rule reads the offset; going on would drop the values of the options.
        raise ConfigEntryError(f"The offset cannot be moved: {rejection}")
    await parameters.async_save_verified()
    kept = {
        key: value
        for key, value in schema.entry_options(entry).items()
        if key not in (CONF_OFFSET_LOWER, CONF_OFFSET_UPPER)
    }
    hass.config_entries.async_update_entry(
        entry, options=kept, minor_version=ENTRY_MINOR_VERSION
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Read the parameters, build the installation model, then start the cycle."""
    parameters = await async_load_registry(hass, entry)
    history = await async_load_history(hass, entry)
    # The issues of the parameters name them as the forms of "Configure" do.
    names = FormNames(
        await async_get_translations(hass, hass.config.language, "options", [DOMAIN])
    )
    await parameters.async_remove_zones(schema.zone_titles(entry))
    # No await from here on: a change of the configuration made during one of those
    # above has no listener yet, so the subentries are read only now.

    # Before the subentries are read: the model and the issues carry current titles.
    _async_refresh_coupling_titles(hass, entry)
    subentries = [schema.subentry_record(item) for item in entry.subentries.values()]
    # The registry knows the entities of other integrations before they load, so it
    # is read instead of the states. A later change of it reaches the model with the
    # next reload of the entry.
    registry_view = schema.registry_view(hass, device_entity_ids(subentries))
    model = build_model(subentries, schema.entry_options(entry), registry_view)
    # By the stored items, not the model: a zone without a circuit is left out of the
    # model for a while and keeps its last source.
    history.async_forget_inputs(
        {
            item.subentry_id
            for item in subentries
            if item.subentry_type in (SUBENTRY_ZONE, SUBENTRY_CIRCUIT)
        }
    )
    runtime = RuntimeData(model=model, parameters=parameters, history=history)
    entry.runtime_data = runtime
    monitor = InputMonitor(hass, model, parameters)
    titles = {item.subentry_id: item.title for item in subentries}
    async_report_exclusions(hass, model.exclusions, titles)
    async_drop_sensor_issues(hass, model.devices)

    def _async_clear_issues() -> None:
        async_delete_issues(hass, ISSUE_ITEM_PREFIX)
        async_delete_issues(hass, ISSUE_PARAMETER_PREFIX)

    # An unloaded entry has no model, so nothing is left to report; the next setup
    # reports again what is still wrong. The issues of the sensors stay: they
    # remember a silence or a low battery, and the choice to ignore them.
    entry.async_on_unload(_async_clear_issues)
    # Adding, changing or removing a subentry and storing the options all fire the
    # update listeners, so one listener reloads the entry after every change.
    entry.async_on_unload(entry.add_update_listener(_async_reload_on_update))

    async def _async_run_cycle(now: datetime) -> None:
        runtime.cycle_count += 1
        runtime.last_cycle_at = now
        _LOGGER.debug("Cycle %d ran at %s", runtime.cycle_count, now.isoformat())
        # While Home Assistant starts, the entities of other integrations are not
        # there yet, so every sensor would look dead.
        if hass.state is not CoreState.running:
            return
        runtime.evaluation = monitor.evaluate(now)
        history.async_record(
            {
                input_id: None if chosen.value is None else chosen.value.source
                for input_id, chosen in runtime.evaluation.inputs.items()
            },
            time=now,
        )
        async_report_sensors(hass, entry, runtime.evaluation)

    timer = _CycleTimer(hass, _async_run_cycle)

    def _async_follow_interval() -> None:
        minutes = parameters.state.value(CYCLE_INTERVAL)
        timer.set_interval(timedelta(minutes=minutes))

    _async_follow_interval()
    entry.async_on_unload(timer.cancel)
    # A registry somebody still holds after the unload must not start a new timer.
    entry.async_on_unload(parameters.async_add_listener(_async_follow_interval))

    def _async_follow_parameters() -> None:
        async_report_parameters(hass, entry, parameters, names)

    _async_follow_parameters()
    # Removed at the unload too, so that such a registry reports nothing again.
    entry.async_on_unload(parameters.async_add_listener(_async_follow_parameters))


async def async_remove_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Delete the files; a new entry starts with a new registry and history."""
    await schema.parameter_store(hass).async_remove()
    await schema.source_history_store(hass).async_remove()


async def _async_reload_on_update(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Schedule a reload, so that the new configuration builds a new model."""
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Unload the entry; Home Assistant cancels the cycle registered for unload.

    A reload then reads the files and a removal deletes them, so both have to come
    after the writes in progress. Home Assistant itself waits only 10 s.
    """
    await entry.runtime_data.parameters.async_wait_for_writes()
    await entry.runtime_data.history.async_wait_for_writes()
