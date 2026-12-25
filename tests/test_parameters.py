"""The parameter catalog and the rules of the registry, without Home Assistant."""

from datetime import UTC, datetime

import pytest

from custom_components.predictive_regulator.parameters import (
    PARAMETERS,
    Bounds,
    NumberFault,
    ParameterGroup,
    ParameterRole,
    ParameterUnit,
    read_number,
)
from custom_components.predictive_regulator.registry import (
    FieldError,
    HistoryRecord,
    ParameterEdit,
    Part,
    Position,
    RangeEdit,
    ReachedLimit,
    ReadResult,
    RegistryState,
    Rejection,
    RuleFault,
    SkippedPosition,
    Source,
    ValueEdit,
    VersionMark,
    Violation,
    change_by_administrator,
    change_learned,
    empty_state,
    reached_limits,
    read_state,
    record_skipped,
    remove_zones,
    violations,
)

SETPOINT = 23.5
ZONES = ("z1", "z2")
START = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
LATER = datetime(2026, 12, 24, 8, 30, tzinfo=UTC)

HORIZON = "prediction_horizon"
HYSTERESIS = "base_hysteresis"
DURATION = "mass_protection_duration"
PULSE = "min_pulse"
SAFETY = "safety_limit"
TOLERANCE = "tolerance"
VETO = "veto_threshold"
LEAD = "base_lead"


def _new() -> RegistryState:
    return empty_state("registry-1")


def _write(
    state: RegistryState,
    *edits: ParameterEdit,
    zone: str | None = None,
    time: datetime = START,
    setpoint: float = SETPOINT,
    source: Source = Source.ADMINISTRATOR,
) -> RegistryState | Rejection:
    return change_by_administrator(
        state,
        edits,
        zone_id=zone,
        setpoint=setpoint,
        zone_ids=ZONES,
        time=time,
        source=source,
    )


def _saved(
    state: RegistryState,
    *edits: ParameterEdit,
    zone: str | None = None,
    time: datetime = START,
) -> RegistryState:
    result = _write(state, *edits, zone=zone, time=time)
    assert isinstance(result, RegistryState), result
    return result


def _refused(
    state: RegistryState, *edits: ParameterEdit, zone: str | None = None
) -> tuple[FieldError, ...]:
    result = _write(state, *edits, zone=zone)
    assert isinstance(result, Rejection), result
    return result.errors


def _learn(
    state: RegistryState, key: str, target: object, zone: str | None = None
) -> RegistryState | Rejection:
    return change_learned(
        state,
        key,
        target,
        zone_id=zone,
        setpoint=SETPOINT,
        zone_ids=ZONES,
        time=LATER,
    )


def _learned(
    state: RegistryState, key: str, target: object, zone: str | None = None
) -> RegistryState:
    result = _learn(state, key, target, zone)
    assert isinstance(result, RegistryState), result
    return result


def _learning_refused(
    state: RegistryState, key: str, target: object, zone: str | None = None
) -> tuple[FieldError, ...]:
    result = _learn(state, key, target, zone)
    assert isinstance(result, Rejection), result
    return result.errors


def _position(
    value: float | None = None,
    bounds: tuple[float, float] | None = None,
    source: str = "administrator",
) -> dict[str, object]:
    """Return a position in the stored form."""
    return {
        "value": value,
        "range": None if bounds is None else list(bounds),
        "value_source": None if value is None else source,
        "range_source": None if bounds is None else "administrator",
        "changed_at": START.isoformat(),
        "changed_version": 1,
    }


def _stored(
    home: dict[str, object] | None = None, zones: dict[str, object] | None = None
) -> dict[str, object]:
    return {
        "registry_id": "registry-1",
        "version": 1,
        "home": home or {},
        "zones": zones or {},
        "history": [],
    }


def _loaded(
    home: dict[str, object] | None = None, zones: dict[str, object] | None = None
) -> RegistryState:
    """Return a state read from stored data with no damaged position."""
    result = read_state(_stored(home, zones), "unused")
    assert result.skipped == ()
    assert result.rebuilt is False
    return result.state


# --- The catalog -----------------------------------------------------------------

M = ParameterUnit.MINUTES
C = ParameterUnit.CELSIUS
HARD = ParameterRole.HARD_LIMIT
HYBRID = ParameterRole.HYBRID
LEARNED = ParameterRole.LEARNED

# key: group, role, unit, default, step of the field. The values of the plan.
_TABLE: dict[str, tuple[ParameterGroup, ParameterRole, ParameterUnit, float, float]] = {
    "tolerance": (ParameterGroup.COMFORT, HARD, C, 0.5, 0.1),
    "offset_lower": (ParameterGroup.COMFORT, HARD, C, -1.0, 0.1),
    "offset_upper": (ParameterGroup.COMFORT, HARD, C, 1.0, 0.1),
    "humidity_weight": (
        ParameterGroup.COMFORT,
        HYBRID,
        ParameterUnit.CELSIUS_PER_POINT,
        0.03,
        0.01,
    ),
    "humidity_reference": (
        ParameterGroup.COMFORT,
        HARD,
        ParameterUnit.PERCENT,
        45.0,
        1.0,
    ),
    "floor_weight": (
        ParameterGroup.COMFORT,
        HYBRID,
        ParameterUnit.FRACTION,
        0.15,
        0.05,
    ),
    "base_hysteresis": (ParameterGroup.BASE, HYBRID, C, 0.15, 0.05),
    "base_lead": (ParameterGroup.BASE, HYBRID, M, 20.0, 1.0),
    "cycle_interval": (ParameterGroup.BASE, HARD, M, 5.0, 1.0),
    "safety_limit": (ParameterGroup.VALVE, HARD, C, 26.5, 0.1),
    "min_open_time": (ParameterGroup.VALVE, HARD, M, 20.0, 1.0),
    "min_close_time": (ParameterGroup.VALVE, HARD, M, 20.0, 1.0),
    "valve_changes_per_hour": (
        ParameterGroup.VALVE,
        HARD,
        ParameterUnit.PER_HOUR,
        2.0,
        1.0,
    ),
    "valve_delay": (ParameterGroup.VALVE, HARD, M, 5.0, 1.0),
    "min_pulse": (ParameterGroup.VALVE, HARD, M, 20.0, 1.0),
    "mass_protection_interval": (
        ParameterGroup.MASS_PROTECTION,
        HYBRID,
        ParameterUnit.HOURS,
        3.0,
        0.5,
    ),
    "mass_protection_duration": (ParameterGroup.MASS_PROTECTION, HYBRID, M, 20.0, 1.0),
    "heating_time": (ParameterGroup.MODEL, HYBRID, M, 20.0, 1.0),
    "cooling_time": (ParameterGroup.MODEL, HYBRID, M, 60.0, 1.0),
    "prediction_horizon": (ParameterGroup.MODEL, LEARNED, M, 75.0, 1.0),
    "veto_threshold": (ParameterGroup.MODEL, HYBRID, C, 0.0, 0.1),
    "silence_limit": (ParameterGroup.INPUT_SOURCES, HARD, M, 120.0, 5.0),
    "floor_quality_threshold": (
        ParameterGroup.INPUT_SOURCES,
        HARD,
        ParameterUnit.FRACTION,
        0.0,
        0.05,
    ),
    "water_quality_threshold": (
        ParameterGroup.INPUT_SOURCES,
        HARD,
        ParameterUnit.FRACTION,
        0.0,
        0.05,
    ),
    "outdoor_quality_threshold": (
        ParameterGroup.INPUT_SOURCES,
        HARD,
        ParameterUnit.FRACTION,
        0.0,
        0.05,
    ),
    "solar_quality_threshold": (
        ParameterGroup.INPUT_SOURCES,
        HARD,
        ParameterUnit.FRACTION,
        0.0,
        0.05,
    ),
}

# The values an administrator may choose for a hard limit.
_HARD_ALLOWED: dict[str, tuple[float, float]] = {
    "tolerance": (0.1, 1.0),
    "offset_lower": (-1.5, 0.0),
    "offset_upper": (0.0, 1.5),
    "humidity_reference": (30.0, 60.0),
    "cycle_interval": (1.0, 15.0),
    "safety_limit": (20.0, 30.0),
    "min_open_time": (5.0, 60.0),
    "min_close_time": (5.0, 60.0),
    "valve_changes_per_hour": (1.0, 6.0),
    "valve_delay": (0.0, 15.0),
    "min_pulse": (5.0, 60.0),
    "silence_limit": (15.0, 2880.0),
    "floor_quality_threshold": (0.0, 1.0),
    "water_quality_threshold": (0.0, 1.0),
    "outdoor_quality_threshold": (0.0, 1.0),
    "solar_quality_threshold": (0.0, 1.0),
}

# Default range, largest step and outermost limits of the other parameters.
_ADAPTIVE: dict[str, tuple[tuple[float, float], float, tuple[float, float]]] = {
    "heating_time": ((15, 30), 5, (5, 120)),
    "cooling_time": ((30, 90), 5, (10, 240)),
    "prediction_horizon": ((60, 90), 5, (30, 180)),
    "base_hysteresis": ((0.05, 0.4), 0.05, (0.05, 1.0)),
    "base_lead": ((0, 90), 15, (0, 180)),
    "humidity_weight": ((0, 0.06), 0.01, (0, 0.1)),
    "floor_weight": ((0, 0.5), 0.05, (0, 0.8)),
    "mass_protection_interval": ((1.5, 6), 0.5, (0.5, 24)),
    "mass_protection_duration": ((20, 30), 5, (5, 60)),
    "veto_threshold": ((0, 0.5), 0.1, (0, 1.0)),
}


def test_catalog_has_exactly_the_parameters_of_the_table() -> None:
    """Each of the 26 parameters has the group, role, unit, default and step."""
    catalog = {
        key: (item.group, item.role, item.unit, item.default, item.step)
        for key, item in PARAMETERS.items()
    }

    assert len(PARAMETERS) == 26
    assert catalog == _TABLE


def test_catalog_limits_and_ranges_match_the_table() -> None:
    """Hard limits have an interval; the others a range, a step and outer limits."""
    hard = {
        key: (item.allowed.lower, item.allowed.upper)
        for key, item in PARAMETERS.items()
        if item.learning is None
    }
    adaptive = {
        key: (
            (learning.default_range.lower, learning.default_range.upper),
            learning.max_step,
            (item.allowed.lower, item.allowed.upper),
        )
        for key, item in PARAMETERS.items()
        if (learning := item.learning) is not None
    }

    assert hard == _HARD_ALLOWED
    assert adaptive == _ADAPTIVE
    assert {key for key, item in PARAMETERS.items() if item.role is HARD} == set(hard)


