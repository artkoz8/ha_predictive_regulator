"""State of the parameter registry and the rules that read and change it.

Nothing here reads Home Assistant. The state is frozen: a change returns a new state
and leaves the old one alone, and a change that alters nothing returns the old one.
The caller gives the time of a change and the identifier of a new registry. No data
makes these functions raise.

Only deviations from the catalog are stored: a position of the home or of a zone has
its own value, its own range, or both. A zone keeps every value it was given. A
learned value of the home is stored also when it equals the default: some defaults
stand on a bound of the range, and only a stored value tells that learning reached
it. The value of a place is its own one, else the one of the home, else the default;
the range follows the same order on its own.

Two kinds of rules tie values together: a learned or hybrid value lies in its range,
and three pairs of values must not contradict each other. A write is refused only for
a broken rule it causes or changes: a value or a range for the first kind, a written
value for a pair. A learned value that a new range moves can make a pair that was
broken before worse; the write still passes. A rule broken before, for example after
damaged data or a changed default, is listed by violations() and blocks nothing else.

The stored form, which read_state() takes apart; home and zones are there also when
they are empty:

    {"registry_id": str, "version": int,
     "home": {key: position}, "zones": {subentry_id: {key: position}},
     "history": [record, ...]}
    position: {"value": number | None, "range": [lower, upper] | None,
               "value_source": str | None, "range_source": str | None,
               "changed_at": ISO 8601 str, "changed_version": int}
    record: {"version": int, "time": ISO 8601 str, "key": str | None,
             "zone_id": str | None, "old_value": number | None,
             "new_value": number | None, "old_range": [lower, upper] | None,
             "new_range": [lower, upper] | None, "source": str}
"""

import logging
import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Final, TypeGuard, TypeIs

