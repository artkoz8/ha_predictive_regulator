"""Constants of the Predictive Regulator integration."""

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

DOMAIN: Final = "predictive_regulator"

# Oldest Home Assistant version the integration starts on. hacs.json repeats it,
# because a manual install skips the threshold of the Marketplace.
MIN_HA_VERSION: Final = "2026.12.0"

# Interval of the control cycle. The parameter registry will replace this constant.
CYCLE_INTERVAL: Final = timedelta(minutes=5)

ISSUE_UNSUPPORTED_HA_VERSION: Final = "unsupported_ha_version"

# --- Regulator settings (entry options) -------------------------------------------

CONF_SETPOINT: Final = "setpoint"
CONF_OFFSET_LOWER: Final = "offset_lower"
CONF_OFFSET_UPPER: Final = "offset_upper"


@dataclass(frozen=True, slots=True)
class SettingLimits:
    """Allowed range and default of one regulator setting, in °C."""

    minimum: float
    maximum: float
    default: float


# Main setpoint of the regulator.
SETPOINT_LIMITS: Final = SettingLimits(minimum=18.0, maximum=26.0, default=23.5)
# Bounds of the comfort correction around the setpoint: the lower bound is never
# above 0 and the upper bound never below 0.
OFFSET_LOWER_LIMITS: Final = SettingLimits(minimum=-1.5, maximum=0.0, default=-1.0)
OFFSET_UPPER_LIMITS: Final = SettingLimits(minimum=0.0, maximum=1.5, default=1.0)

# Every setting, in the order of the options form.
SETTINGS_LIMITS: Final[Mapping[str, SettingLimits]] = {
    CONF_SETPOINT: SETPOINT_LIMITS,
    CONF_OFFSET_LOWER: OFFSET_LOWER_LIMITS,
    CONF_OFFSET_UPPER: OFFSET_UPPER_LIMITS,
}

# Every setting is a multiple of the step. Floating point sums such as 18.1 + 0.1
# miss a multiple by a tiny amount, so a value counts as on the step when it lies
# within the tolerance of one, measured in steps.
SETTING_DECIMALS: Final = 1
SETTING_STEP: Final = 10.0**-SETTING_DECIMALS
SETTING_STEP_TOLERANCE: Final = 1e-6

# Form errors of the options flow.
ERROR_NOT_ON_STEP: Final = "not_on_step"
OPTIONS_ERRORS: Final = (ERROR_NOT_ON_STEP,)