def test_cycle_interval_and_input_source_rules_have_no_value_per_zone() -> None:
    """One cycle and one set of rules of the sources for the home; the rest per zone."""
    home_only = [key for key, item in PARAMETERS.items() if item.home_only]

    assert home_only == [
        "cycle_interval",
        "silence_limit",
        "floor_quality_threshold",
        "water_quality_threshold",
        "outdoor_quality_threshold",
        "solar_quality_threshold",
    ]


@pytest.mark.parametrize("minutes", [15.0, 30.0, 2880.0])
def test_silence_limit_from_15_minutes_to_48_hours_is_saved(minutes: float) -> None:
    """Both ends of the range are allowed."""
    state = _saved(_new(), ValueEdit("silence_limit", minutes))

    assert state.value("silence_limit") == minutes


@pytest.mark.parametrize(
    ("minutes", "fault"),
    [
        (10.0, NumberFault.OUT_OF_BOUNDS),
        (2885.0, NumberFault.OUT_OF_BOUNDS),
        (17.0, NumberFault.NOT_ON_STEP),
    ],
)
def test_silence_limit_outside_its_range_or_step_is_refused(
    minutes: float, fault: NumberFault
) -> None:
    """A typo cannot set a limit shorter than a cycle."""
    errors = _refused(_new(), ValueEdit("silence_limit", minutes))

    assert errors == (FieldError("silence_limit", Part.VALUE, fault, None),)


def test_defaults_break_no_rule_even_at_the_highest_setpoint() -> None:
    """A new installation saves and reports nothing wrong, whatever the setpoint."""
    for item in PARAMETERS.values():
        assert read_number(item.default, item.allowed, item.step) == item.default
    assert violations(_new(), 26.0, ZONES) == ()
    assert reached_limits(_new(), ZONES) == ()


# --- Reading: zone, then home, then default --------------------------------------


def test_value_comes_from_the_zone_then_the_home_then_the_default() -> None:
    """A deviation in one zone leaves the other one with the value of the home."""
    state = _new()
    assert state.value(TOLERANCE, "z1") == 0.5

    state = _saved(state, ValueEdit(TOLERANCE, 0.6))
    state = _saved(state, ValueEdit(TOLERANCE, 0.8), zone="z1")

    assert state.value(TOLERANCE, "z1") == 0.8
    assert state.value(TOLERANCE, "z2") == 0.6
    assert state.value(TOLERANCE) == 0.6


def test_range_comes_from_the_zone_then_the_home_then_the_default() -> None:
    """The range follows the same order, on its own, apart from the value."""
    state = _saved(_new(), RangeEdit(HORIZON, 65, 85))
    state = _saved(state, RangeEdit(HORIZON, 70, 80), zone="z1")

    assert state.value_range(HORIZON, "z1") == Bounds(70, 80)
    assert state.value_range(HORIZON, "z2") == Bounds(65, 85)
    assert _new().value_range(HORIZON, "z1") == Bounds(60, 90)
    assert state.value_range(TOLERANCE, "z1") is None


def test_zone_value_equal_to_the_default_beats_the_value_of_the_home() -> None:
    """The default typed into a zone is its own value, not an empty field."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6))

    state = _saved(state, ValueEdit(TOLERANCE, 0.5), zone="z1")

    assert state.value(TOLERANCE, "z1") == 0.5


def test_zone_range_equal_to_the_default_beats_the_range_of_the_home() -> None:
    """The same for a range: the zone gets what was typed, not the home."""
    state = _saved(_new(), RangeEdit(HORIZON, 70, 80))

    state = _saved(state, RangeEdit(HORIZON, 60, 90), zone="z1")

    assert state.value_range(HORIZON, "z1") == Bounds(60, 90)


def test_zone_value_equal_to_the_home_stays_when_the_home_changes() -> None:
    """A zone keeps what it was given, the other zone follows the home."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6))
    state = _saved(state, ValueEdit(TOLERANCE, 0.6), zone="z1")

    state = _saved(state, ValueEdit(TOLERANCE, 0.7))

    assert state.value(TOLERANCE, "z1") == 0.6
    assert state.value(TOLERANCE, "z2") == 0.7


def test_zero_is_a_value_and_not_a_missing_one() -> None:
    """A lead of 0 switches it off; it must not fall back to the home or default."""
    state = _saved(_new(), ValueEdit(LEAD, 30))
    state = _saved(state, ValueEdit(LEAD, 0), zone="z1")
    assert state.value(LEAD, "z1") == 0.0

    state = _saved(state, ValueEdit(LEAD, 0))

    assert state.value(LEAD) == 0.0
    assert state.value(LEAD, "z2") == 0.0


def test_zone_saved_without_own_values_keeps_inheriting() -> None:
    """Empty fields of a zone form store nothing, so later home changes reach it."""
    state = _new()

    saved = _saved(
        state, ValueEdit(TOLERANCE, None), RangeEdit(HORIZON, None, None), zone="z1"
    )
    assert saved is state
    later = _saved(saved, ValueEdit(TOLERANCE, 0.8))

    assert later.value(TOLERANCE, "z1") == 0.8


def test_home_saved_with_defaults_stores_nothing() -> None:
    """A form of the home submitted as shown is no change and no new version."""
    state = _new()
    edits: list[ParameterEdit] = []
    for item in PARAMETERS.values():
        edits.append(ValueEdit(item.key, item.default))
        if item.learning is not None:
            bounds = item.learning.default_range
            edits.append(RangeEdit(item.key, bounds.lower, bounds.upper))

    saved = _saved(state, *edits)

    assert saved is state


