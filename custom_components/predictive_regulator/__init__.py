"""The Predictive Regulator integration."""

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from awesomeversion import AwesomeVersion
from homeassistant import const as ha_const
from homeassistant.config_entries import ConfigEntry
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
    ISSUE_DAMAGED_PARAMETERS,
    ISSUE_DAMAGED_PARAMETERS_AND_ZONES,
    ISSUE_DAMAGED_ZONES,
    ISSUE_ITEM_PREFIX,
    ISSUE_PARAMETER_PREFIX,
    ISSUE_REACHED_PREFIX,
    ISSUE_REBUILT_REGISTRY,
    ISSUE_REMOVED_SUFFIX,
    ISSUE_SEVERAL_DEVICES,
    ISSUE_UNNAMED_ITEM,
    ISSUE_UNSUPPORTED_HA_VERSION,
    ISSUE_ZONE_SUFFIX,
    MIN_HA_VERSION,
    SERVICE_SET_SETPOINT,
)
from .installation import (
    InvalidSettings,
    build_model,
    coupling_titles,
    device_entity_ids,
    effective_setpoint,
    read_settings,
    settings_options,
)
from .models import ExclusionReason, ItemKind
from .parameter_store import async_load_registry, setpoint_refusal
from .parameters import (
    CYCLE_INTERVAL,
    PARAMETERS,
    NumberFault,
    ParameterUnit,
    read_number,
)
from .registry import (
    RuleFault,
    Source,
    ValueEdit,
    paired_key,
    reached_limits,
    violations,
)

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Collection,
        Coroutine,
        Iterable,
        Iterator,
        Mapping,
    )
    from datetime import datetime

    from homeassistant.core import HomeAssistant, ServiceCall

    from .models import Exclusion, InstallationModel
    from .parameter_store import ParameterRegistry
    from .parameters import ParameterDefinition, ParameterGroup
    from .registry import RegistryState, SkippedPosition

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)  # type: ignore[misc]  # Any from HA API: config_entry_only_config_schema(domain: str) -> Callable[[dict], dict]


