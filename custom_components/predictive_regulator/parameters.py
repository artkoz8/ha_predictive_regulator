"""Catalog of the working parameters of the regulator, free of Home Assistant types.

One definition per parameter: a new parameter is one entry here and its text in the
translations. The rules that read and change the values are in registry.py. The
check of a number lives here too, because the main setpoint uses it as well.
"""

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from .const import CONF_OFFSET_LOWER, CONF_OFFSET_UPPER, SETTING_STEP_TOLERANCE

if TYPE_CHECKING:
    from collections.abc import Mapping

# Keys the code names; the other keys appear in the catalog only.
CYCLE_INTERVAL: Final = "cycle_interval"
TOLERANCE: Final = "tolerance"
MIN_PULSE: Final = "min_pulse"
SAFETY_LIMIT: Final = "safety_limit"
MASS_DURATION: Final = "mass_protection_duration"
VETO_THRESHOLD: Final = "veto_threshold"
SILENCE_LIMIT: Final = "silence_limit"
FLOOR_QUALITY_THRESHOLD: Final = "floor_quality_threshold"
WATER_QUALITY_THRESHOLD: Final = "water_quality_threshold"
OUTDOOR_QUALITY_THRESHOLD: Final = "outdoor_quality_threshold"
SOLAR_QUALITY_THRESHOLD: Final = "solar_quality_threshold"

# A number rounded to its step keeps no floating point noise below this digit.
STEP_DECIMALS: Final = 6


class ParameterGroup(StrEnum):
    """Form a parameter belongs to."""

    COMFORT = "comfort"
    BASE = "base"
    VALVE = "valve"
    MASS_PROTECTION = "mass_protection"
    MODEL = "model"
    INPUT_SOURCES = "input_sources"


class ParameterRole(StrEnum):
    """Who sets the value of a parameter."""

    # The administrator only.
    HARD_LIMIT = "hard_limit"
    # The regulator tunes it within the range.
    LEARNED = "learned"
    # A start value of the administrator that the regulator tunes within the range.
    HYBRID = "hybrid"


class ParameterUnit(StrEnum):
    """Unit of the value of a parameter."""

    MINUTES = "min"
    HOURS = "h"
    CELSIUS = "°C"
    CELSIUS_PER_POINT = "°C/%"
    PERCENT = "%"
    PER_HOUR = "1/h"
    FRACTION = "fraction"


class NumberFault(StrEnum):
    """Why a value is no number of its parameter."""

    # Not a number at all: also a bool, NaN and an infinity.
    NOT_A_NUMBER = "not_a_number"
    OUT_OF_BOUNDS = "out_of_bounds"
    NOT_ON_STEP = "not_on_step"


@dataclass(frozen=True, slots=True)
class Bounds:
    """A closed interval."""

    lower: float
    upper: float

    def holds(self, value: float) -> bool:
        """Return whether the value lies in the interval; NaN never does."""
        return self.lower <= value <= self.upper


@dataclass(frozen=True, slots=True)
class Learning:
    """What a learned or hybrid parameter has on top of a hard limit."""

    # The range the value is tuned in, until the administrator sets another one.
    default_range: Bounds
    # The largest single change of a learned write; it does not limit a human.
    max_step: float


@dataclass(frozen=True, slots=True)
class ParameterDefinition:
    """One parameter of the catalog."""

    key: str
    group: ParameterGroup
    role: ParameterRole
    unit: ParameterUnit
    default: float
    # Every value and every bound of a range is a multiple of the step.
    step: float
    # A hard limit: the values the administrator may choose. A learned or hybrid
    # one: the outermost limits of its range, so also of its value.
    allowed: Bounds
    # None for a hard limit.
    learning: Learning | None = None
    # The parameter has no value per zone.
    home_only: bool = False


def is_on_step(value: float, step: float) -> bool:
    """Return whether the value is a multiple of the step.

    A sum such as 18.1 + 0.1 gives 18.200000000000003, so the check allows a tiny
    distance from the multiple instead of comparing exactly. NaN, an infinity and
    a number too large to count its steps are off the step.
    """
    try:
        steps = value / step
    except OverflowError:
        return False
    if not math.isfinite(steps):
        return False
    return abs(steps - round(steps)) < SETTING_STEP_TOLERANCE


def snap_to_step(value: float, step: float) -> float:
    """Return the multiple of the step nearest to a finite value."""
    return round(round(value / step) * step, STEP_DECIMALS)