def test_home_value_back_at_the_default_is_removed() -> None:
    """Only deviations are stored, so a new catalog default reaches the home."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6))

    state = _saved(state, ValueEdit(TOLERANCE, 0.5))

    assert state.home == {}
    assert state.value(TOLERANCE) == 0.5


def test_default_typed_over_an_equal_stored_value_removes_it() -> None:
    """A learned value can stand on the default; the administrator still resets it."""
    state = _loaded(home={"heating_time": _position(20, source="learned")})

    state = _saved(state, ValueEdit("heating_time", 20), time=LATER)

    assert state.home == {}
    assert state.version == 2
    assert state.history == (
        HistoryRecord(
            2, LATER, "heating_time", None, 20.0, None, None, None,
            Source.ADMINISTRATOR,
        ),
    )  # fmt: skip


def test_default_range_typed_over_an_equal_stored_range_removes_it() -> None:
    """For example a range that a new version of the catalog made the default."""
    state = _loaded(home={HORIZON: _position(bounds=(60, 90))})

    state = _saved(state, RangeEdit(HORIZON, 60, 90))

    assert state.home == {}


def test_home_value_at_the_default_keeps_the_own_range() -> None:
    """The position stays for its range and holds no value."""
    state = _saved(_new(), ValueEdit(HORIZON, 80), RangeEdit(HORIZON, 70, 90))

    state = _saved(state, ValueEdit(HORIZON, 75))

    assert state.home == {
        HORIZON: Position(
            None, Bounds(70, 90), None, Source.ADMINISTRATOR, START, state.version
        )
    }


def test_home_only_parameter_takes_no_value_of_a_zone() -> None:
    """The cycle interval of a zone is refused."""
    errors = _refused(_new(), ValueEdit("cycle_interval", 3), zone="z1")

    assert errors == (
        FieldError("cycle_interval", Part.VALUE, RuleFault.UNKNOWN_PARAMETER, "z1"),
    )


@pytest.mark.parametrize("key", ["no_such_parameter", ""])
def test_unknown_parameter_is_refused_not_raised(key: str) -> None:
    """A field the catalog does not know never reaches the state."""
    errors = _refused(_new(), ValueEdit(key, 1))

    assert errors == (FieldError(key, Part.VALUE, RuleFault.UNKNOWN_PARAMETER, None),)


# --- Numbers, bounds and ranges --------------------------------------------------


@pytest.mark.parametrize(
    ("key", "submitted", "stored"),
    [
        # A step other than 0.1.
        (HYSTERESIS, 0.35, 0.35),
        ("floor_weight", 0.45, 0.45),
        ("humidity_weight", 0.05, 0.05),
        ("mass_protection_interval", 1.5, 1.5),
        # 0.1 + 0.2 == 0.30000000000000004.
        (VETO, 0.1 + 0.2, 0.3),
        # Both bounds of an interval are inside it.
        (TOLERANCE, 0.1, 0.1),
        (TOLERANCE, 1.0, 1.0),
        (SAFETY, 30.0, 30.0),
        ("valve_delay", 0, 0.0),
        ("cycle_interval", 15, 15.0),
        # Noise at a bound does not put the value outside.
        (TOLERANCE, 0.7 + 0.2 + 0.1, 1.0),
        ("offset_upper", 0.5 + 1.0000000001, 1.5),
    ],
)
def test_allowed_number_is_stored_rounded_to_its_step(
    key: str, submitted: float, stored: float
) -> None:
    """A number of the parameter is saved without floating point noise."""
    state = _saved(_new(), ValueEdit(key, submitted))

    assert state.value(key) == stored


@pytest.mark.parametrize(
    ("key", "submitted", "fault"),
    [
        # 0.15 is on a step of 0.05, but this parameter has 0.1.
        (TOLERANCE, 0.15, NumberFault.NOT_ON_STEP),
        ("humidity_weight", 0.035, NumberFault.NOT_ON_STEP),
        (HYSTERESIS, 0.17, NumberFault.NOT_ON_STEP),
        ("mass_protection_interval", 1.7, NumberFault.NOT_ON_STEP),
        (PULSE, 20.5, NumberFault.NOT_ON_STEP),
        # One step past each end.
        (TOLERANCE, 0.0, NumberFault.OUT_OF_BOUNDS),
        (TOLERANCE, 1.1, NumberFault.OUT_OF_BOUNDS),
        (SAFETY, 19.9, NumberFault.OUT_OF_BOUNDS),
        (SAFETY, 30.1, NumberFault.OUT_OF_BOUNDS),
        ("offset_lower", 0.1, NumberFault.OUT_OF_BOUNDS),
        ("offset_upper", -0.1, NumberFault.OUT_OF_BOUNDS),
        ("cycle_interval", 16, NumberFault.OUT_OF_BOUNDS),
        ("cycle_interval", 0, NumberFault.OUT_OF_BOUNDS),
        # Outside the outermost limits of a learned parameter.
        (HORIZON, 181, NumberFault.OUT_OF_BOUNDS),
        pytest.param(
            PULSE, 10**400, NumberFault.OUT_OF_BOUNDS, id="too large for a float"
        ),
        (PULSE, float("nan"), NumberFault.NOT_A_NUMBER),
        (PULSE, float("inf"), NumberFault.NOT_A_NUMBER),
        # True is 1 in Python, inside this interval.
        ("valve_changes_per_hour", True, NumberFault.NOT_A_NUMBER),
        (PULSE, "20", NumberFault.NOT_A_NUMBER),
        (PULSE, [20], NumberFault.NOT_A_NUMBER),
    ],
)
def test_value_that_is_no_number_of_its_parameter_is_refused(
    key: str, submitted: object, fault: NumberFault
) -> None:
    """The error names the field and why, and nothing is saved."""
    errors = _refused(_new(), ValueEdit(key, submitted))

    assert errors == (FieldError(key, Part.VALUE, fault, None),)


@pytest.mark.parametrize(
    ("lower", "upper", "errors"),
    [
        (85, 70, [(Part.UPPER, RuleFault.REVERSED_RANGE, 85.0)]),
        (70, None, [(Part.UPPER, RuleFault.INCOMPLETE_RANGE, None)]),
        (None, 90, [(Part.LOWER, RuleFault.INCOMPLETE_RANGE, None)]),
        (float("nan"), 90, [(Part.LOWER, NumberFault.NOT_A_NUMBER, None)]),
        (70.5, True, [
            (Part.LOWER, NumberFault.NOT_ON_STEP, None),
            (Part.UPPER, NumberFault.NOT_A_NUMBER, None),
        ]),
    ],
)  # fmt: skip
def test_range_that_is_none_is_refused(
    lower: object,
    upper: object,
    errors: list[tuple[Part, NumberFault | RuleFault, float | None]],
) -> None:
    """Both bounds are numbers of the parameter and the lower one is not higher."""
    found = _refused(_new(), RangeEdit(HORIZON, lower, upper))

    assert found == tuple(
        FieldError(HORIZON, part, reason, None, limit) for part, reason, limit in errors
    )


def test_hard_limit_takes_no_range() -> None:
    """Only a learned or hybrid parameter has a range."""
    errors = _refused(_new(), RangeEdit(TOLERANCE, 0.2, 0.8))

    assert errors == (FieldError(TOLERANCE, Part.LOWER, RuleFault.NO_RANGE, None),)


def test_range_of_one_point_holds_its_value() -> None:
    """Equal bounds are a range; the value must be that point."""
    state = _saved(_new(), RangeEdit(HORIZON, 75, 75))

    assert state.value_range(HORIZON) == Bounds(75, 75)


@pytest.mark.parametrize(
    ("value", "limit"), [(91, 90.0), (59, 60.0)], ids=["above", "below"]
)
def test_value_outside_the_range_is_refused(value: int, limit: float) -> None:
    """A learned parameter is held by its range, not only by the outer limits."""
    errors = _refused(_new(), ValueEdit(HORIZON, value))

    assert errors == (
        FieldError(HORIZON, Part.VALUE, RuleFault.OUT_OF_RANGE, None, limit),
    )


def test_value_and_the_range_that_admits_it_are_saved_in_one_write() -> None:
    """The fields of one write are checked together, not one after another."""
    state = _saved(_new(), ValueEdit(HORIZON, 120), RangeEdit(HORIZON, 100, 130))

    assert state.value(HORIZON) == 120.0
    assert state.value_range(HORIZON) == Bounds(100, 130)


def test_every_bad_field_is_reported_and_none_is_saved() -> None:
    """One bad field refuses the whole write, also its good fields."""
    state = _new()

    errors = _refused(
        state,
        ValueEdit(TOLERANCE, 0.6),
        ValueEdit(PULSE, 61),
        ValueEdit("valve_delay", 0.5),
    )

    assert errors == (
        FieldError(PULSE, Part.VALUE, NumberFault.OUT_OF_BOUNDS, None),
        FieldError("valve_delay", Part.VALUE, NumberFault.NOT_ON_STEP, None),
    )


def test_zone_range_that_leaves_out_the_value_of_the_home_is_refused() -> None:
    """The zone reads 75 from the home, so a range from 80 does not fit it."""
    errors = _refused(_new(), RangeEdit(HORIZON, 80, 90), zone="z1")

    assert errors == (
        FieldError(HORIZON, Part.LOWER, RuleFault.OUT_OF_RANGE, "z1", 75.0),
    )


def test_home_value_outside_the_range_of_a_zone_names_the_zone() -> None:
    """A zone with its own range holds back the value it reads from the home."""
    state = _saved(_new(), RangeEdit(HORIZON, 70, 80), zone="z2")

    errors = _refused(state, ValueEdit(HORIZON, 85))

    assert errors == (
        FieldError(HORIZON, Part.VALUE, RuleFault.OUT_OF_RANGE, "z2", 80.0),
    )


def test_home_range_that_leaves_out_the_value_of_a_zone_names_the_zone() -> None:
    """A value of the administrator in a zone is never moved."""
    state = _saved(_new(), ValueEdit(HORIZON, 88), zone="z1")

    errors = _refused(state, RangeEdit(HORIZON, 60, 80))

    assert errors == (
        FieldError(HORIZON, Part.UPPER, RuleFault.OUT_OF_RANGE, "z1", 88.0),
    )


def test_damaged_home_value_leaves_two_zones_that_block_nothing_else() -> None:
    """Zones already outside their ranges are listed, and each can be repaired."""
    damaged = _stored(
        home={HORIZON: {"value": "lots"}},
        zones={
            "z1": {HORIZON: _position(bounds=(80, 90))},
            "z2": {HORIZON: _position(bounds=(85, 90))},
        },
    )
    state = read_state(damaged, "unused").state
    assert violations(state, SETPOINT, ZONES) == (
        Violation(RuleFault.OUT_OF_RANGE, HORIZON, "z1", 75.0, 80.0),
        Violation(RuleFault.OUT_OF_RANGE, HORIZON, "z2", 75.0, 85.0),
    )

    state = _saved(state, ValueEdit(TOLERANCE, 0.6))
    state = _saved(state, RangeEdit(HORIZON, 70, 80), zone="z1")

    assert violations(state, SETPOINT, ZONES) == (
        Violation(RuleFault.OUT_OF_RANGE, HORIZON, "z2", 75.0, 85.0),
    )
    # A home value that still does not fit the other zone changes what it reads.
    errors = _refused(state, ValueEdit(HORIZON, 80))
    assert [(error.zone_id, error.limit) for error in errors] == [("z2", 85.0)]


def test_home_value_outside_its_own_range_is_listed_for_the_home_only() -> None:
    """For example after a changed default; zones that only inherit add nothing."""
    state = _loaded(home={HORIZON: _position(bounds=(80, 90))})

    assert violations(state, SETPOINT, ZONES) == (
        Violation(RuleFault.OUT_OF_RANGE, HORIZON, None, 75.0, 80.0),
    )
    assert _saved(state, ValueEdit(TOLERANCE, 0.6)).value(TOLERANCE) == 0.6


@pytest.mark.parametrize(
    ("home", "zone", "place", "bounds", "error"),
    [
        pytest.param(
            _position(bounds=(85, 90)), None, None, (80, 90),
            (Part.LOWER, None, 75.0), id="range of the home",
        ),
        pytest.param(
            None, _position(bounds=(85, 90)), "z1", (80, 90),
            (Part.LOWER, "z1", 75.0), id="range of the zone",
        ),
        pytest.param(
            None, _position(95), None, (60, 92),
            (Part.UPPER, "z1", 95.0), id="range the zone reads from the home",
        ),
        pytest.param(
            _position(bounds=(85, 90)), None, "z1", (85, 90),
            (Part.LOWER, "z1", 75.0), id="zone types the range of the home",
        ),
    ],
)  # fmt: skip
def test_new_range_that_still_leaves_out_the_value_is_refused(
    home: dict[str, object] | None,
    zone: dict[str, object] | None,
    place: str | None,
    bounds: tuple[float, float],
    error: tuple[Part, str | None, float],
) -> None:
    """The value was outside before; whoever changes the range must let it in."""
    state = _loaded(
        home=None if home is None else {HORIZON: home},
        zones=None if zone is None else {"z1": {HORIZON: zone}},
    )

    errors = _refused(state, RangeEdit(HORIZON, *bounds), zone=place)

    part, zone_id, limit = error
    assert errors == (
        FieldError(HORIZON, part, RuleFault.OUT_OF_RANGE, zone_id, limit),
    )


# --- Outermost limits of a range -------------------------------------------------


@pytest.mark.parametrize("key", list(_ADAPTIVE))
def test_range_reaches_the_outermost_limits_and_not_a_step_past(key: str) -> None:
    """A typing error cannot open a range wider than the catalog allows."""
    lower, upper = _ADAPTIVE[key][2]
    step = _TABLE[key][4]

    state = _saved(_new(), RangeEdit(key, lower, upper))
    assert state.value_range(key) == Bounds(lower, upper)

    for bounds, part in (
        ((lower - step, upper), Part.LOWER),
        ((lower, upper + step), Part.UPPER),
    ):
        errors = _refused(_new(), RangeEdit(key, *bounds))
        assert errors == (FieldError(key, part, NumberFault.OUT_OF_BOUNDS, None),)


def test_zone_range_may_be_wider_than_the_range_of_the_home() -> None:
    """Only the outermost limits bound the range of a zone."""
    state = _saved(_new(), RangeEdit(HORIZON, 70, 80))

    state = _saved(state, RangeEdit(HORIZON, 40, 150), zone="z1")

    assert state.value_range(HORIZON, "z1") == Bounds(40, 150)


# --- Learned writes --------------------------------------------------------------


@pytest.mark.parametrize(
    ("target", "value"),
    [
        # Exactly the largest step, and one step of the field more.
        (80, 80.0),
        (81, 80.0),
        (70, 70.0),
        (69, 70.0),
        # Off the step: rounded to it.
        (77.4, 77.0),
        pytest.param(10**400, 80.0, id="too large for a float"),
    ],
)
def test_learned_value_moves_at_most_the_largest_step(
    target: float, value: float
) -> None:
    """From 75 with a largest step of 5."""
    state = _learned(_new(), HORIZON, target)

    assert state.value(HORIZON) == value
    assert state.value_source(HORIZON) is Source.LEARNED


def test_learned_value_stops_at_the_range() -> None:
    """From 88 the range ends before the step does."""
    state = _saved(_new(), ValueEdit(HORIZON, 88))

    state = _learned(state, HORIZON, 95)

    assert state.value(HORIZON) == 90.0


def test_learned_steps_reach_a_bound_without_floating_point_noise() -> None:
    """Steps of 0.05 from 0.15 reach exactly the lower bound 0.05."""
    state = _new()
    for _ in range(3):
        state = _learned(state, HYSTERESIS, 0)

    assert state.value(HYSTERESIS) == 0.05
    assert reached_limits(state, ZONES) == (
        ReachedLimit(HYSTERESIS, None, 0.05, Part.LOWER),
    )


def test_learned_value_of_a_zone_starts_from_the_inherited_one() -> None:
    """The zone without its own value steps from the 65 of the home."""
    state = _saved(_new(), ValueEdit(HORIZON, 65))

    state = _learned(state, HORIZON, 90, zone="z1")

    assert state.value(HORIZON, "z1") == 70.0
    assert state.value(HORIZON) == 65.0
    assert state.value_source(HORIZON, "z1") is Source.LEARNED
    assert state.value_source(HORIZON) is Source.ADMINISTRATOR


def test_administrator_is_not_held_by_the_largest_step() -> None:
    """One write moves across the whole range."""
    state = _saved(_new(), ValueEdit(HORIZON, 60))

    state = _saved(state, ValueEdit(HORIZON, 90))

    assert state.value(HORIZON) == 90.0


def test_learned_value_equal_to_the_default_stays_stored_as_learned() -> None:
    """Its source is kept: only the administrator removes a value by the default."""
    state = _saved(_new(), ValueEdit("heating_time", 25))

    state = _learned(state, "heating_time", 20)

    assert state.value("heating_time") == 20.0
    assert state.value_source("heating_time") is Source.LEARNED


def test_learned_write_that_moves_nothing_changes_nothing() -> None:
    """No new version, and a zone is not detached from the home."""
    state = _new()

    assert _learned(state, HORIZON, 75) is state
    assert _learned(state, HORIZON, 75, zone="z1") is state


@pytest.mark.parametrize(
    ("key", "target", "zone", "reason"),
    [
        (TOLERANCE, 0.6, None, RuleFault.HARD_LIMIT),
        ("cycle_interval", 6, "z1", RuleFault.UNKNOWN_PARAMETER),
        ("no_such_parameter", 6, None, RuleFault.UNKNOWN_PARAMETER),
        (HORIZON, 80, "gone", RuleFault.UNKNOWN_ZONE),
        (HORIZON, float("nan"), None, NumberFault.NOT_A_NUMBER),
        (HORIZON, float("inf"), None, NumberFault.NOT_A_NUMBER),
        (HORIZON, True, None, NumberFault.NOT_A_NUMBER),
        (HORIZON, "80", None, NumberFault.NOT_A_NUMBER),
    ],
)
def test_learned_write_is_refused(
    key: str, target: object, zone: str | None, reason: NumberFault | RuleFault
) -> None:
    """A hard limit, an unknown place and a target that is no number."""
    errors = _learning_refused(_new(), key, target, zone)

    assert errors == (FieldError(key, Part.VALUE, reason, zone),)


def test_learned_home_value_stays_in_the_own_range_of_a_zone_that_reads_it() -> None:
    """The range of z1 stops the home at 78, and that limit of z1 is reported."""
    state = _saved(_new(), RangeEdit(HORIZON, 75, 78), zone="z1")
    # z2 has its own value, so its range says nothing about the home.
    state = _saved(state, ValueEdit(HORIZON, 76), RangeEdit(HORIZON, 75, 77), zone="z2")

    state = _learned(state, HORIZON, 80)

    assert state.value(HORIZON) == 78.0
    assert reached_limits(state, ZONES) == (
        ReachedLimit(HORIZON, "z1", 78.0, Part.UPPER),
    )


def test_learned_home_value_stops_at_the_lower_bound_of_a_zone_too() -> None:
    """The largest step would reach 70, the range of z1 ends at 72."""
    state = _saved(_new(), RangeEdit(HORIZON, 72, 78), zone="z1")

    state = _learned(state, HORIZON, 60)

    assert state.value(HORIZON) == 72.0
    assert reached_limits(state, ZONES) == (
        ReachedLimit(HORIZON, "z1", 72.0, Part.LOWER),
    )


def test_learned_value_of_a_zone_is_not_held_by_the_range_of_another_zone() -> None:
    """Only the home is read by other places."""
    state = _saved(_new(), RangeEdit(HORIZON, 75, 78), zone="z2")

    state = _learned(state, HORIZON, 80, zone="z1")

    assert state.value(HORIZON, "z1") == 80.0


@pytest.mark.parametrize(
    ("bounds", "target", "value"),
    [
        # The home has 75, below the range of z1 and then above it.
        pytest.param((85, 90), 70, 75.0, id="below, away"),
        pytest.param((85, 90), 90, 80.0, id="below, closer"),
        pytest.param((60, 65), 80, 75.0, id="above, away"),
        pytest.param((60, 65), 60, 70.0, id="above, closer"),
        # The largest step would jump over the whole range.
        pytest.param((77, 78), 90, 78.0, id="below, over the range"),
        pytest.param((72, 73), 60, 72.0, id="above, over the range"),
    ],
)
def test_learned_home_value_only_moves_toward_the_range_of_a_zone_it_is_outside_of(
    bounds: tuple[float, float], target: float, value: float
) -> None:
    """z1 is outside its range already, for example after damaged data."""
    state = _loaded(zones={"z1": {HORIZON: _position(bounds=bounds)}})

    state = _learned(state, HORIZON, target)

    assert state.value(HORIZON) == value


def test_zones_with_ranges_on_both_sides_stop_learning_of_the_home() -> None:
    """Every move would take the home away from one of them."""
    state = _loaded(
        zones={
            "z1": {HORIZON: _position(bounds=(85, 90))},
            "z2": {HORIZON: _position(bounds=(60, 65))},
        }
    )

    assert _learned(state, HORIZON, 90) is state
    assert _learned(state, HORIZON, 60) is state


@pytest.mark.parametrize(
    ("bounds", "limit"),
    [((85, 90), 85.0), ((60, 70), 70.0)],
    ids=["below", "above"],
)
def test_learned_value_outside_its_range_waits_for_the_administrator(
    bounds: tuple[float, float], limit: float
) -> None:
    """Also toward the range; the error has the bound the value is past."""
    state = _loaded(home={HORIZON: _position(bounds=bounds)})

    errors = _learning_refused(state, HORIZON, limit)

    assert errors == (
        FieldError(HORIZON, Part.VALUE, RuleFault.OUT_OF_RANGE, None, limit),
    )


def test_learned_value_that_breaks_a_pair_is_refused() -> None:
    """The protection of the mass cannot become shorter than the pulse."""
    state = _saved(_new(), RangeEdit(DURATION, 10, 30))

    errors = _learning_refused(state, DURATION, 15)

    assert errors == (
        FieldError(DURATION, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, None, 20.0),
    )


def test_learned_veto_above_the_tolerance_of_a_zone_is_refused() -> None:
    """The pair is checked with the values of the zone."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.1), zone="z1")
    state = _saved(state, ValueEdit(VETO, 0.1), zone="z1")

    errors = _learning_refused(state, VETO, 0.2, zone="z1")

    assert errors == (
        FieldError(VETO, Part.VALUE, RuleFault.VETO_ABOVE_TOLERANCE, "z1", 0.1),
    )