from .parameters import (
    MASS_DURATION,
    MIN_PULSE,
    PARAMETERS,
    SAFETY_LIMIT,
    TOLERANCE,
    VETO_THRESHOLD,
    Bounds,
    NumberFault,
    ParameterDefinition,
    read_number,
    snap_to_step,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Sequence

_LOGGER = logging.getLogger(__name__)

HISTORY_LIMIT: Final = 1000


class Source(StrEnum):
    """Where a value or a range comes from."""

    ADMINISTRATOR = "administrator"
    LEARNED = "learned"
    MIGRATION = "migration"
    # A narrowed range moved a learned value; the value stays learned.
    RANGE_CHANGE = "range_change"
    ZONE_REMOVED = "zone_removed"
    # The stored data could not be read, so the record has no old value or range.
    DAMAGED = "damaged"


# A stored position never has a source that only the history uses.
_VALUE_SOURCES: Final = (Source.ADMINISTRATOR, Source.LEARNED, Source.MIGRATION)
# Nothing learns a hard limit.
_HARD_LIMIT_SOURCES: Final = (Source.ADMINISTRATOR, Source.MIGRATION)
_RANGE_SOURCES: Final = (Source.ADMINISTRATOR, Source.MIGRATION)


class RuleFault(StrEnum):
    """Why a rule of the registry refuses a write, apart from the number itself."""

    # No such parameter in the catalog, or none per zone.
    UNKNOWN_PARAMETER = "unknown_parameter"
    UNKNOWN_ZONE = "unknown_zone"
    # A range for a hard limit.
    NO_RANGE = "no_range"
    # A learned write of a hard limit.
    HARD_LIMIT = "hard_limit"
    INCOMPLETE_RANGE = "incomplete_range"
    REVERSED_RANGE = "reversed_range"
    # The value of a place does not lie in the range of the place.
    OUT_OF_RANGE = "out_of_range"
    SAFETY_NOT_ABOVE_SETPOINT = "safety_not_above_setpoint"
    MASS_SHORTER_THAN_PULSE = "mass_shorter_than_pulse"
    VETO_ABOVE_TOLERANCE = "veto_above_tolerance"


class Part(StrEnum):
    """Field of a parameter in a form."""

    VALUE = "value"
    LOWER = "lower"
    UPPER = "upper"


@dataclass(frozen=True, slots=True)
class Position:
    """Own value and range of one parameter in one place; at least one is set."""

    value: float | None
    value_range: Bounds | None
    # None exactly when the value is, and the same for the range.
    value_source: Source | None
    range_source: Source | None
    # Time and version of the last change.
    changed_at: datetime
    changed_version: int


@dataclass(frozen=True, slots=True)
class HistoryRecord:
    """One change of one position; None means no own value or range."""

    version: int
    time: datetime
    # None: every parameter of a zone that was damaged as a whole.
    key: str | None
    # None: the home.
    zone_id: str | None
    old_value: float | None
    new_value: float | None
    old_range: Bounds | None
    new_range: Bounds | None
    source: Source


@dataclass(frozen=True, slots=True)
class VersionMark:
    """Name of one set of stored values; collected data keeps the whole of it.

    The number alone can repeat: after a write of the file that failed, or with an
    older file restored, the next change gets a number that is used already. Marks
    are compared for equality only, because the clock can go back. time is None for
    version 0 and for a version whose record cannot be read.
    """

    registry_id: str
    number: int
    time: datetime | None


@dataclass(frozen=True, slots=True)
class RegistryState:
    """Content of the registry. zones maps a subentry_id to its positions."""

    registry_id: str
    version: int
    home: Mapping[str, Position]
    zones: Mapping[str, Mapping[str, Position]]
    # The last HISTORY_LIMIT changes, the oldest first.
    history: tuple[HistoryRecord, ...]

    @property
    def version_mark(self) -> VersionMark:
        """Return the mark of the current set of values."""
        # The records of a version have one time and end the history.
        last = self.history[-1] if self.history else None
        time = None if last is None or last.version != self.version else last.time
        return VersionMark(self.registry_id, self.version, time)

    def position(self, key: str, zone_id: str | None) -> Position | None:
        """Return the own position of the home (zone_id None) or of a zone."""
        if zone_id is None:
            return self.home.get(key)
        zone = self.zones.get(zone_id)
        return None if zone is None else zone.get(key)

    def _inherited(self, key: str, zone_id: str | None) -> tuple[Position, ...]:
        """Return the positions a place reads, the nearest first."""
        places = (None,) if zone_id is None else (zone_id, None)
        return tuple(
            position
            for place in places
            if (position := self.position(key, place)) is not None
        )

    def value(self, key: str, zone_id: str | None = None) -> float:
        """Return the value of the zone, else of the home, else the default.

        The key must be one of the catalog.
        """
        for position in self._inherited(key, zone_id):
            if position.value is not None:
                return position.value
        return PARAMETERS[key].default

    def value_range(self, key: str, zone_id: str | None = None) -> Bounds | None:
        """Return the range of the zone, else of the home, else the default one.

        None for a hard limit. The key must be one of the catalog.
        """
        learning = PARAMETERS[key].learning
        if learning is None:
            return None
        for position in self._inherited(key, zone_id):
            if position.value_range is not None:
                return position.value_range
        return learning.default_range

    def value_source(self, key: str, zone_id: str | None = None) -> Source | None:
        """Return the source of the value of the place, None for the default."""
        for position in self._inherited(key, zone_id):
            if position.value is not None:
                return position.value_source
        return None


def empty_state(registry_id: str) -> RegistryState:
    """Return a new registry: every parameter has its default."""
    return RegistryState(
        registry_id=registry_id, version=0, home={}, zones={}, history=()
    )


@dataclass(frozen=True, slots=True)
class ValueEdit:
    """A new own value of a parameter, as submitted; None removes it."""

    key: str
    value: object


@dataclass(frozen=True, slots=True)
class RangeEdit:
    """A new own range of a parameter, as submitted; two None remove it."""

    key: str
    lower: object
    upper: object


type ParameterEdit = ValueEdit | RangeEdit


@dataclass(frozen=True, slots=True)
class FieldError:
    """Why a write is refused, at the field that shows it."""

    key: str
    part: Part
    reason: NumberFault | RuleFault
    # None: the home.
    zone_id: str | None
    # The number the field conflicts with: a bound, the setpoint, the other value of
    # a pair, or the value that a range leaves out. None when there is none.
    limit: float | None = None
    # Where the submitted range would move a learned value, which is then what breaks
    # the rule. None when the write moves none into it.
    moved: float | None = None


@dataclass(frozen=True, slots=True)
class Rejection:
    """A refused write: the state does not change."""

    errors: tuple[FieldError, ...]


@dataclass(frozen=True, slots=True)
class Violation:
    """A rule the values of a place break now."""

    reason: RuleFault
    # The parameter out of its range, or the first one of the pair.
    key: str
    # None: the home.
    zone_id: str | None
    value: float
    # The bound, the setpoint or the other value of the pair.
    limit: float


@dataclass(frozen=True, slots=True)
class ReachedLimit:
    """A learned value that stands on a bound of the range of a place."""

    key: str
    # None: the home.
    zone_id: str | None
    value: float
    part: Part


@dataclass(frozen=True, slots=True)
class _Pair:
    """Two numbers that must not contradict each other."""

    reason: RuleFault
    key: str
    # None: the other side is the main setpoint.
    other: str | None
    holds: Callable[[float, float], bool]

    @property
    def keys(self) -> tuple[str, ...]:
        """Return the parameters of the pair."""
        return (self.key,) if self.other is None else (self.key, self.other)


_PAIRS: Final = (
    _Pair(
        RuleFault.SAFETY_NOT_ABOVE_SETPOINT,
        SAFETY_LIMIT,
        None,
        lambda limit, setpoint: limit > setpoint,
    ),
    _Pair(
        RuleFault.MASS_SHORTER_THAN_PULSE,
        MASS_DURATION,
        MIN_PULSE,
        lambda duration, pulse: duration >= pulse,
    ),
    _Pair(
        RuleFault.VETO_ABOVE_TOLERANCE,
        VETO_THRESHOLD,
        TOLERANCE,
        lambda threshold, tolerance: threshold <= tolerance,
    ),
)


def paired_key(reason: RuleFault) -> str | None:
    """Return the other parameter of the pair of a rule, None when the rule has none."""
    return next((pair.other for pair in _PAIRS if pair.reason is reason), None)


# --- Rules on a state ------------------------------------------------------------


def _all_violations(
    state: RegistryState, setpoint: float, zone_ids: Collection[str]
) -> list[Violation]:
    """Return the broken rules of the home and of every zone, inherited ones too."""
    found: list[Violation] = []
    for zone_id in (None, *zone_ids):
        for definition in PARAMETERS.values():
            bounds = state.value_range(definition.key, zone_id)
            if bounds is None:
                continue
            value = state.value(definition.key, zone_id)
            if not bounds.holds(value):
                limit = bounds.lower if value < bounds.lower else bounds.upper
                found.append(
                    Violation(
                        RuleFault.OUT_OF_RANGE, definition.key, zone_id, value, limit
                    )
                )
        for pair in _PAIRS:
            value = state.value(pair.key, zone_id)
            other = setpoint if pair.other is None else state.value(pair.other, zone_id)
            if not pair.holds(value, other):
                found.append(Violation(pair.reason, pair.key, zone_id, value, other))
    return found


def _members(violation: Violation) -> tuple[str, ...]:
    """Return the parameters a broken rule is about."""
    for pair in _PAIRS:
        if pair.reason is violation.reason:
            return pair.keys
    return (violation.key,)


def _has_own_member(state: RegistryState, violation: Violation) -> bool:
    """Return whether the place has something of its own behind the broken rule.

    An own range alone counts for a value outside its range, not for a pair: a pair
    compares values only.
    """
    return any(
        (position := state.position(key, violation.zone_id)) is not None
        and (position.value is not None or violation.reason is RuleFault.OUT_OF_RANGE)
        for key in _members(violation)
    )


def violations(
    state: RegistryState, setpoint: float, zone_ids: Collection[str]
) -> tuple[Violation, ...]:
    """Return the rules broken now, for the home and for the zones.

    A zone that reads all the values of a rule from the home is not listed: the home
    is listed for it.
    """
    return tuple(
        item
        for item in _all_violations(state, setpoint, zone_ids)
        if item.zone_id is None or _has_own_member(state, item)
    )


def setpoint_conflict(
    state: RegistryState, setpoint: float, zone_ids: Collection[str]
) -> Violation | None:
    """Return the lowest safety limit the setpoint does not stay below, None if none.

    value of the result is the limit. A zone without a limit of its own is covered by
    the home.
    """
    lowest: Violation | None = None
    for item in violations(state, setpoint, zone_ids):
        if item.reason is RuleFault.SAFETY_NOT_ABOVE_SETPOINT and (
            lowest is None or item.value < lowest.value
        ):
            lowest = item
    return lowest


def reached_limits(
    state: RegistryState, zone_ids: Collection[str]
) -> tuple[ReachedLimit, ...]:
    """Return the places where a learned value stands on a bound of the range.

    A zone with no own value and no own range is not listed: it reads both from the
    home.
    """
    found: list[ReachedLimit] = []
    for zone_id in (None, *zone_ids):
        for key in PARAMETERS:
            if zone_id is not None and state.position(key, zone_id) is None:
                continue
            bounds = state.value_range(key, zone_id)
            if bounds is None or state.value_source(key, zone_id) is not Source.LEARNED:
                continue
            value = state.value(key, zone_id)
            if value in (bounds.lower, bounds.upper):
                part = Part.LOWER if value == bounds.lower else Part.UPPER
                found.append(ReachedLimit(key, zone_id, value, part))
    return tuple(found)


def _value_changed(
    old: RegistryState, new: RegistryState, key: str, zone_id: str | None
) -> bool:
    """Return whether the own value of a place or the one it reads differs."""
    before = old.position(key, zone_id)
    after = new.position(key, zone_id)
    return (
        None if before is None else before.value,
        old.value(key, zone_id),
    ) != (
        None if after is None else after.value,
        new.value(key, zone_id),
    )


def _range_changed(
    old: RegistryState, new: RegistryState, key: str, zone_id: str | None
) -> bool:
    """Return whether the own range of a place or the one it reads differs."""
    before = old.position(key, zone_id)
    after = new.position(key, zone_id)
    return (
        None if before is None else before.value_range,
        old.value_range(key, zone_id),
    ) != (
        None if after is None else after.value_range,
        new.value_range(key, zone_id),
    )


def _changed_members(
    old: RegistryState, written: RegistryState, new: RegistryState, broken: Violation
) -> tuple[str, ...]:
    """Return the parameters of a broken rule that the write changes in its place.

    For a pair only the values that were written count: not a changed range, and not
    a learned value that the changed range moved.
    """
    zone_id = broken.zone_id
    if broken.reason is RuleFault.OUT_OF_RANGE:
        return tuple(
            key
            for key in _members(broken)
            if _value_changed(old, new, key, zone_id)
            or _range_changed(old, new, key, zone_id)
        )
    return tuple(
        key for key in _members(broken) if _value_changed(old, written, key, zone_id)
    )


def _rejected(
    old: RegistryState,
    written: RegistryState,
    new: RegistryState,
    setpoint: float,
    zone_ids: Collection[str],
) -> list[Violation]:
    """Return the broken rules that refuse the write from old to new.

    written is the state before a changed range moved the learned values, new the one
    after it.
    """
    before = {
        (item.reason, item.key, item.zone_id)
        for item in _all_violations(old, setpoint, zone_ids)
    }
    refused = [
        item
        for item in _all_violations(new, setpoint, zone_ids)
        if (item.reason, item.key, item.zone_id) not in before
        or _changed_members(old, written, new, item)
    ]
    home = {(item.reason, item.key) for item in refused if item.zone_id is None}
    # A zone that only repeats the refusal of the home adds no error of its own.
    return [
        item
        for item in refused
        if item.zone_id is None
        or _has_own_member(new, item)
        or (item.reason, item.key) not in home
    ]


def _moving_end(
    old: RegistryState, new: RegistryState, key: str, zone_id: str | None
) -> Part:
    """Return the changed end of the range that moved the learned value of a place."""
    position = new.position(key, zone_id)
    # A zone without its own value reads the moved one of the home.
    holder = None if position is None or position.value is None else zone_id
    before = old.value_range(key, holder)
    after = new.value_range(key, holder)
    lower_changed = (before and before.lower) != (after and after.lower)
    upper_changed = (before and before.upper) != (after and after.upper)
    if lower_changed and upper_changed:
        up = new.value(key, holder) > old.value(key, holder)
        return Part.LOWER if up else Part.UPPER
    # A value outside its range before the write can stop at the end left alone.
    return Part.LOWER if lower_changed else Part.UPPER


def _errors(
    old: RegistryState, written: RegistryState, new: RegistryState, broken: Violation
) -> tuple[FieldError, ...]:
    """Return the errors of a broken rule, at the fields the write changes.

    A rule broken only by a learned value that the changed range moved is shown at
    the end of the range, because nobody entered that value. In a pair it is the value
    of the first parameter, the only one of a pair that can be learned.
    """
    zone_id = broken.zone_id
    members = _changed_members(old, written, new, broken)
    if _value_changed(written, new, broken.key, zone_id) and (
        broken.reason is RuleFault.OUT_OF_RANGE or not members
    ):
        part = _moving_end(old, new, broken.key, zone_id)
        return (
            FieldError(
                broken.key,
                part,
                broken.reason,
                zone_id,
                broken.limit,
                moved=broken.value,
            ),
        )
    if broken.reason is RuleFault.OUT_OF_RANGE:
        if _value_changed(old, new, broken.key, zone_id):
            part, limit = Part.VALUE, broken.limit
        else:
            part = Part.LOWER if broken.value < broken.limit else Part.UPPER
            limit = broken.value
        return (FieldError(broken.key, part, broken.reason, zone_id, limit),)
    return tuple(
        FieldError(
            key,
            Part.VALUE,
            broken.reason,
            zone_id,
            broken.limit if key == broken.key else broken.value,
        )
        for key in members
    )


# --- Writes ----------------------------------------------------------------------


def _with_position(
    state: RegistryState,
    key: str,
    zone_id: str | None,
    position: Position | None,
) -> RegistryState:
    """Return the state with the position of a place replaced, or removed for None."""
    current = state.home if zone_id is None else state.zones.get(zone_id, {})
    positions = {other: item for other, item in current.items() if other != key}
    if position is not None:
        positions[key] = position
    if zone_id is None:
        return replace(state, home=positions)
    zones = {other: item for other, item in state.zones.items() if other != zone_id}
    if positions:
        zones[zone_id] = positions
    return replace(state, zones=zones)


def _record(
    old: RegistryState,
    new: RegistryState,
    key: str,
    zone_id: str | None,
    source: Source,
    time: datetime,
) -> HistoryRecord | None:
    """Return the record of the change of a position, None when it did not change."""
    before = old.position(key, zone_id)
    after = new.position(key, zone_id)
    old_value = None if before is None else before.value
    new_value = None if after is None else after.value
    old_range = None if before is None else before.value_range
    new_range = None if after is None else after.value_range
    if (old_value, old_range) == (new_value, new_range):
        return None
    return HistoryRecord(
        version=old.version + 1,
        time=time,
        key=key,
        zone_id=zone_id,
        old_value=old_value,
        new_value=new_value,
        old_range=old_range,
        new_range=new_range,
        source=source,
    )


def _committed(
    old: RegistryState,
    new: RegistryState,
    records: Sequence[HistoryRecord],
    time: datetime,
) -> RegistryState:
    """Return the new state as one version of the registry, old when nothing changed."""
    if not records:
        return old
    version = old.version + 1
    for record in records:
        if record.key is None:
            # The zone was lost as a whole: there is no position to stamp.
            continue
        position = new.position(record.key, record.zone_id)
        if position is not None:
            position = replace(position, changed_at=time, changed_version=version)
            new = _with_position(new, record.key, record.zone_id, position)
    history = (*old.history, *records)[-HISTORY_LIMIT:]
    return replace(new, version=version, history=history)


def _definition(key: str, zone_id: str | None) -> ParameterDefinition | None:
    """Return the parameter of the key, None when the place cannot have it."""
    definition = PARAMETERS.get(key)
    if definition is None or (zone_id is not None and definition.home_only):
        return None
    return definition


def _place_fault(
    key: str, zone_id: str | None, zone_ids: Collection[str]
) -> RuleFault | None:
    """Return why the place cannot be written for the parameter."""
    if _definition(key, zone_id) is None:
        return RuleFault.UNKNOWN_PARAMETER
    if zone_id is not None and zone_id not in zone_ids:
        return RuleFault.UNKNOWN_ZONE
    return None


def _read_range(
    edit: RangeEdit, definition: ParameterDefinition, zone_id: str | None
) -> Bounds | tuple[FieldError, ...] | None:
    """Return the submitted range, None to remove the own one, or the errors."""
    key = definition.key
    if definition.learning is None:
        return (FieldError(key, Part.LOWER, RuleFault.NO_RANGE, zone_id),)
    if edit.lower is None and edit.upper is None:
        return None
    if edit.lower is None or edit.upper is None:
        part = Part.LOWER if edit.lower is None else Part.UPPER
        return (FieldError(key, part, RuleFault.INCOMPLETE_RANGE, zone_id),)
    lower = read_number(edit.lower, definition.allowed, definition.step)
    upper = read_number(edit.upper, definition.allowed, definition.step)
    if isinstance(lower, NumberFault) or isinstance(upper, NumberFault):
        return tuple(
            FieldError(key, part, number, zone_id)
            for part, number in ((Part.LOWER, lower), (Part.UPPER, upper))
            if isinstance(number, NumberFault)
        )
    if lower > upper:
        return (
            FieldError(key, Part.UPPER, RuleFault.REVERSED_RANGE, zone_id, limit=lower),
        )
    return Bounds(lower, upper)


def _edited(
    state: RegistryState,
    edit: ParameterEdit,
    zone_id: str | None,
    source: Source,
    time: datetime,
) -> RegistryState | tuple[FieldError, ...]:
    """Return the state with one edit applied, or the errors of its numbers."""
    definition = PARAMETERS[edit.key]
    position = state.position(edit.key, zone_id)
    if position is None:
        position = Position(None, None, None, None, time, state.version)
    if isinstance(edit, ValueEdit):
        value: float | None = None
        if edit.value is not None:
            number = read_number(edit.value, definition.allowed, definition.step)
            if isinstance(number, NumberFault):
                return (FieldError(edit.key, Part.VALUE, number, zone_id),)
            value = number
        # The home stores deviations only; a zone keeps every value it was given.
        if zone_id is None and value == definition.default:
            value = None
        if value == position.value:
            return state
        position = replace(
            position, value=value, value_source=None if value is None else source
        )
    else:
        bounds = _read_range(edit, definition, zone_id)
        if isinstance(bounds, tuple):
            return bounds
        learning = definition.learning
        if (
            zone_id is None
            and learning is not None
            and bounds == learning.default_range
        ):
            bounds = None
        if bounds == position.value_range:
            return state
        position = replace(
            position,
            value_range=bounds,
            range_source=None if bounds is None else source,
        )
    kept = position.value is not None or position.value_range is not None
    return _with_position(state, edit.key, zone_id, position if kept else None)


def _moved_into_ranges(
    old: RegistryState,
    new: RegistryState,
    keys: Collection[str],
    zone_ids: Collection[str],
) -> RegistryState:
    """Move the learned values that a changed range of their place leaves out.

    Each goes to the nearest bound and stays learned. A value of the administrator
    stays where it is and so refuses the write.
    """
    for key in keys:
        for zone_id in (None, *zone_ids):
            position = new.position(key, zone_id)
            bounds = new.value_range(key, zone_id)
            if (
                position is None
                or position.value is None
                or position.value_source is not Source.LEARNED
                or bounds is None
                or bounds == old.value_range(key, zone_id)
                or bounds.holds(position.value)
            ):
                continue
            nearest = bounds.lower if position.value < bounds.lower else bounds.upper
            new = _with_position(new, key, zone_id, replace(position, value=nearest))
    return new


def change_by_administrator(
    state: RegistryState,
    edits: Sequence[ParameterEdit],
    *,
    zone_id: str | None,
    setpoint: float,
    zone_ids: Collection[str],
    time: datetime,
    source: Source = Source.ADMINISTRATOR,
) -> RegistryState | Rejection:
    """Return the state with the edited fields of one place, or why they are refused.

    zone_id None is the home. setpoint is the main setpoint of the entry options and
    zone_ids are the zones that exist. All edits make one version. The step of a
    learned write does not limit them. source is MIGRATION for moved settings.
    """
    errors: list[FieldError] = []
    for edit in edits:
        fault = _place_fault(edit.key, zone_id, zone_ids)
        if fault is not None:
            part = Part.VALUE if isinstance(edit, ValueEdit) else Part.LOWER
            errors.append(FieldError(edit.key, part, fault, zone_id))
    if errors:
        return Rejection(tuple(errors))

    new = state
    for edit in edits:
        result = _edited(new, edit, zone_id, source, time)
        if isinstance(result, RegistryState):
            new = result
        else:
            errors.extend(result)
    if errors:
        return Rejection(tuple(errors))

    keys = tuple({edit.key: edit.key for edit in edits})
    moved = _moved_into_ranges(state, new, keys, zone_ids)
    for broken in _rejected(state, new, moved, setpoint, zone_ids):
        errors.extend(_errors(state, new, moved, broken))
    if errors:
        return Rejection(tuple(errors))

    records = [
        record
        for key in keys
        if (record := _record(state, new, key, zone_id, source, time)) is not None
    ]
    records += [
        record
        for key in keys
        for place in (None, *zone_ids)
        if (record := _record(new, moved, key, place, Source.RANGE_CHANGE, time))
        is not None
    ]
    return _committed(state, moved, records, time)


def change_learned(
    state: RegistryState,
    key: str,
    target: object,
    *,
    zone_id: str | None,
    setpoint: float,
    zone_ids: Collection[str],
    time: datetime,
) -> RegistryState | Rejection:
    """Return the state with a learned value moved toward the target.

    The value moves by at most the largest step and stays in the range of its place.
    A value of the home also stays in the own ranges of the zones that read it; when
    it is outside one already, it only moves toward it, so two zones on opposite
    sides stop it. A hard limit and a value that breaks a pair are refused. So is a
    value that is outside its range now, until the administrator changes one of them:
    not every move could keep both the step and the range.

    A place with no value of its own, whose value stands on a bound the target lies
    past, gets that value as its own learned one although it does not move, so that
    the bound is reported. A zone then no longer follows the home. Learning that leads
    the home away from the range of a zone that does not hold its value stores nothing:
    violations() lists that zone already.
    """

    def _refused(
        reason: NumberFault | RuleFault, limit: float | None = None
    ) -> Rejection:
        return Rejection((FieldError(key, Part.VALUE, reason, zone_id, limit),))

    fault = _place_fault(key, zone_id, zone_ids)
    if fault is not None:
        return _refused(fault)
    definition = PARAMETERS[key]
    learning = definition.learning
    bounds = state.value_range(key, zone_id)
    if learning is None or bounds is None:
        return _refused(RuleFault.HARD_LIMIT)
    if isinstance(target, bool) or not isinstance(target, int | float):
        return _refused(NumberFault.NOT_A_NUMBER)
    if isinstance(target, float) and not math.isfinite(target):
        return _refused(NumberFault.NOT_A_NUMBER)

    current = state.value(key, zone_id)
    if not bounds.holds(current):
        limit = bounds.lower if current < bounds.lower else bounds.upper
        return _refused(RuleFault.OUT_OF_RANGE, limit)
    # Where the target points, at most one largest step away, never clamped to the
    # allowed values: those would hide a target past a value that stands on one.
    aimed = snap_to_step(
        min(max(target, current - learning.max_step), current + learning.max_step),
        definition.step,
    )
    lower = max(bounds.lower, current - learning.max_step)
    upper = min(bounds.upper, current + learning.max_step)
    # The target leads away from the range of a zone that does not hold the value.
    away = False
    if zone_id is None:
        for other in zone_ids:
            position = state.position(key, other)
            if (
                position is None
                or position.value is not None
                or position.value_range is None
            ):
                continue
            own = position.value_range
            # A range that leaves out the current value ends at that value.
            lower = max(lower, min(own.lower, current))
            upper = min(upper, max(own.upper, current))
            away = away or own.upper < current < aimed or aimed < current < own.lower
    value = snap_to_step(min(max(target, lower), upper), definition.step)

    position = state.position(key, zone_id)
    # A value that does not move is stored only where a bound holds it back.
    if value == current and (
        aimed == current
        or away
        or (position is not None and position.value is not None)
    ):
        return state
    if position is None:
        position = Position(None, None, None, None, time, state.version)
    position = replace(position, value=value, value_source=Source.LEARNED)
    new = _with_position(state, key, zone_id, position)
    errors = tuple(
        error
        for broken in _rejected(state, new, new, setpoint, zone_ids)
        # The range is held by the move itself; only the pairs can refuse it.
        if broken.reason is not RuleFault.OUT_OF_RANGE
        for error in _errors(state, new, new, broken)
    )
    if errors:
        return Rejection(errors)
    record = _record(state, new, key, zone_id, Source.LEARNED, time)
    return _committed(state, new, () if record is None else (record,), time)


def remove_zones(
    state: RegistryState, zone_ids: Collection[str], *, time: datetime
) -> RegistryState:
    """Return the state without the positions of zones other than zone_ids."""
    records: list[HistoryRecord] = []
    new = state
    for zone_id, positions in state.zones.items():
        if zone_id in zone_ids:
            continue
        for key in positions:
            new = _with_position(new, key, zone_id, None)
            record = _record(state, new, key, zone_id, Source.ZONE_REMOVED, time)
            if record is not None:
                records.append(record)
    return _committed(state, new, records, time)


# --- Reading the stored data -----------------------------------------------------


@dataclass(frozen=True, slots=True)
class SkippedPosition:
    """A damaged stored position; its parameter acts as if it had no own one."""

    # None: every parameter of a zone that was damaged as a whole.
    key: str | None
    # None: the home.
    zone_id: str | None
    raw: object


@dataclass(frozen=True, slots=True)
class ReadResult:
    """A state read from stored data, with what could not be read."""

    state: RegistryState
    skipped: tuple[SkippedPosition, ...] = ()
    # The data was not a registry, so the state is a new, empty one.
    rebuilt: bool = False


def _is_mapping(value: object) -> TypeIs[Mapping[object, object]]:
    return isinstance(value, Mapping)


def _is_list(value: object) -> TypeIs[list[object]]:
    return isinstance(value, list)


def _is_count(value: object, minimum: int) -> TypeGuard[int]:
    """Return whether the value is a whole number of at least the minimum."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


def _read_time(raw: object) -> datetime | None:
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _read_source(raw: object, allowed: tuple[Source, ...]) -> Source | None:
    return next((source for source in allowed if source == raw), None)


def _read_bounds(raw: object, allowed: Bounds, step: float) -> Bounds | None:
    """Return the stored range, or None when it is none of this parameter."""
    if not _is_list(raw) or len(raw) != 2:
        return None
    lower = read_number(raw[0], allowed, step)
    upper = read_number(raw[1], allowed, step)
    if isinstance(lower, NumberFault) or isinstance(upper, NumberFault):
        return None
    return Bounds(lower, upper) if lower <= upper else None


def _read_position(raw: object, definition: ParameterDefinition) -> Position | None:
    """Return the stored position, or None when any part of it is damaged."""
    if not _is_mapping(raw):
        return None
    changed_at = _read_time(raw.get("changed_at"))
    changed_version = raw.get("changed_version")
    if changed_at is None or not _is_count(changed_version, 1):
        return None

    value: float | None = None
    value_source: Source | None = None
    stored_value = raw.get("value")
    if stored_value is not None:
        number = read_number(stored_value, definition.allowed, definition.step)
        sources = _HARD_LIMIT_SOURCES if definition.learning is None else _VALUE_SOURCES
        value_source = _read_source(raw.get("value_source"), sources)
        if isinstance(number, NumberFault) or value_source is None:
            return None
        value = number

    value_range: Bounds | None = None
    range_source: Source | None = None
    stored_range = raw.get("range")
    if stored_range is not None:
        if definition.learning is None:
            return None
        value_range = _read_bounds(stored_range, definition.allowed, definition.step)
        range_source = _read_source(raw.get("range_source"), _RANGE_SOURCES)
        if value_range is None or range_source is None:
            return None

    if value is None and value_range is None:
        return None
    return Position(
        value, value_range, value_source, range_source, changed_at, changed_version
    )


def _place_name(zone_id: str | None) -> str:
    """Return how a log message names the place of a stored position."""
    # Text of the file is logged with its line breaks escaped, here and below.
    return "the home" if zone_id is None else f"zone {zone_id!r}"


def _read_positions(
    raw: Mapping[object, object],
    zone_id: str | None,
    skipped: list[SkippedPosition],
) -> dict[str, Position]:
    """Return the positions of one place; the damaged ones go to skipped."""
    positions: dict[str, Position] = {}
    for key, stored in raw.items():
        definition = _definition(key, zone_id) if isinstance(key, str) else None
        if definition is None:
            # No form has a field for it, so nothing could take it off a list.
            _LOGGER.warning(
                "Ignoring stored parameter %r of %s: the catalog has none there",
                key,
                _place_name(zone_id),
            )
            continue
        position = _read_position(stored, definition)
        if position is None:
            _LOGGER.warning(
                "Ignoring damaged parameter %s of %s: %r",
                definition.key,
                _place_name(zone_id),
                stored,
            )
            skipped.append(SkippedPosition(definition.key, zone_id, stored))
            continue
        positions[definition.key] = position
    return positions


def _read_optional_number(raw: object) -> float | None:
    """Return a number of the history; raise ValueError if it is something else.

    A whole number too large for a float raises OverflowError.
    """
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        raise ValueError
    number = float(raw)
    if not math.isfinite(number):
        raise ValueError
    return number


def _read_optional_bounds(raw: object) -> Bounds | None:
    """Return a range of the history; raise ValueError if it is something else."""
    if raw is None:
        return None
    if not _is_list(raw) or len(raw) != 2:
        raise ValueError
    lower = _read_optional_number(raw[0])
    upper = _read_optional_number(raw[1])
    if lower is None or upper is None:
        raise ValueError
    return Bounds(lower, upper)


def _read_record(raw: object) -> HistoryRecord | None:
    """Return the stored record of the history, or None when it is damaged."""
    if not _is_mapping(raw):
        return None
    version = raw.get("version")
    time = _read_time(raw.get("time"))
    key = raw.get("key")
    zone_id = raw.get("zone_id")
    source = _read_source(raw.get("source"), tuple(Source))
    if (
        not _is_count(version, 1)
        or time is None
        or not (isinstance(key, str) or (key is None and zone_id is not None))
        or not (zone_id is None or isinstance(zone_id, str))
        or source is None
    ):
        return None
    try:
        return HistoryRecord(
            version=version,
            time=time,
            key=key,
            zone_id=zone_id,
            old_value=_read_optional_number(raw.get("old_value")),
            new_value=_read_optional_number(raw.get("new_value")),
            old_range=_read_optional_bounds(raw.get("old_range")),
            new_range=_read_optional_bounds(raw.get("new_range")),
            source=source,
        )
    except ValueError, OverflowError:
        return None


def _read_history(raw: object) -> tuple[HistoryRecord, ...]:
    """Return the readable records; the damaged ones are only logged, as a number."""
    if raw is None:
        return ()
    stored = raw if _is_list(raw) else [raw]
    records = [record for item in stored if (record := _read_record(item)) is not None]
    damaged = len(stored) - len(records)
    if damaged:
        _LOGGER.warning("Ignoring %d damaged records of the parameter history", damaged)
    return tuple(records[-HISTORY_LIMIT:])


def read_state(raw: object, new_id: str) -> ReadResult:
    """Return the state of the stored data and the positions left out of it.

    Data that is no object or has no identifier, version, home or zones is rebuilt as
    a new registry with new_id. A zone that is no object is left out alone.
    """
    rebuilt = ReadResult(state=empty_state(new_id), rebuilt=True)
    if not _is_mapping(raw):
        return rebuilt
    registry_id = raw.get("registry_id")
    version = raw.get("version")
    home = raw.get("home")
    zones = raw.get("zones")
    if (
        not isinstance(registry_id, str)
        or not registry_id
        or not _is_count(version, 0)
        or not _is_mapping(home)
        or not _is_mapping(zones)
    ):
        return rebuilt

    skipped: list[SkippedPosition] = []
    zone_positions: dict[str, dict[str, Position]] = {}
    for zone_id, stored in zones.items():
        if not isinstance(zone_id, str):
            # JSON has no such key, so this is no stored registry.
            return rebuilt
        if not _is_mapping(stored):
            _LOGGER.warning("Ignoring damaged zone %r: %r", zone_id, stored)
            skipped.append(SkippedPosition(None, zone_id, stored))
            continue
        positions = _read_positions(stored, zone_id, skipped)
        if positions:
            zone_positions[zone_id] = positions
    state = RegistryState(
        registry_id=registry_id,
        version=version,
        home=_read_positions(home, None, skipped),
        zones=zone_positions,
        history=_read_history(raw.get("history")),
    )
    return ReadResult(state=state, skipped=tuple(skipped))


def record_skipped(
    state: RegistryState, skipped: Sequence[SkippedPosition], *, time: datetime
) -> RegistryState:
    """Return the state of read_state() with all it skipped as one new version.

    The skipped values changed without a write, and one version mark must not stand
    for two sets of values. The caller stores the result without the skipped
    positions, so the next reading skips nothing and makes no version again.
    """
    records = [
        HistoryRecord(
            version=state.version + 1,
            time=time,
            key=item.key,
            zone_id=item.zone_id,
            old_value=None,
            new_value=None,
            old_range=None,
            new_range=None,
            source=Source.DAMAGED,
        )
        for item in skipped
    ]
    return _committed(state, state, records, time)