def read_number(raw: object, bounds: Bounds, step: float) -> float | NumberFault:
    """Return the value rounded to the step, or why it is not allowed; never raises."""
    # bool is an int in Python, but true and false are not temperatures.
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return NumberFault.NOT_A_NUMBER
    # Only a float can be NaN or infinite; isfinite raises for a huge int.
    if isinstance(raw, float) and not math.isfinite(raw):
        return NumberFault.NOT_A_NUMBER
    if not is_on_step(raw, step):
        if bounds.holds(raw):
            return NumberFault.NOT_ON_STEP
        return NumberFault.OUT_OF_BOUNDS
    # Rounded first, so noise at a bound does not put the value outside.
    value = snap_to_step(raw, step)
    return value if bounds.holds(value) else NumberFault.OUT_OF_BOUNDS


_CATALOG: Final = (
    # --- Comfort ----------------------------------------------------------------
    ParameterDefinition(
        key=TOLERANCE,
        group=ParameterGroup.COMFORT,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.CELSIUS,
        default=0.5,
        step=0.1,
        allowed=Bounds(0.1, 1.0),
    ),
    ParameterDefinition(
        key=CONF_OFFSET_LOWER,
        group=ParameterGroup.COMFORT,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.CELSIUS,
        default=-1.0,
        step=0.1,
        allowed=Bounds(-1.5, 0.0),
    ),
    ParameterDefinition(
        key=CONF_OFFSET_UPPER,
        group=ParameterGroup.COMFORT,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.CELSIUS,
        default=1.0,
        step=0.1,
        allowed=Bounds(0.0, 1.5),
    ),
    ParameterDefinition(
        key="humidity_weight",
        group=ParameterGroup.COMFORT,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.CELSIUS_PER_POINT,
        default=0.03,
        step=0.01,
        allowed=Bounds(0.0, 0.1),
        learning=Learning(default_range=Bounds(0.0, 0.06), max_step=0.01),
    ),
    ParameterDefinition(
        key="humidity_reference",
        group=ParameterGroup.COMFORT,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.PERCENT,
        default=45.0,
        step=1.0,
        allowed=Bounds(30.0, 60.0),
    ),
    ParameterDefinition(
        key="floor_weight",
        group=ParameterGroup.COMFORT,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.FRACTION,
        default=0.15,
        step=0.05,
        allowed=Bounds(0.0, 0.8),
        learning=Learning(default_range=Bounds(0.0, 0.5), max_step=0.05),
    ),
    # --- Basic control ----------------------------------------------------------
    ParameterDefinition(
        key="base_hysteresis",
        group=ParameterGroup.BASE,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.CELSIUS,
        default=0.15,
        step=0.05,
        allowed=Bounds(0.05, 1.0),
        learning=Learning(default_range=Bounds(0.05, 0.4), max_step=0.05),
    ),
    ParameterDefinition(
        # 0 switches the lead off.
        key="base_lead",
        group=ParameterGroup.BASE,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.MINUTES,
        default=20.0,
        step=1.0,
        allowed=Bounds(0.0, 180.0),
        learning=Learning(default_range=Bounds(0.0, 90.0), max_step=15.0),
    ),
    ParameterDefinition(
        key=CYCLE_INTERVAL,
        group=ParameterGroup.BASE,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.MINUTES,
        default=5.0,
        step=1.0,
        allowed=Bounds(1.0, 15.0),
        home_only=True,
    ),
    # --- Valve and safety -------------------------------------------------------
    ParameterDefinition(
        key=SAFETY_LIMIT,
        group=ParameterGroup.VALVE,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.CELSIUS,
        default=26.5,
        step=0.1,
        allowed=Bounds(20.0, 30.0),
    ),
    ParameterDefinition(
        key="min_open_time",
        group=ParameterGroup.VALVE,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.MINUTES,
        default=20.0,
        step=1.0,
        allowed=Bounds(5.0, 60.0),
    ),
    ParameterDefinition(
        key="min_close_time",
        group=ParameterGroup.VALVE,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.MINUTES,
        default=20.0,
        step=1.0,
        allowed=Bounds(5.0, 60.0),
    ),
    ParameterDefinition(
        key="valve_changes_per_hour",
        group=ParameterGroup.VALVE,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.PER_HOUR,
        default=2.0,
        step=1.0,
        allowed=Bounds(1.0, 6.0),
    ),
    ParameterDefinition(
        key="valve_delay",
        group=ParameterGroup.VALVE,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.MINUTES,
        default=5.0,
        step=1.0,
        allowed=Bounds(0.0, 15.0),
    ),
    ParameterDefinition(
        key=MIN_PULSE,
        group=ParameterGroup.VALVE,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.MINUTES,
        default=20.0,
        step=1.0,
        allowed=Bounds(5.0, 60.0),
    ),
    # --- Protection of the thermal mass -----------------------------------------
    ParameterDefinition(
        key="mass_protection_interval",
        group=ParameterGroup.MASS_PROTECTION,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.HOURS,
        default=3.0,
        step=0.5,
        allowed=Bounds(0.5, 24.0),
        learning=Learning(default_range=Bounds(1.5, 6.0), max_step=0.5),
    ),
    ParameterDefinition(
        key=MASS_DURATION,
        group=ParameterGroup.MASS_PROTECTION,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.MINUTES,
        default=20.0,
        step=1.0,
        allowed=Bounds(5.0, 60.0),
        learning=Learning(default_range=Bounds(20.0, 30.0), max_step=5.0),
    ),
    # --- Model and AI -----------------------------------------------------------
    ParameterDefinition(
        key="heating_time",
        group=ParameterGroup.MODEL,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.MINUTES,
        default=20.0,
        step=1.0,
        allowed=Bounds(5.0, 120.0),
        learning=Learning(default_range=Bounds(15.0, 30.0), max_step=5.0),
    ),
    ParameterDefinition(
        key="cooling_time",
        group=ParameterGroup.MODEL,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.MINUTES,
        default=60.0,
        step=1.0,
        allowed=Bounds(10.0, 240.0),
        learning=Learning(default_range=Bounds(30.0, 90.0), max_step=5.0),
    ),
    ParameterDefinition(
        key="prediction_horizon",
        group=ParameterGroup.MODEL,
        role=ParameterRole.LEARNED,
        unit=ParameterUnit.MINUTES,
        default=75.0,
        step=1.0,
        allowed=Bounds(30.0, 180.0),
        learning=Learning(default_range=Bounds(60.0, 90.0), max_step=5.0),
    ),
    ParameterDefinition(
        # 0 switches the veto off.
        key=VETO_THRESHOLD,
        group=ParameterGroup.MODEL,
        role=ParameterRole.HYBRID,
        unit=ParameterUnit.CELSIUS,
        default=0.0,
        step=0.1,
        allowed=Bounds(0.0, 1.0),
        learning=Learning(default_range=Bounds(0.0, 0.5), max_step=0.1),
    ),
    # --- Input sources -----------------------------------------------------------
    ParameterDefinition(
        # A sensor silent for longer gives no valid reading.
        key=SILENCE_LIMIT,
        group=ParameterGroup.INPUT_SOURCES,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.MINUTES,
        default=120.0,
        step=5.0,
        # From 15 minutes, the longest cycle, to 48 hours.
        allowed=Bounds(15.0, 2880.0),
        home_only=True,
    ),
    # A source of a lower quality is not taken; 0 switches the threshold off.
    ParameterDefinition(
        key=FLOOR_QUALITY_THRESHOLD,
        group=ParameterGroup.INPUT_SOURCES,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.FRACTION,
        default=0.0,
        step=0.05,
        allowed=Bounds(0.0, 1.0),
        home_only=True,
    ),
    ParameterDefinition(
        key=WATER_QUALITY_THRESHOLD,
        group=ParameterGroup.INPUT_SOURCES,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.FRACTION,
        default=0.0,
        step=0.05,
        allowed=Bounds(0.0, 1.0),
        home_only=True,
    ),
    ParameterDefinition(
        key=OUTDOOR_QUALITY_THRESHOLD,
        group=ParameterGroup.INPUT_SOURCES,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.FRACTION,
        default=0.0,
        step=0.05,
        allowed=Bounds(0.0, 1.0),
        home_only=True,
    ),
    ParameterDefinition(
        key=SOLAR_QUALITY_THRESHOLD,
        group=ParameterGroup.INPUT_SOURCES,
        role=ParameterRole.HARD_LIMIT,
        unit=ParameterUnit.FRACTION,
        default=0.0,
        step=0.05,
        allowed=Bounds(0.0, 1.0),
        home_only=True,
    ),
)

# Every parameter by key, in the order of the forms.
PARAMETERS: Final[Mapping[str, ParameterDefinition]] = {
    definition.key: definition for definition in _CATALOG
}