def test_learned_home_value_that_breaks_a_pair_only_in_a_zone_is_refused() -> None:
    """The home allows a veto of 0.2, the tolerance of the zone does not."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.1), zone="z1")
    state = _learned(state, VETO, 0.1)

    errors = _learning_refused(state, VETO, 0.2)

    assert errors == (
        FieldError(VETO, Part.VALUE, RuleFault.VETO_ABOVE_TOLERANCE, "z1", 0.1),
    )


# --- A learned write that cannot leave a bound -----------------------------------


@pytest.mark.parametrize(
    ("key", "target", "value"),
    [
        pytest.param(DURATION, 10, 20.0, id="mass protection duration"),
        # No lower value is allowed, so the target is past the parameter too.
        pytest.param(VETO, -1, 0.0, id="veto threshold"),
    ],
)
def test_learning_past_the_bound_a_default_stands_on_stores_it_as_learned(
    key: str, target: float, value: float
) -> None:
    """One version, and the bound is reported although nothing moved."""
    state = _learned(_new(), key, target)

    assert state.value(key) == value
    assert state.value_source(key) is Source.LEARNED
    assert state.version == 1
    assert state.history == (
        HistoryRecord(1, LATER, key, None, None, value, None, None, Source.LEARNED),
    )
    assert reached_limits(state, ZONES) == (ReachedLimit(key, None, value, Part.LOWER),)


def test_learning_past_an_upper_bound_stores_the_value_too() -> None:
    """The administrator ends the range of the home at the default."""
    state = _saved(_new(), RangeEdit(DURATION, 15, 20))

    state = _learned(state, DURATION, 30)

    assert state.position(DURATION, None) == Position(
        20.0, Bounds(15, 20), Source.LEARNED, Source.ADMINISTRATOR, LATER, 2
    )
    assert reached_limits(state, ZONES) == (
        ReachedLimit(DURATION, None, 20.0, Part.UPPER),
    )


def test_second_learning_past_the_same_bound_changes_nothing() -> None:
    """The value is stored already."""
    state = _learned(_new(), DURATION, 10)

    assert _learned(state, DURATION, 10) is state


@pytest.mark.parametrize("target", [20, 19.6])
def test_target_that_is_the_bound_after_rounding_stores_nothing(target: float) -> None:
    """Neither in the home nor in a zone, which goes on reading the home."""
    state = _new()

    assert _learned(state, DURATION, target) is state
    assert _learned(state, DURATION, target, zone="z1") is state


@pytest.mark.parametrize(
    ("bounds", "target"),
    [
        pytest.param((20, 30), 19.4, id="rounds past the lower bound"),
        pytest.param((20, 30), -(10**400), id="too low for a float"),
        pytest.param((15, 20), 10**400, id="too high for a float"),
    ],
)
def test_target_past_the_bound_stores_the_value(
    bounds: tuple[float, float], target: float
) -> None:
    """Also a whole number that no float holds, without raising."""
    state = _loaded(home={DURATION: _position(bounds=bounds)})

    state = _learned(state, DURATION, target)

    assert state.value(DURATION) == 20.0
    assert state.value_source(DURATION) is Source.LEARNED


@pytest.mark.parametrize(
    ("bounds", "target", "part"),
    [
        pytest.param((70, 75), 80, Part.UPPER, id="upper"),
        pytest.param((75, 80), 60, Part.LOWER, id="lower"),
    ],
)
def test_home_value_held_from_the_start_by_a_zone_is_reported_for_the_zone(
    bounds: tuple[float, float], target: float, part: Part
) -> None:
    """The home is short of its own bound, so the zone says why it stays."""
    state = _saved(_new(), RangeEdit(HORIZON, *bounds), zone="z1")

    state = _learned(state, HORIZON, target)

    assert state.value(HORIZON) == 75.0
    assert state.value_source(HORIZON) is Source.LEARNED
    assert reached_limits(state, ZONES) == (ReachedLimit(HORIZON, "z1", 75.0, part),)


@pytest.mark.parametrize(
    ("home", "zone", "target"),
    [
        # The home has 20, the lower end of its default range.
        pytest.param(None, (25, 30), 10, id="below the zone, learning down"),
        # Here 20 is the upper end of the range of the home.
        pytest.param((15, 20), (10, 15), 30, id="above the zone, learning up"),
    ],
)
def test_learning_away_from_the_range_of_a_zone_stores_nothing(
    home: tuple[float, float] | None, zone: tuple[float, float], target: float
) -> None:
    """The home is outside the range of z1, so it may only move toward it."""
    state = _loaded(
        home={} if home is None else {DURATION: _position(bounds=home)},
        zones={"z1": {DURATION: _position(bounds=zone)}},
    )

    assert _learned(state, DURATION, target) is state


def test_home_bound_is_reported_although_a_zone_wants_the_value_past_it() -> None:
    """z1 lies above the home, whose own range ends at the value."""
    state = _loaded(
        home={DURATION: _position(bounds=(15, 20))},
        zones={"z1": {DURATION: _position(bounds=(25, 30))}},
    )

    state = _learned(state, DURATION, 30)

    assert reached_limits(state, ZONES) == (
        ReachedLimit(DURATION, None, 20.0, Part.UPPER),
    )


def test_value_the_administrator_put_on_a_bound_stays_theirs() -> None:
    """A value of the home other than the default, and one of a zone."""
    state = _saved(_new(), ValueEdit(DURATION, 30))
    state = _saved(state, ValueEdit(DURATION, 20), zone="z1")

    assert _learned(state, DURATION, 40) is state
    assert _learned(state, DURATION, 10, zone="z1") is state


def test_learning_past_a_bound_is_refused_where_the_home_contradicts_itself() -> None:
    """The protection of the mass is shorter than the pulse already."""
    state = _loaded(home={PULSE: _position(25)})

    errors = _learning_refused(state, DURATION, 10)

    assert errors == (
        FieldError(DURATION, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, None, 25.0),
    )


def test_contradiction_of_a_zone_does_not_keep_the_home_from_storing() -> None:
    """Only the zone has the long pulse."""
    state = _loaded(zones={"z1": {PULSE: _position(25)}})

    state = _learned(state, DURATION, 10)

    assert state.value_source(DURATION) is Source.LEARNED
    assert state.version == 2


@pytest.mark.parametrize(
    ("home", "zones"),
    [
        pytest.param({}, {"z1": {PULSE: _position(25)}}, id="own"),
        pytest.param({PULSE: _position(25)}, {}, id="inherited"),
    ],
)
def test_zone_that_contradicts_itself_gets_no_value_of_its_own(
    home: dict[str, object], zones: dict[str, object]
) -> None:
    """The learned write is refused, as one that moves the value would be."""
    state = _loaded(home=home, zones=zones)

    errors = _learning_refused(state, DURATION, 10, zone="z1")

    assert errors == (
        FieldError(DURATION, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, "z1", 25.0),
    )


def test_learning_back_into_the_range_ends_the_report() -> None:
    """The stored value moves like any other."""
    state = _learned(_new(), DURATION, 10)

    state = _learned(state, DURATION, 30)

    assert state.value(DURATION) == 25.0
    assert reached_limits(state, ZONES) == ()


@pytest.mark.parametrize(
    ("home", "target", "value", "part"),
    [
        pytest.param({}, 10, 20.0, Part.LOWER, id="default"),
        pytest.param(
            {DURATION: _position(30)}, 40, 30.0, Part.UPPER, id="typed in the home"
        ),
        pytest.param(
            {DURATION: _position(30, source="learned")},
            40,
            30.0,
            Part.UPPER,
            id="learned in the home",
        ),
    ],
)
def test_zone_that_cannot_leave_a_bound_gets_the_value_as_its_own(
    home: dict[str, object], target: float, value: float, part: Part
) -> None:
    """One version, reported for the zone; the home and the other zone stay."""
    state = _loaded(home=home)

    learned = _learned(state, DURATION, target, zone="z1")

    assert learned.position(DURATION, "z1") == Position(
        value, None, Source.LEARNED, None, LATER, 2
    )
    assert learned.history == (
        HistoryRecord(
            2, LATER, DURATION, "z1", None, value, None, None, Source.LEARNED
        ),
    )
    assert learned.home == state.home
    assert learned.position(DURATION, "z2") is None
    reached = reached_limits(learned, ZONES)
    assert [item for item in reached if item.zone_id is not None] == [
        ReachedLimit(DURATION, "z1", value, part)
    ]


def test_zone_with_only_its_own_range_keeps_it_and_gets_the_value() -> None:
    """The range stays the one of the administrator."""
    state = _saved(_new(), RangeEdit(DURATION, 20, 25), zone="z1")

    state = _learned(state, DURATION, 10, zone="z1")

    assert state.position(DURATION, "z1") == Position(
        20.0, Bounds(20, 25), Source.LEARNED, Source.ADMINISTRATOR, LATER, 2
    )


def test_zone_with_the_stored_value_follows_the_home_again_once_cleared() -> None:
    """A change of the home reaches the other zone only."""
    state = _learned(_new(), DURATION, 10, zone="z1")

    state = _saved(state, ValueEdit(DURATION, 28))

    assert state.value(DURATION, "z1") == 20.0
    assert state.value(DURATION, "z2") == 28.0

    state = _saved(state, ValueEdit(DURATION, None), zone="z1")

    assert state.value(DURATION, "z1") == 28.0
    assert reached_limits(state, ZONES) == ()


def test_value_stored_for_a_zone_can_refuse_a_longer_pulse_of_the_home() -> None:
    """The zone keeps 20 minutes of protection while the home grows to 30."""
    state = _learned(_new(), DURATION, 10, zone="z1")
    state = _saved(state, ValueEdit(DURATION, 30))

    errors = _refused(state, ValueEdit(PULSE, 25))

    assert errors == (
        FieldError(PULSE, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, "z1", 20.0),
    )
    state = _saved(state, ValueEdit(DURATION, None), zone="z1")
    assert _saved(state, ValueEdit(PULSE, 25)).value(PULSE) == 25.0


# --- A narrowed range ------------------------------------------------------------


def test_narrowed_range_moves_the_learned_value_which_stays_learned() -> None:
    """One version; the history tells the change of range from the move."""
    state = _learned(_new(), HORIZON, 80)

    narrowed = _saved(state, RangeEdit(HORIZON, 60, 70), time=LATER)

    assert narrowed.value(HORIZON) == 70.0
    assert narrowed.value_source(HORIZON) is Source.LEARNED
    assert narrowed.version == state.version + 1
    version = narrowed.version
    assert narrowed.history[len(state.history) :] == (
        HistoryRecord(
            version, LATER, HORIZON, None, 80.0, 80.0, None, Bounds(60, 70),
            Source.ADMINISTRATOR,
        ),
        HistoryRecord(
            version, LATER, HORIZON, None, 80.0, 70.0, Bounds(60, 70), Bounds(60, 70),
            Source.RANGE_CHANGE,
        ),
    )  # fmt: skip
    assert reached_limits(narrowed, ZONES) == (
        ReachedLimit(HORIZON, None, 70.0, Part.UPPER),
    )


@pytest.mark.parametrize("narrowed_place", [None, "z1"], ids=["home", "zone"])
def test_narrowed_range_moves_the_learned_value_of_a_zone(
    narrowed_place: str | None,
) -> None:
    """Whether the zone reads the range from the home or has its own."""
    state = _learned(_new(), HORIZON, 80, zone="z1")

    state = _saved(state, RangeEdit(HORIZON, 70, 75), zone=narrowed_place)

    assert state.value(HORIZON, "z1") == 75.0
    assert state.value_source(HORIZON, "z1") is Source.LEARNED
    assert state.value(HORIZON) == 75.0


def test_range_raised_above_the_learned_value_moves_it_to_the_lower_bound() -> None:
    """The nearest bound, not always the upper one."""
    state = _learned(_new(), HORIZON, 70)

    state = _saved(state, RangeEdit(HORIZON, 72, 90))

    assert state.value(HORIZON) == 72.0
    assert state.value_source(HORIZON) is Source.LEARNED


def test_narrowed_home_range_records_the_moved_value_of_a_zone() -> None:
    """The zone changes in the same version, with a record and a stamp of its own."""
    state = _learned(_new(), HORIZON, 80, zone="z1")

    state = _saved(state, RangeEdit(HORIZON, 70, 75), time=LATER)

    assert state.version == 2
    assert state.history[1:] == (
        HistoryRecord(
            2, LATER, HORIZON, None, None, None, None, Bounds(70, 75),
            Source.ADMINISTRATOR,
        ),
        HistoryRecord(
            2, LATER, HORIZON, "z1", 80.0, 75.0, None, None, Source.RANGE_CHANGE
        ),
    )  # fmt: skip
    assert state.zones["z1"][HORIZON] == Position(
        75.0, None, Source.LEARNED, None, LATER, 2
    )


def test_write_of_the_home_value_does_not_move_a_learned_value_of_a_zone() -> None:
    """z1 is outside its range already; only a change of that range moves it."""
    state = _loaded(zones={"z1": {HORIZON: _position(95, source="learned")}})

    state = _saved(state, ValueEdit(HORIZON, 80))

    assert state.value(HORIZON, "z1") == 95.0
    assert state.value_source(HORIZON, "z1") is Source.LEARNED


def test_removed_zone_range_moves_the_learned_value_into_the_home_range() -> None:
    """Without its own range the zone is held by the one of the home."""
    state = _saved(_new(), RangeEdit(HORIZON, 60, 130), zone="z1")
    state = _saved(state, ValueEdit(HORIZON, 120), zone="z1")
    state = _learned(state, HORIZON, 118, zone="z1")

    state = _saved(state, RangeEdit(HORIZON, None, None), zone="z1")

    assert state.value(HORIZON, "z1") == 90.0


def test_moved_home_value_outside_the_range_of_a_zone_refuses_the_write() -> None:
    """The home value would move to 70, which the zone reads and cannot take."""
    state = _learned(_new(), HORIZON, 80)
    state = _saved(state, RangeEdit(HORIZON, 75, 90), zone="z1")

    errors = _refused(state, RangeEdit(HORIZON, 60, 70))

    assert errors == (
        FieldError(HORIZON, Part.UPPER, RuleFault.OUT_OF_RANGE, "z1", 75.0, moved=70.0),
    )


@pytest.mark.parametrize(
    ("bounds", "part"),
    [
        pytest.param((65, 90), Part.LOWER, id="lower end"),
        pytest.param((60, 88), Part.UPPER, id="upper end"),
    ],
)
def test_refused_move_is_shown_at_the_end_that_was_changed(
    bounds: tuple[float, float], part: Part
) -> None:
    """After an update a learned 95 can lie above its range, so any change moves it."""
    state = _loaded(
        home={HORIZON: _position(95, source="learned")},
        zones={"z1": {HORIZON: _position(bounds=(70, 85))}},
    )

    errors = _refused(state, RangeEdit(HORIZON, *bounds))

    assert errors == (
        FieldError(
            HORIZON, part, RuleFault.OUT_OF_RANGE, "z1", 85.0, moved=float(bounds[1])
        ),
    )


# --- Versions and history --------------------------------------------------------


def test_one_write_of_several_parameters_is_one_version() -> None:
    """Every changed position records the old and new value, time and source."""
    state = _saved(_new(), ValueEdit(PULSE, 15))

    changed = _saved(
        state,
        ValueEdit(PULSE, 10),
        ValueEdit(TOLERANCE, 0.6),
        ValueEdit("valve_delay", 5),
        time=LATER,
    )

    assert changed.version == 2
    assert changed.history[1:] == (
        HistoryRecord(
            2, LATER, PULSE, None, 15.0, 10.0, None, None, Source.ADMINISTRATOR
        ),
        HistoryRecord(
            2, LATER, TOLERANCE, None, None, 0.6, None, None, Source.ADMINISTRATOR
        ),
    )
    assert changed.home == {
        PULSE: Position(10.0, None, Source.ADMINISTRATOR, None, LATER, 2),
        TOLERANCE: Position(0.6, None, Source.ADMINISTRATOR, None, LATER, 2),
    }


def test_value_and_range_changed_together_are_one_record() -> None:
    """A record is the change of a position, not of a field."""
    state = _saved(_new(), ValueEdit(HORIZON, 80), RangeEdit(HORIZON, 70, 90))

    assert state.history == (
        HistoryRecord(
            1, START, HORIZON, None, None, 80.0, None, Bounds(70, 90),
            Source.ADMINISTRATOR,
        ),
    )  # fmt: skip


def test_position_that_did_not_change_keeps_its_time_and_version() -> None:
    """Only what a write changes is stamped."""
    state = _saved(_new(), ValueEdit(PULSE, 15))

    state = _saved(state, ValueEdit(PULSE, 15), ValueEdit(TOLERANCE, 0.6), time=LATER)

    assert state.home[PULSE].changed_at == START
    assert state.home[PULSE].changed_version == 1


def test_write_that_changes_nothing_is_no_version() -> None:
    """The same value and range again leave the state as it is."""
    state = _saved(_new(), ValueEdit(HORIZON, 80), RangeEdit(HORIZON, 70, 90))
    state = _saved(state, ValueEdit(TOLERANCE, 0.6), zone="z1")

    same = _saved(state, ValueEdit(HORIZON, 80), RangeEdit(HORIZON, 70, 90))
    same_zone = _saved(same, ValueEdit(TOLERANCE, 0.6), zone="z1")

    assert same_zone is state


def test_removing_a_value_of_a_zone_is_a_version() -> None:
    """An emptied field goes back to the home and is recorded."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6), zone="z1")

    state = _saved(state, ValueEdit(TOLERANCE, None), zone="z1", time=LATER)

    assert state.zones == {}
    assert state.version == 2
    assert state.history[-1] == HistoryRecord(
        2, LATER, TOLERANCE, "z1", 0.6, None, None, None, Source.ADMINISTRATOR
    )


