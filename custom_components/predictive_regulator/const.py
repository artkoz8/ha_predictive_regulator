"""Constants of the Predictive Regulator integration."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

DOMAIN: Final = "predictive_regulator"

# Oldest Home Assistant version the integration starts on. hacs.json repeats it,
# because a manual install skips the threshold of the Marketplace.
MIN_HA_VERSION: Final = "2026.12.0"

# --- Parameter registry file (.storage) -------------------------------------------

PARAMETERS_STORE_KEY: Final = f"{DOMAIN}.parameters"
# A file of a higher version stops the start and stays as it is.
PARAMETERS_STORE_VERSION: Final = 1

# Translation keys of the errors of the setup of the entry.
ERROR_NEWER_PARAMETER_FILE: Final = "newer_parameter_file"
ERROR_PARAMETER_FILE: Final = "parameter_file_error"
SETUP_ERRORS: Final = (ERROR_NEWER_PARAMETER_FILE, ERROR_PARAMETER_FILE)

ISSUE_UNSUPPORTED_HA_VERSION: Final = "unsupported_ha_version"

# --- Repair issues of the configured items ----------------------------------------

# The id of the issue of an item is the prefix and its subentry_id, so the cleanup
# of these issues leaves every other issue of the integration alone.
ISSUE_ITEM_PREFIX: Final = "item_"
# The translation key of such an issue is the value of models.ExclusionReason. A
# removed item has no name, so the reasons that name one have a second text.
ISSUE_REMOVED_SUFFIX: Final = "_removed"
# A room that lost devices for different reasons gets one text for all of them.
ISSUE_SEVERAL_DEVICES: Final = "several_devices"
# Shown for an item with an empty title: the rename dialog of Home Assistant accepts
# one. No brackets, because in the text above they hold the rooms of a device.
ISSUE_UNNAMED_ITEM: Final = "no name"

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

# --- Installation items (config subentries) ---------------------------------------

SUBENTRY_CIRCUIT: Final = "circuit"
SUBENTRY_ZONE: Final = "zone"
SUBENTRY_DEVICE: Final = "device"
SUBENTRY_ROOM: Final = "room"
SUBENTRY_COUPLING: Final = "coupling"
SUBENTRY_TYPES: Final = (
    SUBENTRY_CIRCUIT,
    SUBENTRY_ZONE,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_COUPLING,
)

# Field of the name in the forms of the items; it is stored as the title.
CONF_NAME: Final = "name"
# Keys of the subentry data.
CONF_CIRCUIT_ID: Final = "circuit_id"
CONF_KIND: Final = "kind"
CONF_ENTITY_ID: Final = "entity_id"
CONF_OPEN_STATE: Final = "open_state"
CONF_ZONE_ID: Final = "zone_id"
# subentry_ids of the devices of a room.
CONF_DEVICE_IDS: Final = "device_ids"
# The two sides of a coupling; zone_a is the lower subentry_id.
CONF_ZONE_A: Final = "zone_a"
CONF_ZONE_B: Final = "zone_b"

# Form errors of the names. The other errors of the item forms are the values of
# models.ExclusionReason, because the forms and the model apply the same rules.
ERROR_NAME_REQUIRED: Final = "name_required"
ERROR_DUPLICATE_NAME: Final = "duplicate_name"
# A valve switch was submitted without the state that means open.
ERROR_OPEN_STATE_REQUIRED: Final = "open_state_required"

# Reasons an item form ends without saving.
ABORT_NO_CIRCUITS: Final = "no_circuits"
ABORT_UNKNOWN_KIND: Final = "unknown_kind"
ABORT_NO_ZONES: Final = "no_zones"
ABORT_NOT_ENOUGH_ZONES: Final = "not_enough_zones"
# Raised by Home Assistant for a second subentry with the unique_id of a coupling.
ABORT_ALREADY_CONFIGURED: Final = "already_configured"

# --- Form errors of the options flow ----------------------------------------------

ERROR_NOT_ON_STEP: Final = "not_on_step"
# A stored value is invalid, so the form shows the default of its field.
ERROR_INVALID_STORED_VALUE: Final = "invalid_stored_value"
OPTIONS_ERRORS: Final = (ERROR_NOT_ON_STEP, ERROR_INVALID_STORED_VALUE)

# --- Service actions --------------------------------------------------------------

# Changes the main setpoint; its field is CONF_SETPOINT.
SERVICE_SET_SETPOINT: Final = "set_setpoint"

# Translation keys of the errors a service action raises.
ERROR_ENTRY_NOT_LOADED: Final = "entry_not_loaded"
ERROR_INVALID_STORED_OFFSETS: Final = "invalid_stored_offsets"
SERVICE_ERRORS: Final = (
    ERROR_NOT_ON_STEP,
    ERROR_ENTRY_NOT_LOADED,
    ERROR_INVALID_STORED_OFFSETS,
)