@dataclass(slots=True)
class RuntimeData:
    """State of a loaded config entry."""

    # Frozen; a change of the configuration reloads the entry with a new model.
    model: InstallationModel
    # Saved in its own file; a change of a parameter does not reload the entry.
    parameters: ParameterRegistry
    cycle_count: int = 0
    last_cycle_at: datetime | None = None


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
    options = settings_options(changed)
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
    # The issues of the parameters name them as the forms of "Configure" do.
    names = _FormNames(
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
    runtime = RuntimeData(model=model, parameters=parameters)
    entry.runtime_data = runtime
    titles = {item.subentry_id: item.title for item in subentries}
    _async_report_exclusions(hass, model.exclusions, titles)

    def _async_clear_issues() -> None:
        _async_delete_issues(hass, ISSUE_ITEM_PREFIX)
        _async_delete_issues(hass, ISSUE_PARAMETER_PREFIX)

    # An unloaded entry has no model, so nothing is left to report; the next setup
    # reports again what is still wrong.
    entry.async_on_unload(_async_clear_issues)
    # Adding, changing or removing a subentry and storing the options all fire the
    # update listeners, so one listener reloads the entry after every change.
    entry.async_on_unload(entry.add_update_listener(_async_reload_on_update))

    async def _async_run_cycle(now: datetime) -> None:
        runtime.cycle_count += 1
        runtime.last_cycle_at = now
        _LOGGER.debug("Cycle %d ran at %s", runtime.cycle_count, now.isoformat())

    timer = _CycleTimer(hass, _async_run_cycle)

    def _async_follow_interval() -> None:
        minutes = parameters.state.value(CYCLE_INTERVAL)
        timer.set_interval(timedelta(minutes=minutes))

    _async_follow_interval()
    entry.async_on_unload(timer.cancel)
    # A registry somebody still holds after the unload must not start a new timer.
    entry.async_on_unload(parameters.async_add_listener(_async_follow_interval))

    def _async_follow_parameters() -> None:
        _async_report_parameters(hass, entry, parameters, names)

    _async_follow_parameters()
    # Removed at the unload too, so that such a registry reports nothing again.
    entry.async_on_unload(parameters.async_add_listener(_async_follow_parameters))


async def async_remove_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Delete the parameter file; a new entry starts with a new registry."""
    await schema.parameter_store(hass).async_remove()


def _issue_key(exclusion: Exclusion) -> str:
    """Return the translation key of the issue of an exclusion.

    The key is the reason, except where its text could not name what is missing: a
    removed zone or device has no name, and a room that lost devices for different
    reasons gets a text for all of them.
    """
    references = exclusion.references
    variants = {(item.reason, item.name is None) for item in references}
    if exclusion.kind is ItemKind.ROOM and len(variants) > 1:
        return ISSUE_SEVERAL_DEVICES
    named_by_text = (ExclusionReason.MISSING_ZONE, ExclusionReason.MISSING_DEVICE)
    if exclusion.reason in named_by_text and any(
        item.name is None for item in references
    ):
        return f"{exclusion.reason.value}{ISSUE_REMOVED_SUFFIX}"
    return exclusion.reason.value


def _shown_name(name: str) -> str:
    """Return the name as the text of an issue shows it, also an empty one."""
    return name if name.strip() else ISSUE_UNNAMED_ITEM


def _issue_placeholders(
    exclusion: Exclusion, key: str, title: str | None
) -> dict[str, str]:
    """Return the values the text of the issue can use.

    title is that of the item, None for the settings, which are no item. A value
    with nothing to say is left out rather than set empty, and the text of the
    key does not ask for it.
    """
    references = exclusion.references
    placeholders: dict[str, str] = {}
    if title is not None:
        placeholders["name"] = _shown_name(title)
        placeholders["kind"] = exclusion.kind.value
    if references:
        placeholders["count"] = str(len(references))
    # In the text for several reasons the holder follows its device, in brackets;
    # the other texts list the holders on their own.
    names = [
        f"{_shown_name(item.name)} ({', '.join(map(_shown_name, item.holders))})"
        if key == ISSUE_SEVERAL_DEVICES and item.holders
        else _shown_name(item.name)
        for item in references
        if item.name is not None
    ]
    if names:
        placeholders["missing"] = ", ".join(names)
    holders = {
        name: name for item in references for name in map(_shown_name, item.holders)
    }
    if holders:
        placeholders["holder"] = ", ".join(holders)
    return placeholders


def _async_report_exclusions(
    hass: HomeAssistant,
    exclusions: Iterable[Exclusion],
    titles: Mapping[str, str],
) -> None:
    """Show one repair issue per excluded item and drop those of other items.

    titles maps a subentry_id to the title of the item.
    """
    reported: set[str] = set()
    for exclusion in exclusions:
        issue_id = f"{ISSUE_ITEM_PREFIX}{exclusion.item_id}"
        key = _issue_key(exclusion)
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders=_issue_placeholders(
                exclusion, key, titles.get(exclusion.item_id)
            ),
        )
        reported.add(issue_id)
    _async_delete_issues(hass, ISSUE_ITEM_PREFIX, keep=reported)


def _async_delete_issues(
    hass: HomeAssistant, prefix: str, keep: Collection[str] = ()
) -> None:
    """Delete the repair issues with the prefix, except those with an id in keep.

    The registry is read, not the model: it also holds issues saved before a
    restart of Home Assistant.
    """
    # A copy: deleting changes the registry.
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and issue_id.startswith(prefix) and issue_id not in keep:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


# --- Repair issues of the parameters ---------------------------------------------

# The units the texts of the forms write otherwise than the catalog names them.
_UNIT_SUFFIXES: Final = {
    ParameterUnit.CELSIUS_PER_POINT: " °C per point",
    # The name of the field says it, and a share has none.
    ParameterUnit.PER_HOUR: "",
    ParameterUnit.FRACTION: "",
}


class _FormNames:
    """The names "Configure" shows, taken from the translations of its forms."""

    def __init__(self, translations: Mapping[str, str]) -> None:
        self._translations = translations

    def _step(self, *path: str) -> str:
        # A missing text gives its key: a name must not stop the setup.
        key = ".".join((f"component.{DOMAIN}.options.step", *path))
        return self._translations.get(key, path[-1])

    def parameter(self, key: str) -> str:
        """Return the label of the field of a parameter."""
        return self._step(f"home_{PARAMETERS[key].group.value}", "data", key)

    def group(self, group: ParameterGroup) -> str:
        """Return the title of the form of a group."""
        return self._step(f"home_{group.value}", "title")

    def menu(self, option: str) -> str:
        """Return an entry of the first menu."""
        return self._step("init", "menu_options", option)


@dataclass(frozen=True, slots=True)
class _ParameterIssue:
    """A repair issue of the parameters."""

    issue_id: str
    translation_key: str
    placeholders: dict[str, str]


def _with_unit(value: float, unit: ParameterUnit) -> str:
    """Return a value of a parameter as a text shows it."""
    return f"{value:g}{_UNIT_SUFFIXES.get(unit, f' {unit.value}')}"


def _placed_issue(
    key: str,
    definition: ParameterDefinition,
    zone_id: str | None,
    zones: Mapping[str, str],
    names: _FormNames,
    values: Mapping[str, str],
) -> _ParameterIssue:
    """Return the issue about one parameter of the home (zone_id None) or of a zone."""
    placeholders = {
        "parameter": names.parameter(definition.key),
        "group": names.group(definition.group),
        **values,
    }
    if zone_id is not None:
        key = f"{key}{ISSUE_ZONE_SUFFIX}"
        placeholders["zone"] = zones[zone_id]
    place = "home" if zone_id is None else zone_id
    issue_id = f"{ISSUE_PARAMETER_PREFIX}{key}_{definition.key}_{place}"
    return _ParameterIssue(issue_id, key, placeholders)


def _range_values(
    state: RegistryState, key: str, zone_id: str | None, value: float
) -> dict[str, str]:
    """Return the value and the range of a place as a text shows them."""
    definition = PARAMETERS[key]
    bounds = state.value_range(key, zone_id)
    values = {"value": _with_unit(value, definition.unit)}
    if bounds is not None:
        values["lower"] = _with_unit(bounds.lower, definition.unit)
        values["upper"] = _with_unit(bounds.upper, definition.unit)
    return values


def _limit_issues(
    state: RegistryState, zones: Mapping[str, str], names: _FormNames
) -> Iterator[_ParameterIssue]:
    """Yield an issue for every learned value that stands on a bound of its range."""
    for item in reached_limits(state, zones):
        yield _placed_issue(
            f"{ISSUE_REACHED_PREFIX}{item.part.value}",
            PARAMETERS[item.key],
            item.zone_id,
            zones,
            names,
            _range_values(state, item.key, item.zone_id, item.value),
        )


def _violation_issues(
    state: RegistryState,
    setpoint: float,
    zones: Mapping[str, str],
    names: _FormNames,
) -> Iterator[_ParameterIssue]:
    """Yield an issue for every rule the values break now."""
    for item in violations(state, setpoint, zones):
        definition = PARAMETERS[item.key]
        if item.reason is RuleFault.OUT_OF_RANGE:
            values = _range_values(state, item.key, item.zone_id, item.value)
        else:
            values = {
                "value": _with_unit(item.value, definition.unit),
                # The other side of the pair has the same unit.
                "limit": _with_unit(item.limit, definition.unit),
            }
            other = paired_key(item.reason)
            if other is not None:
                values["other"] = names.parameter(other)
                values["other_group"] = names.group(PARAMETERS[other].group)
        yield _placed_issue(
            item.reason.value, definition, item.zone_id, zones, names, values
        )


def _damage_issues(
    skipped: Iterable[SkippedPosition],
    zones: Mapping[str, str],
    names: _FormNames,
) -> Iterator[_ParameterIssue]:
    """Yield the one issue of the damaged positions, if the list holds any.

    The list is in the order of the forms. A zone removed while the entry runs stays
    on it until the next setup, so only the zones that exist are read.
    """
    damaged = {(item.key, item.zone_id) for item in skipped}
    # A zone lost as a whole is listed with no parameter; it covers the others.
    lost = {
        zone_id: title for zone_id, title in zones.items() if (None, zone_id) in damaged
    }
    lines: list[str] = []
    for zone_id in (None, *zones):
        if zone_id in lost:
            continue
        path = [names.menu("home")]
        if zone_id is not None:
            path = [names.menu("zone"), zones[zone_id]]
        for definition in PARAMETERS.values():
            if (definition.key, zone_id) not in damaged:
                continue
            steps = (
                *path,
                names.group(definition.group),
                names.parameter(definition.key),
            )
            lines.append("- " + " > ".join(steps))
    placeholders: dict[str, str] = {}
    if lines:
        placeholders["parameters"] = "\n".join(lines)
    if lost:
        placeholders["zones"] = ", ".join(f'"{title}"' for title in lost.values())
    if not placeholders:
        return
    if not lost:
        key = ISSUE_DAMAGED_PARAMETERS
    elif not lines:
        key = ISSUE_DAMAGED_ZONES
    else:
        key = ISSUE_DAMAGED_PARAMETERS_AND_ZONES
    # One id for the three texts: it is one list.
    yield _ParameterIssue(f"{ISSUE_PARAMETER_PREFIX}damaged", key, placeholders)


def _rebuilt_issues(rebuilt_from: str | None) -> Iterator[_ParameterIssue]:
    """Yield the issue of a parameter file that was damaged as a whole."""
    if rebuilt_from is not None:
        yield _ParameterIssue(
            f"{ISSUE_PARAMETER_PREFIX}rebuilt",
            ISSUE_REBUILT_REGISTRY,
            {"file": rebuilt_from},
        )


def _async_report_parameters(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    parameters: ParameterRegistry,
    names: _FormNames,
) -> None:
    """Show the repair issues the parameters give now and drop the other ones."""
    zones = schema.zone_titles(entry)
    setpoint = effective_setpoint(schema.entry_options(entry))
    issues = (
        *_limit_issues(parameters.state, zones, names),
        *_violation_issues(parameters.state, setpoint, zones, names),
        *_damage_issues(parameters.skipped, zones, names),
        *_rebuilt_issues(parameters.rebuilt_from),
    )
    for issue in issues:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue.issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue.translation_key,
            translation_placeholders=issue.placeholders,
        )
    reported = {issue.issue_id for issue in issues}
    _async_delete_issues(hass, ISSUE_PARAMETER_PREFIX, keep=reported)


async def _async_reload_on_update(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Schedule a reload, so that the new configuration builds a new model."""
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Unload the entry; Home Assistant cancels the cycle registered for unload.

    A reload then reads the parameter file and a removal deletes it, so both have to
    come after the writes in progress. Home Assistant itself waits only 10 s.
    """
    await entry.runtime_data.parameters.async_wait_for_writes()