def test_moved_setting_is_recorded_as_migration() -> None:
    """A value moved from the entry options says where it came from."""
    result = _write(_new(), ValueEdit("offset_lower", -0.5), source=Source.MIGRATION)

    assert isinstance(result, RegistryState)
    assert result.home["offset_lower"].value_source is Source.MIGRATION
    assert result.history[-1].source is Source.MIGRATION


def test_history_keeps_the_last_thousand_changes() -> None:
    """The version goes on counting after the oldest record is dropped."""
    state = _new()
    for number in range(1001):
        state = _saved(state, ValueEdit(TOLERANCE, 0.6 if number % 2 == 0 else 0.7))

    assert state.version == 1001
    assert len(state.history) == 1000
    assert [state.history[0].version, state.history[-1].version] == [2, 1001]


def test_refused_write_leaves_the_state_alone() -> None:
    """A write returns a new state and never changes the one it was given."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6))
    before = (state.version, dict(state.home), state.history)

    _refused(state, ValueEdit(SAFETY, 21.0))
    _saved(state, ValueEdit(TOLERANCE, 0.7))

    assert (state.version, dict(state.home), state.history) == before


def test_mark_of_a_new_registry_has_no_time_and_a_change_gives_it_one() -> None:
    """Version 0 is the empty registry, told apart by its identifier."""
    assert _new().version_mark == VersionMark("registry-1", 0, None)
    assert _new().version_mark != empty_state("registry-2").version_mark

    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6), time=LATER)

    assert state.version_mark == VersionMark("registry-1", 1, LATER)


def test_two_changes_at_the_same_moment_have_different_marks() -> None:
    """The number tells them apart."""
    first = _saved(_new(), ValueEdit(TOLERANCE, 0.6))

    second = _saved(first, ValueEdit(TOLERANCE, 0.7))

    assert first.version_mark != second.version_mark


def test_marks_of_two_changes_of_one_state_differ_although_the_clock_went_back() -> (
    None
):
    """Both get the same number, as after a restart from an older file."""
    state = _saved(_new(), ValueEdit(PULSE, 15))

    first = _saved(state, ValueEdit(TOLERANCE, 0.6), time=LATER)
    second = _saved(state, ValueEdit(TOLERANCE, 0.7), time=START)

    assert first.version == second.version
    assert first.version_mark != second.version_mark


# --- Zones that are gone ---------------------------------------------------------


def test_values_of_removed_zones_are_dropped_as_one_version() -> None:
    """The zones that exist keep theirs."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6), zone="z1")
    state = _saved(state, ValueEdit(PULSE, 15), RangeEdit(HORIZON, 70, 90), zone="z2")
    version = state.version

    cleaned = remove_zones(state, ("z1",), time=LATER)

    assert list(cleaned.zones) == ["z1"]
    assert cleaned.version == version + 1
    assert cleaned.history[len(state.history) :] == (
        HistoryRecord(
            version + 1, LATER, PULSE, "z2", 15.0, None, None, None,
            Source.ZONE_REMOVED,
        ),
        HistoryRecord(
            version + 1, LATER, HORIZON, "z2", None, None, Bounds(70, 90), None,
            Source.ZONE_REMOVED,
        ),
    )  # fmt: skip


