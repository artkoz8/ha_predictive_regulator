"""Building the installation model from the stored configuration.

Nothing here reads Home Assistant: the input is plain data that can be serialised,
so the rules run and are tested without hass. No input makes these functions raise;
an invalid item becomes an exclusion of the model instead.
"""

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .const import (
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_SETPOINT,
    OFFSET_LOWER_LIMITS,
    OFFSET_UPPER_LIMITS,
    SETPOINT_LIMITS,
    SETTING_DECIMALS,
    SETTING_STEP,
    SETTING_STEP_TOLERANCE,
    SETTINGS_LIMITS,
)
from .models import (
    SETTINGS_ITEM_ID,
    Exclusion,
    ExclusionReason,
    InstallationModel,
    ItemKind,
    RegulatorSettings,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .const import SettingLimits


@dataclass(frozen=True, slots=True)
class SubentryRecord:
    """A stored config subentry, as plain data."""

    subentry_id: str
    subentry_type: str
    title: str
    data: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class RegistryEntity:
    """What the model needs of one entity in the entity registry of HA."""

    domain: str
    # device_class, or original_device_class when the user set none.
    device_class: str | None
    disabled: bool


@dataclass(frozen=True, slots=True)
class InvalidSettings:
    """Keys of the settings whose values are invalid, in the order of the form."""

    keys: tuple[str, ...]


DEFAULT_SETTINGS = RegulatorSettings(
    setpoint=SETPOINT_LIMITS.default,
    offset_lower=OFFSET_LOWER_LIMITS.default,
    offset_upper=OFFSET_UPPER_LIMITS.default,
)


def is_on_step(value: float) -> bool:
    """Return whether the value is a multiple of the setting step.

    A sum such as 18.1 + 0.1 gives 18.200000000000003, so the check allows a tiny
    distance from the multiple instead of comparing exactly. NaN, an infinity and
    a number too large to count its steps are off the step.
    """
    try:
        steps = value / SETTING_STEP
    except OverflowError:
        return False
    if not math.isfinite(steps):
        return False
    return abs(steps - round(steps)) < SETTING_STEP_TOLERANCE


def _setting_value(
    raw: Mapping[str, object], key: str, limits: SettingLimits
) -> float | None:
    """Return the setting under the key, its default when missing, None if invalid."""
    if key not in raw:
        return limits.default
    value = raw[key]
    # bool is an int in Python, but true and false are not temperatures.
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    # A negated range refuses NaN too, which compares false with any bound.
    if not limits.minimum <= value <= limits.maximum:
        return None
    if not is_on_step(value):
        return None
    return round(float(value), SETTING_DECIMALS)


def read_settings(raw: Mapping[str, object]) -> RegulatorSettings | InvalidSettings:
    """Return the settings, or the keys of every invalid value.

    A missing key takes its default. A present value must be a number (not a bool)
    within the range of its setting and on the step; it is rounded to the step.
    """
    setpoint = _setting_value(raw, CONF_SETPOINT, SETPOINT_LIMITS)
    offset_lower = _setting_value(raw, CONF_OFFSET_LOWER, OFFSET_LOWER_LIMITS)
    offset_upper = _setting_value(raw, CONF_OFFSET_UPPER, OFFSET_UPPER_LIMITS)
    if setpoint is None or offset_lower is None or offset_upper is None:
        return InvalidSettings(
            keys=tuple(
                key
                for key, limits in SETTINGS_LIMITS.items()
                if _setting_value(raw, key, limits) is None
            )
        )
    return RegulatorSettings(
        setpoint=setpoint, offset_lower=offset_lower, offset_upper=offset_upper
    )


def settings_options(settings: RegulatorSettings) -> dict[str, object]:
    """Return the settings in the stored form of the entry options."""
    return {
        CONF_SETPOINT: settings.setpoint,
        CONF_OFFSET_LOWER: settings.offset_lower,
        CONF_OFFSET_UPPER: settings.offset_upper,
    }


def settings_with_setpoint(
    raw: Mapping[str, object], setpoint: float
) -> RegulatorSettings | InvalidSettings:
    """Return the stored settings with a new setpoint, or the keys still invalid.

    The new setpoint replaces the stored one, even an invalid one, and passes the
    same rules, so it comes back rounded to the step. An invalid stored bound of the
    offset is reported, not replaced by its default.
    """
    return read_settings({**raw, CONF_SETPOINT: setpoint})


def build_model(
    subentries: Sequence[SubentryRecord],
    options: Mapping[str, object],
    registry_view: Mapping[str, RegistryEntity],
) -> InstallationModel:
    """Return the model of the installation; never raises.

    Invalid stored settings are replaced as a whole by the defaults and reported as
    an exclusion. No subentry type is configurable yet, so the subentries and the
    view of the entity registry (entity_id to its registry data) are not read.
    """
    settings = read_settings(options)
    if isinstance(settings, RegulatorSettings):
        return InstallationModel(settings=settings)
    return InstallationModel(
        settings=DEFAULT_SETTINGS,
        exclusions=(
            Exclusion(
                item_id=SETTINGS_ITEM_ID,
                kind=ItemKind.SETTINGS,
                reason=ExclusionReason.INVALID_SETTINGS,
            ),
        ),
    )
