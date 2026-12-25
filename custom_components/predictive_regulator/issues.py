"""The repair issues of the excluded items, of the parameters and of the sensors."""

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from homeassistant.helpers import issue_registry as ir

from . import schema
from .const import (
    DOMAIN,
    ISSUE_DAMAGED_PARAMETERS,
    ISSUE_DAMAGED_PARAMETERS_AND_ZONES,
    ISSUE_DAMAGED_ZONES,
    ISSUE_ID_DAMAGED,
    ISSUE_ID_REBUILT,
    ISSUE_ITEM_PREFIX,
    ISSUE_PARAMETER_PREFIX,
    ISSUE_REACHED_HIGHEST,
    ISSUE_REACHED_LOWEST,
    ISSUE_REACHED_PREFIX,
    ISSUE_REBUILT_REGISTRY,
    ISSUE_REMOVED_SUFFIX,
    ISSUE_SENSOR_PREFIX,
    ISSUE_SEVERAL_DEVICES,
    ISSUE_SILENT_SENSOR,
    ISSUE_UNNAMED_ITEM,
    ISSUE_ZONE_SUFFIX,
    SENSOR_ISSUES,
)
from .inputs import battery_issue, silence_issue
from .installation import SOURCE_LIST_KEYS, effective_setpoint
from .models import ExclusionReason, ItemKind
from .parameters import PARAMETERS, SILENCE_LIMIT, ParameterUnit
from .registry import Part, RuleFault, paired_key, reached_limits, violations

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator, Mapping
    from datetime import datetime

    from homeassistant.core import HomeAssistant

    from . import PredictiveRegulatorConfigEntry
    from .input_monitor import Evaluation, SensorState
    from .inputs import SensorSnapshot
    from .models import Device, Exclusion
    from .parameter_store import ParameterRegistry
    from .parameters import ParameterDefinition, ParameterGroup
    from .registry import ReachedLimit, RegistryState, SkippedPosition

_LOGGER = logging.getLogger(__name__)