def test_nothing_to_remove_is_no_version() -> None:
    """A start with every zone present changes nothing."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.6), zone="z1")

    assert remove_zones(state, ZONES, time=LATER) is state


def test_write_for_a_zone_that_is_gone_is_refused() -> None:
    """A form left open cannot bring back a removed zone."""
    errors = _refused(_new(), ValueEdit(TOLERANCE, 0.6), zone="gone")

    assert errors == (
        FieldError(TOLERANCE, Part.VALUE, RuleFault.UNKNOWN_ZONE, "gone"),
    )


# --- Contradicting pairs ---------------------------------------------------------


@pytest.mark.parametrize("limit", [23.0, 23.5], ids=["below", "equal"])
def test_safety_limit_must_be_above_the_setpoint(limit: float) -> None:
    """With a setpoint of 23.5."""
    errors = _refused(_new(), ValueEdit(SAFETY, limit))

    assert errors == (
        FieldError(SAFETY, Part.VALUE, RuleFault.SAFETY_NOT_ABOVE_SETPOINT, None, 23.5),
    )


def test_safety_limit_a_step_above_the_setpoint_is_saved() -> None:
    """The nearest allowed limit."""
    assert _saved(_new(), ValueEdit(SAFETY, 23.6)).value(SAFETY) == 23.6


def test_pulse_longer_than_the_mass_protection_is_refused_at_the_pulse() -> None:
    """The error sits on the field the administrator changed."""
    errors = _refused(_new(), ValueEdit(PULSE, 60))

    assert errors == (
        FieldError(PULSE, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, None, 20.0),
    )


def test_pulse_and_mass_protection_of_equal_length_are_saved() -> None:
    """Both changed in one write; neither alone would be allowed to be longer."""
    state = _saved(_new(), ValueEdit(PULSE, 30), ValueEdit(DURATION, 30))

    assert [state.value(PULSE), state.value(DURATION)] == [30.0, 30.0]


def test_veto_above_the_tolerance_is_refused() -> None:
    """A veto of 0.5 does not fit a tolerance of 0.1."""
    state = _saved(_new(), ValueEdit(TOLERANCE, 0.1))

    errors = _refused(state, ValueEdit(VETO, 0.5))

    assert errors == (
        FieldError(VETO, Part.VALUE, RuleFault.VETO_ABOVE_TOLERANCE, None, 0.1),
    )


def test_tolerance_below_the_veto_is_refused_at_the_tolerance() -> None:
    """The same pair broken from the other side."""
    state = _saved(_new(), ValueEdit(VETO, 0.3))

    errors = _refused(state, ValueEdit(TOLERANCE, 0.2))

    assert errors == (
        FieldError(TOLERANCE, Part.VALUE, RuleFault.VETO_ABOVE_TOLERANCE, None, 0.3),
    )


def test_home_change_that_breaks_a_pair_only_in_a_zone_names_the_zone() -> None:
    """The home protects 30 minutes, the zone 20: a pulse of 25 breaks the zone."""
    state = _saved(_new(), ValueEdit(DURATION, 30))
    state = _saved(state, ValueEdit(DURATION, 20), zone="z1")

    errors = _refused(state, ValueEdit(PULSE, 25))

    assert errors == (
        FieldError(PULSE, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, "z1", 20.0),
    )


def test_home_change_that_breaks_a_pair_in_the_home_and_a_zone_names_both() -> None:
    """The home protects 20 minutes and z1 its own 25; z2 only inherits."""
    state = _saved(_new(), ValueEdit(DURATION, 25), zone="z1")

    errors = _refused(state, ValueEdit(PULSE, 60))

    assert errors == (
        FieldError(PULSE, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, None, 20.0),
        FieldError(PULSE, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, "z1", 25.0),
    )


def test_existing_contradiction_blocks_only_its_own_pair() -> None:
    """After damaged data a pulse of 40 meets a protection of 20 minutes."""
    state = _loaded(home={PULSE: _position(value=40)})
    broken = Violation(RuleFault.MASS_SHORTER_THAN_PULSE, DURATION, None, 20.0, 40.0)
    assert violations(state, SETPOINT, ZONES) == (broken,)

    other = _saved(state, ValueEdit(TOLERANCE, 0.6))
    assert violations(other, SETPOINT, ZONES) == (broken,)
    # A change of a field of the pair must end the contradiction.
    errors = _refused(state, ValueEdit(PULSE, 30))
    assert [(error.key, error.limit) for error in errors] == [(PULSE, 20.0)]

    fixed = _saved(state, ValueEdit(PULSE, 25), ValueEdit(DURATION, 25))
    assert violations(fixed, SETPOINT, ZONES) == ()


@pytest.mark.parametrize("damaged_place", [None, "z1"], ids=["home", "zone"])
@pytest.mark.parametrize("changed_place", [None, "z1"], ids=["home", "zone"])
def test_existing_contradiction_does_not_block_a_change_of_a_range(
    damaged_place: str | None, changed_place: str | None
) -> None:
    """The values contradict each other, not the range; they stay reported."""
    pulse: dict[str, object] = {PULSE: _position(value=40)}
    state = (
        _loaded(home=pulse) if damaged_place is None else _loaded(zones={"z1": pulse})
    )
    broken = (
        Violation(
            RuleFault.MASS_SHORTER_THAN_PULSE, DURATION, damaged_place, 20.0, 40.0
        ),
    )
    assert violations(state, SETPOINT, ZONES) == broken

    widened = _saved(state, RangeEdit(DURATION, 20, 50), zone=changed_place)
    assert widened.value_range(DURATION, changed_place) == Bounds(20, 50)
    assert violations(widened, SETPOINT, ZONES) == broken

    # Two empty fields go back to the default range.
    restored = _saved(widened, RangeEdit(DURATION, None, None), zone=changed_place)
    assert restored.value_range(DURATION, changed_place) == Bounds(20, 30)


@pytest.mark.parametrize(
    ("damaged_place", "changed_place", "bounds", "moved"),
    [
        pytest.param(None, None, (30, 50), 30.0, id="home, closer"),
        # Accepted: only the report tells that the contradiction got worse.
        pytest.param(None, None, (20, 22), 22.0, id="home, deeper"),
        pytest.param("z1", "z1", (30, 50), 30.0, id="zone, closer"),
        pytest.param("z1", "z1", (20, 22), 22.0, id="zone, deeper"),
        pytest.param("z1", None, (20, 22), 22.0, id="range of the home, zone"),
    ],
)
def test_existing_contradiction_does_not_block_a_range_that_moves_a_learned_value(
    damaged_place: str | None,
    changed_place: str | None,
    bounds: tuple[float, float],
    moved: float,
) -> None:
    """The administrator typed no value, so the contradiction is only reported."""
    positions: dict[str, object] = {
        PULSE: _position(40),
        DURATION: _position(25, source="learned"),
    }
    state = (
        _loaded(home=positions)
        if damaged_place is None
        else _loaded(zones={"z1": positions})
    )

    state = _saved(state, RangeEdit(DURATION, *bounds), zone=changed_place)

    assert state.value(DURATION, damaged_place) == moved
    assert state.value_source(DURATION, damaged_place) is Source.LEARNED
    assert violations(state, SETPOINT, ZONES) == (
        Violation(
            RuleFault.MASS_SHORTER_THAN_PULSE, DURATION, damaged_place, moved, 40.0
        ),
    )


def test_range_that_moves_a_learned_value_into_a_new_contradiction_is_refused() -> None:
    """The home contradicts its pulse already, z1 with a pulse of 23 does not yet."""
    learned = _position(25, source="learned")
    z1: dict[str, object] = {"z1": {PULSE: _position(23)}}
    new_in_home = _loaded(home={PULSE: _position(23), DURATION: learned})
    new_in_zone = _loaded(home={PULSE: _position(40), DURATION: learned}, zones=z1)

    for state, place in ((new_in_home, None), (new_in_zone, "z1")):
        errors = _refused(state, RangeEdit(DURATION, 20, 22))

        assert errors == (
            FieldError(
                DURATION,
                Part.UPPER,
                RuleFault.MASS_SHORTER_THAN_PULSE,
                place,
                23.0,
                moved=22.0,
            ),
        )


@pytest.mark.parametrize(
    ("learned", "bounds", "part", "limit", "moved"),
    [
        pytest.param(77, (89, 100), Part.LOWER, 88.0, 89.0, id="up to the lower end"),
        pytest.param(85, (50, 70), Part.UPPER, 75.0, 70.0, id="down to the upper end"),
    ],
)
def test_refused_move_by_a_new_range_is_shown_at_the_end_the_value_stops_at(
    learned: float,
    bounds: tuple[float, float],
    part: Part,
    limit: float,
    moved: float,
) -> None:
    """Both ends are new, but only one of them moves the value."""
    state = _loaded(
        home={HORIZON: _position(learned, source="learned")},
        zones={"z1": {HORIZON: _position(bounds=(75, 88))}},
    )

    errors = _refused(state, RangeEdit(HORIZON, *bounds))

    assert errors == (
        FieldError(HORIZON, part, RuleFault.OUT_OF_RANGE, "z1", limit, moved=moved),
    )


def test_refused_move_of_the_own_value_of_a_zone_is_shown_at_its_range() -> None:
    """The range that moves it can be the one of the home or of the zone."""
    positions: dict[str, object] = {
        TOLERANCE: _position(0.3),
        VETO: _position(0.2, source="learned"),
    }
    state = _loaded(zones={"z1": positions})

    # The home value fits the new range, so only the zone refuses it.
    state = _saved(state, ValueEdit(VETO, 0.4))
    for place in (None, "z1"):
        errors = _refused(state, RangeEdit(VETO, 0.4, 0.5), zone=place)

        assert errors == (
            FieldError(
                VETO,
                Part.LOWER,
                RuleFault.VETO_ABOVE_TOLERANCE,
                "z1",
                0.3,
                moved=0.4,
            ),
        )


def test_range_that_moves_the_home_further_from_the_range_of_a_zone_is_refused() -> (
    None
):
    """Only a contradicting pair lets a moved value pass, not a value out of range."""
    state = _loaded(
        home={DURATION: _position(25, source="learned")},
        zones={"z1": {DURATION: _position(bounds=(20, 22))}},
    )

    errors = _refused(state, RangeEdit(DURATION, 30, 50))

    assert errors == (
        FieldError(
            DURATION, Part.LOWER, RuleFault.OUT_OF_RANGE, "z1", 22.0, moved=30.0
        ),
    )


def test_learning_cannot_make_an_existing_contradiction_worse() -> None:
    """Only a range changed by the administrator may move a value of the pair."""
    state = _loaded(
        home={PULSE: _position(40), DURATION: _position(25, source="learned")}
    )

    errors = _learning_refused(state, DURATION, 22)

    assert errors == (
        FieldError(DURATION, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, None, 40.0),
    )


def test_typed_value_that_keeps_a_contradiction_is_refused_also_with_a_range() -> None:
    """The error is at the pulse that was typed, not at the learned value it moves."""
    state = _loaded(
        home={PULSE: _position(40), DURATION: _position(25, source="learned")}
    )

    errors = _refused(state, ValueEdit(PULSE, 35), RangeEdit(DURATION, 30, 50))

    assert errors == (
        FieldError(PULSE, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, None, 30.0),
    )


def test_contradiction_is_shown_at_the_changed_value_and_not_at_the_range() -> None:
    """Of the two changed parameters only the pulse has a new value."""
    state = _loaded(home={PULSE: _position(value=40)})

    errors = _refused(state, ValueEdit(PULSE, 30), RangeEdit(DURATION, 20, 50))

    assert errors == (
        FieldError(PULSE, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, None, 20.0),
    )


def test_zone_cannot_take_over_the_contradicting_value_of_the_home() -> None:
    """The number stays the same, but it would become the own value of the zone."""
    state = _loaded(home={PULSE: _position(value=40)})

    errors = _refused(state, ValueEdit(DURATION, 20), zone="z1")

    assert errors == (
        FieldError(DURATION, Part.VALUE, RuleFault.MASS_SHORTER_THAN_PULSE, "z1", 40.0),
    )


def test_clearing_a_zone_value_cannot_expose_the_zone_to_a_contradiction() -> None:
    """The home already has a limit below the setpoint; the zone has its own one."""
    state = _loaded(
        home={SAFETY: _position(value=22.0)},
        zones={"z1": {SAFETY: _position(value=25.0)}},
    )

    errors = _refused(state, ValueEdit(SAFETY, None), zone="z1")

    assert errors == (
        FieldError(SAFETY, Part.VALUE, RuleFault.SAFETY_NOT_ABOVE_SETPOINT, "z1", 23.5),
    )


def test_zone_with_only_its_own_range_does_not_repeat_a_pair_of_the_home() -> None:
    """A pair compares values, and the zone reads both from the home."""
    state = _loaded(
        home={VETO: _position(value=0.3), TOLERANCE: _position(value=0.2)},
        zones={"z1": {VETO: _position(bounds=(0.0, 0.5))}},
    )

    assert violations(state, SETPOINT, ZONES) == (
        Violation(RuleFault.VETO_ABOVE_TOLERANCE, VETO, None, 0.3, 0.2),
    )


def test_safety_limit_is_compared_with_the_setpoint_given() -> None:
    """A higher setpoint breaks the pair in the home and in a zone with its own."""
    state = _saved(_new(), ValueEdit(SAFETY, 24.0), zone="z1")
    state = _saved(state, ValueEdit(SAFETY, 25.0))

    assert violations(state, 23.5, ZONES) == ()
    assert violations(state, 25.0, ZONES) == (
        Violation(RuleFault.SAFETY_NOT_ABOVE_SETPOINT, SAFETY, None, 25.0, 25.0),
        Violation(RuleFault.SAFETY_NOT_ABOVE_SETPOINT, SAFETY, "z1", 24.0, 25.0),
    )


# --- Reading stored data ---------------------------------------------------------


def test_stored_registry_is_read_as_it_was_written() -> None:
    """Identifier, version, positions of home and zones, and history."""
    data: dict[str, object] = {
        "registry_id": "registry-7",
        "version": 12,
        "home": {HORIZON: _position(80, (70, 90), "learned")},
        "zones": {"z1": {TOLERANCE: _position(0.5)}},
        "history": [
            {
                "version": 12,
                "time": LATER.isoformat(),
                "key": HORIZON,
                "zone_id": None,
                "old_value": None,
                "new_value": 80.0,
                "old_range": None,
                "new_range": [70, 90],
                "source": "learned",
            }
        ],
    }

    result = read_state(data, "unused")

    assert result == ReadResult(
        state=RegistryState(
            registry_id="registry-7",
            version=12,
            home={
                HORIZON: Position(
                    80.0,
                    Bounds(70, 90),
                    Source.LEARNED,
                    Source.ADMINISTRATOR,
                    START,
                    1,
                )
            },
            zones={
                "z1": {
                    TOLERANCE: Position(
                        0.5, None, Source.ADMINISTRATOR, None, START, 1
                    )
                }
            },
            history=(
                HistoryRecord(
                    12, LATER, HORIZON, None, None, 80.0, None, Bounds(70, 90),
                    Source.LEARNED,
                ),
            ),
        )
    )  # fmt: skip


def test_registry_without_positions_keeps_its_identifier() -> None:
    """A registry that never changed has version 0 and the same id after a start."""
    data = {"registry_id": "registry-7", "version": 0, "home": {}, "zones": {}}

    result = read_state(data, "unused")

    assert result == ReadResult(state=empty_state("registry-7"))


def _damaged(**changes: object) -> dict[str, object]:
    return {**_position(80, (70, 90)), **changes}


@pytest.mark.parametrize(
    "raw",
    [
        None,
        80,
        {},
        _damaged(value="80"),
        _damaged(value=True),
        _damaged(value=float("nan")),
        _damaged(value=80.5),
        _damaged(value=181),
        _damaged(value_source=None),
        _damaged(value_source="zone_removed"),
        _damaged(range=[70]),
        _damaged(range=[70, 80, 90]),
        _damaged(range=[90, 70]),
        _damaged(range="70-90"),
        # Outside the outermost limits of the parameter.
        _damaged(range=[20, 90]),
        _damaged(range=[70, 181]),
        _damaged(range_source="learned"),
        _damaged(changed_at="yesterday"),
        _damaged(changed_at=None),
        _damaged(changed_version=0),
        _damaged(changed_version=True),
        _damaged(value=None, range=None),
    ],
)
def test_damaged_position_is_listed_and_the_others_stay(raw: object) -> None:
    """The damaged parameter acts as if it had no own value or range."""
    data = _stored(
        home={HORIZON: raw, TOLERANCE: _position(0.6)},
        zones={"z1": {HORIZON: raw}},
    )

    result = read_state(data, "unused")

    assert result.rebuilt is False
    assert list(result.state.home) == [TOLERANCE]
    assert result.state.zones == {}
    assert [(item.key, item.zone_id) for item in result.skipped] == [
        (HORIZON, "z1"),
        (HORIZON, None),
    ]
    assert result.state.value(HORIZON, "z1") == 75.0


def test_listed_position_keeps_its_stored_form() -> None:
    """So the file can hold on to it until the administrator confirms the field."""
    raw = _damaged(value=181)

    result = read_state(_stored(home={HORIZON: raw}), "unused")

    assert result.skipped == (SkippedPosition(HORIZON, None, raw),)


def test_range_of_a_hard_limit_damages_the_position() -> None:
    """A hard limit has none."""
    data = _stored(home={TOLERANCE: _position(0.6, (0.1, 1.0))})

    result = read_state(data, "unused")

    assert [item.key for item in result.skipped] == [TOLERANCE]


def test_learned_value_of_a_hard_limit_damages_the_position() -> None:
    """Only the administrator sets a hard limit, also after a role changed."""
    data = _stored(home={TOLERANCE: _position(0.8, source="learned")})

    result = read_state(data, "unused")

    assert [item.key for item in result.skipped] == [TOLERANCE]
    assert result.state.value(TOLERANCE) == 0.5


def test_hard_limit_moved_from_the_entry_options_is_read() -> None:
    """The offset gets there by the migration, not by the form."""
    state = _loaded(home={"offset_lower": _position(-0.5, source="migration")})

    assert state.value("offset_lower") == -0.5
    assert state.value_source("offset_lower") is Source.MIGRATION


def test_stored_zero_is_read_as_a_value() -> None:
    """A lead that was switched off stays off after a restart."""
    state = _loaded(home={LEAD: _position(0)})

    assert state.value(LEAD) == 0.0


def test_parameter_without_a_field_is_logged_and_not_listed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A removed parameter and a cycle interval of a zone: no form could clear them."""
    data = _stored(
        home={"removed_parameter": _position(1)},
        zones={"z1": {"cycle_interval": _position(3)}},
    )

    result = read_state(data, "unused")

    assert result.skipped == ()
    assert result.state.home == {}
    assert result.state.zones == {}
    assert "removed_parameter" in caplog.text
    assert "cycle_interval" in caplog.text


def test_log_names_the_home_and_the_zone_of_an_ignored_parameter(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Whoever reads the log learns where the value was stored."""
    data = _stored(
        home={HORIZON: _damaged(value=181), "removed_parameter": _position(1)},
        zones={"z1": {HORIZON: _damaged(value=181)}},
    )

    read_state(data, "unused")

    assert f"Ignoring damaged parameter {HORIZON} of the home" in caplog.text
    assert f"Ignoring damaged parameter {HORIZON} of zone 'z1'" in caplog.text
    assert "Ignoring stored parameter 'removed_parameter' of the home" in caplog.text
    assert "None:" not in caplog.text


def test_text_of_a_damaged_file_starts_no_line_of_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Such a line would pass for a message of Home Assistant."""
    text = "x\nERROR (MainThread) [homeassistant.core] made up"
    data = _stored(
        home={HORIZON: text, text: _position(1)},
        zones={text: {HORIZON: text}, f"{text} 2": text},
    )

    read_state(data, "unused")

    assert len(caplog.messages) == 4
    assert not any("\n" in message for message in caplog.messages)


@pytest.mark.parametrize("raw", [None, [], "gone", 3])
def test_zone_damaged_as_a_whole_is_lost_alone(
    raw: object, caplog: pytest.LogCaptureFixture
) -> None:
    """The safety limit of the home and the other zone stay as they were set."""
    data = _stored(
        home={SAFETY: _position(24.0)},
        zones={"z1": raw, "z2": {TOLERANCE: _position(0.6)}},
    )

    result = read_state(data, "unused")

    assert result.rebuilt is False
    # No parameter to name: nothing of the zone could be read.
    assert result.skipped == (SkippedPosition(None, "z1", raw),)
    assert result.state.value(SAFETY) == 24.0
    assert result.state.value(SAFETY, "z1") == 24.0
    assert result.state.value(TOLERANCE, "z1") == 0.5
    assert result.state.value(TOLERANCE, "z2") == 0.6
    assert "z1" in caplog.text


def test_everything_skipped_at_one_reading_is_one_version() -> None:
    """The values changed without a write, so they get a number of their own."""
    data = _stored(
        home={HORIZON: _damaged(value=181), TOLERANCE: _position(0.6)},
        zones={"z1": [], "z2": {PULSE: _damaged(value="15")}},
    )
    result = read_state({**data, "version": 12}, "unused")
    assert result.state.version == 12

    state = record_skipped(result.state, result.skipped, time=LATER)

    # The old values cannot be read; the zone lost as a whole names no parameter.
    assert state.version == 13
    assert state.history == (
        HistoryRecord(13, LATER, None, "z1", None, None, None, None, Source.DAMAGED),
        HistoryRecord(13, LATER, PULSE, "z2", None, None, None, None, Source.DAMAGED),
        HistoryRecord(13, LATER, HORIZON, None, None, None, None, None, Source.DAMAGED),
    )
    # The positions that could be read keep their value, time and version.
    assert (state.home, state.zones) == (result.state.home, result.state.zones)


def test_damage_recorded_once_makes_no_version_at_the_next_start() -> None:
    """The stored registry no longer has the position, only the record of its loss."""
    lost = _record(version=2, key=None, zone_id="z1", new_value=None, source="damaged")
    data = {**_stored(), "version": 2, "history": [lost]}

    result = read_state(data, "unused")

    assert result.state.history == (
        HistoryRecord(2, START, None, "z1", None, None, None, None, Source.DAMAGED),
    )
    assert record_skipped(result.state, result.skipped, time=LATER) is result.state


def _without(section: str) -> dict[str, object]:
    return {key: item for key, item in _stored().items() if key != section}


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        "registry",
        {},
        pytest.param(_without("registry_id"), id="no identifier"),
        {**_stored(), "registry_id": ""},
        {**_stored(), "registry_id": 7},
        pytest.param(_without("version"), id="no version"),
        {**_stored(), "version": "3"},
        {**_stored(), "version": True},
        {**_stored(), "version": -1},
        # A lost section must not pass for one without deviations.
        pytest.param(_without("home"), id="no home"),
        pytest.param(_without("zones"), id="no zones"),
        {**_stored(), "home": []},
        {**_stored(), "zones": []},
    ],
)
def test_data_that_is_no_registry_is_rebuilt_with_the_new_identifier(
    data: object,
) -> None:
    """The state is empty and the result says so, without raising."""
    result = read_state(data, "registry-new")

    assert result == ReadResult(state=empty_state("registry-new"), rebuilt=True)