def _issue_key(exclusion: Exclusion) -> str:
    """Return the translation key of the issue of an exclusion.

    The key is the reason, except where its text could not name what is missing: a
    removed zone or device has no name, and a room that lost devices for different
    reasons gets a text for all of them. A source list has a text of its own, also
    one for the entries nothing names: removed sensors, damaged entries and a list
    that cannot be read.
    """
    references = exclusion.references
    if exclusion.source_list is not None:
        key = SOURCE_LIST_KEYS[exclusion.source_list]
        if all(item.name is None for item in references):
            return f"{key}{ISSUE_REMOVED_SUFFIX}"
        return key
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
    # In the text for several reasons and in that of a source list the holder follows
    # its device, in brackets; the other texts list the holders on their own.
    bracketed = key == ISSUE_SEVERAL_DEVICES or exclusion.source_list is not None
    names = [
        f"{_shown_name(item.name)} ({', '.join(map(_shown_name, item.holders))})"
        if bracketed and item.holders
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


def async_report_exclusions(
    hass: HomeAssistant,
    exclusions: Iterable[Exclusion],
    titles: Mapping[str, str],
) -> None:
    """Show one repair issue per exclusion and drop those of other items.

    titles maps a subentry_id to the title of the item. A source list of the home has
    an identifier of its own, which no item has.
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
    async_delete_issues(hass, ISSUE_ITEM_PREFIX, keep=reported)


def async_delete_issues(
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


class FormNames:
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
    names: FormNames,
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


def _reached_key(item: ReachedLimit) -> str:
    """Return the translation key of the issue of a value on a bound.

    The text of an outermost limit does not ask to widen the range, which no form
    would take.
    """
    # Both sides are rounded to the step of the parameter, so equality is safe.
    allowed = PARAMETERS[item.key].allowed
    if item.part is Part.LOWER and item.value == allowed.lower:
        return ISSUE_REACHED_LOWEST
    if item.part is Part.UPPER and item.value == allowed.upper:
        return ISSUE_REACHED_HIGHEST
    return f"{ISSUE_REACHED_PREFIX}{item.part.value}"


def _limit_issues(
    state: RegistryState, zones: Mapping[str, str], names: FormNames
) -> Iterator[_ParameterIssue]:
    """Yield an issue for every learned value that stands on a bound of its range."""
    for item in reached_limits(state, zones):
        yield _placed_issue(
            _reached_key(item),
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
    names: FormNames,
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
    names: FormNames,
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
    yield _ParameterIssue(ISSUE_ID_DAMAGED, key, placeholders)


def _rebuilt_issues(rebuilt_from: str | None) -> Iterator[_ParameterIssue]:
    """Yield the issue of a parameter file that was damaged as a whole."""
    if rebuilt_from is not None:
        yield _ParameterIssue(
            ISSUE_ID_REBUILT, ISSUE_REBUILT_REGISTRY, {"file": rebuilt_from}
        )


def async_report_parameters(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    parameters: ParameterRegistry,
    names: FormNames,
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
    async_delete_issues(hass, ISSUE_PARAMETER_PREFIX, keep=reported)


# --- Repair issues of the sensors ------------------------------------------------


def _sensor_issue_id(key: str, device_id: str, entity_id: str) -> str:
    """Return the id of an issue of a sensor; another entity has another issue."""
    return f"{key}_{device_id}_{entity_id}"


def async_drop_sensor_issues(hass: HomeAssistant, devices: Iterable[Device]) -> None:
    """Delete the issues of the sensors the model does not have; the others stay.

    Nothing evaluates a sensor left out of the model, or an entity a sensor had
    before, so their issues would never go.
    """
    keep = {
        _sensor_issue_id(key, device.subentry_id, device.entity_id)
        for device in devices
        for key in SENSOR_ISSUES
    }
    async_delete_issues(hass, ISSUE_SENSOR_PREFIX, keep=keep)


def _async_follow_sensor_issue(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    sensor: SensorState,
    snapshot: SensorSnapshot,
    key: str,
    now: datetime,
) -> None:
    """Show or drop one issue of one sensor, as its rule says now."""
    issue_id = _sensor_issue_id(key, sensor.device_id, sensor.entity_id)
    # The registry is the memory of the issue, also of one inactive after a restart.
    active = ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    limit = entry.runtime_data.parameters.state.value(SILENCE_LIMIT)
    if key == ISSUE_SILENT_SENSOR:
        wanted = silence_issue(
            snapshot,
            missing_since=sensor.missing_since,
            active=active,
            now=now,
            silence_limit=timedelta(minutes=limit),
        )
    else:
        wanted = battery_issue(snapshot.battery, active=active)
    if not wanted:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    # A sensor removed while the entry still runs on its old model: Home Assistant
    # refuses to link an issue to it.
    subentry = entry.subentries.get(sensor.device_id)
    if subentry is None:
        return
    placeholders = {"name": _shown_name(subentry.title)}
    if key == ISSUE_SILENT_SENSOR:
        placeholders["limit"] = _with_unit(limit, PARAMETERS[SILENCE_LIMIT].unit)
    # Created again while it lasts, which keeps the choice to ignore it. The link
    # makes Home Assistant delete it with the sensor and with the entry.
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        config_entry_id=entry.entry_id,
        config_subentry_id=sensor.device_id,
        is_fixable=False,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=key,
        translation_placeholders=placeholders,
    )


def async_report_sensors(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    evaluation: Evaluation,
) -> None:
    """Show and drop the issues about the silence and the battery of the sensors.

    A sensor whose evaluation failed keeps its issues as they are. A failure of one
    issue is logged and stops no other.
    """
    for sensor in evaluation.sensors.values():
        if sensor.snapshot is None:
            continue
        for key in SENSOR_ISSUES:
            try:
                _async_follow_sensor_issue(
                    hass, entry, sensor, sensor.snapshot, key, evaluation.time
                )
            except Exception:
                _LOGGER.exception(
                    "The issue %s of the sensor %s cannot be reported",
                    key,
                    sensor.entity_id,
                )