def _record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "version": 1,
        "time": START.isoformat(),
        "key": TOLERANCE,
        "zone_id": None,
        "old_value": None,
        "new_value": 0.6,
        "old_range": None,
        "new_range": None,
        "source": "administrator",
    }
    return {**record, **changes}


@pytest.mark.parametrize(
    "damaged",
    [
        None,
        _record(version=0),
        _record(time="noon"),
        _record(key=3),
        # Only a zone can be lost as a whole.
        _record(key=None),
        _record(zone_id=3),
        _record(source="nobody"),
        _record(new_value="0.6"),
        _record(new_value=float("inf")),
        pytest.param(_record(new_value=10**400), id="too large for a float"),
        _record(new_range=[1]),
        _record(new_range=[1, None]),
    ],
)
def test_damaged_history_record_is_dropped_and_the_others_stay(
    damaged: object,
) -> None:
    """History has no field to repair it in, so a bad record is only logged."""
    data = {**_stored(), "history": [damaged, _record(version=2)]}

    result = read_state(data, "unused")

    assert result.rebuilt is False
    assert [record.version for record in result.state.history] == [2]


def test_damaged_history_is_logged_once_with_the_number_of_records(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A long damaged history does not flood the log; a good one logs nothing."""
    read_state({**_stored(), "history": [_record()]}, "unused")
    assert caplog.messages == []

    read_state({**_stored(), "history": [None, _record(), 3, {}]}, "unused")

    assert caplog.messages == ["Ignoring 3 damaged records of the parameter history"]


def test_history_that_is_no_list_is_read_as_empty() -> None:
    """The values do not depend on it."""
    data = {**_stored(home={TOLERANCE: _position(0.6)}), "history": "gone"}

    result = read_state(data, "unused")

    assert result.state.history == ()
    assert result.state.value(TOLERANCE) == 0.6


def test_longer_stored_history_is_cut_to_the_last_thousand() -> None:
    """The limit also holds for a file that has more."""
    data = {**_stored(), "history": [_record(version=n) for n in range(1, 1003)]}

    history = read_state(data, "unused").state.history

    assert [history[0].version, history[-1].version, len(history)] == [3, 1002, 1000]


@pytest.mark.parametrize(
    "history",
    [
        pytest.param(None, id="no history"),
        pytest.param("gone", id="history that is no list"),
        # The record that is left belongs to the version before.
        pytest.param(
            [_record(version=1), _record(version=2, time="noon")],
            id="damaged last record",
        ),
    ],
)
def test_version_whose_record_cannot_be_read_has_no_time(history: object) -> None:
    """Its mark has no time, and the next change has one."""
    data = {**_stored(home={TOLERANCE: _position(0.6)}), "version": 2}

    state = read_state({**data, "history": history}, "unused").state

    assert state.version_mark == VersionMark("registry-1", 2, None)
    changed = _saved(state, ValueEdit(TOLERANCE, 0.7), time=LATER)
    assert changed.version_mark == VersionMark("registry-1", 3, LATER)
