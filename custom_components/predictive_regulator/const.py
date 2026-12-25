"""Constants of the Predictive Regulator integration."""

from dataclasses import dataclass
from typing import Final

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

# --- History of the changes of the sources (.storage) -----------------------------

SOURCE_HISTORY_STORE_KEY: Final = f"{DOMAIN}.source_history"
# A file of a higher version stays as it is, and no history is saved.
SOURCE_HISTORY_STORE_VERSION: Final = 1
# The most changes the history keeps.
SOURCE_HISTORY_LIMIT: Final = 1000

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

# --- Repair issues of the parameters ----------------------------------------------

# Their own prefix, so neither cleanup drops the issues of the other kind.
ISSUE_PARAMETER_PREFIX: Final = "parameter_"
# The one issue of the damaged positions and the one of a replaced file. The reading of
# the file deletes them on new damage, so that an ignored one is shown again.
ISSUE_ID_DAMAGED: Final = f"{ISSUE_PARAMETER_PREFIX}damaged"
ISSUE_ID_REBUILT: Final = f"{ISSUE_PARAMETER_PREFIX}rebuilt"
# A learned value on a bound of its range: the prefix and the value of registry.Part.
ISSUE_REACHED_PREFIX: Final = "reached_"
# The same on a bound that is an outermost limit of the catalog, which no range passes.
ISSUE_REACHED_LOWEST: Final = f"{ISSUE_REACHED_PREFIX}lowest"
ISSUE_REACHED_HIGHEST: Final = f"{ISSUE_REACHED_PREFIX}highest"
# The key of an issue about a zone ends with this.
ISSUE_ZONE_SUFFIX: Final = "_zone"
ISSUE_DAMAGED_PARAMETERS: Final = "damaged_parameters"
# Zones whose stored data was damaged as a whole.
ISSUE_DAMAGED_ZONES: Final = "damaged_zones"
ISSUE_DAMAGED_PARAMETERS_AND_ZONES: Final = "damaged_parameters_and_zones"
ISSUE_REBUILT_REGISTRY: Final = "rebuilt_registry"
# The issues about one parameter in one place, the home or a zone. The other keys than
# the reached bounds are values of registry.RuleFault.
PLACED_PARAMETER_ISSUES: Final = (
    "reached_lower",
    "reached_upper",
    ISSUE_REACHED_LOWEST,
    ISSUE_REACHED_HIGHEST,
    "out_of_range",
    "safety_not_above_setpoint",
    "mass_shorter_than_pulse",
    "veto_above_tolerance",
)
PARAMETER_ISSUES: Final = (
    *PLACED_PARAMETER_ISSUES,
    *(f"{key}{ISSUE_ZONE_SUFFIX}" for key in PLACED_PARAMETER_ISSUES),
    ISSUE_DAMAGED_PARAMETERS,
    ISSUE_DAMAGED_ZONES,
    ISSUE_DAMAGED_PARAMETERS_AND_ZONES,
    ISSUE_REBUILT_REGISTRY,
)

# --- Repair issues of the sensors -------------------------------------------------

# Their own prefix: an unload keeps these issues, so the choice to ignore one lasts.
ISSUE_SENSOR_PREFIX: Final = "sensor_"
# The translation keys. The id of such an issue is its key, the subentry_id of the
# sensor and its entity_id, so another entity starts anew.
ISSUE_SILENT_SENSOR: Final = f"{ISSUE_SENSOR_PREFIX}silent"
ISSUE_LOW_BATTERY: Final = f"{ISSUE_SENSOR_PREFIX}low_battery"
SENSOR_ISSUES: Final = (ISSUE_SILENT_SENSOR, ISSUE_LOW_BATTERY)

# Version of the config entry. 2 moved the bounds of the offset from the options to
# the parameter registry.
ENTRY_MINOR_VERSION: Final = 2

# --- Regulator settings (entry options) -------------------------------------------

CONF_SETPOINT: Final = "setpoint"
# Parameters of the registry; the options of an older entry hold them too.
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

# --- Source lists of the logical inputs -------------------------------------------

# Keys of the stored lists and fields of their forms: the floor is in the data of a
# zone, the water in the data of a circuit, the outdoor temperature and the solar
# irradiance are in the options of the entry.
CONF_FLOOR_SOURCES: Final = "floor_sources"
CONF_WATER_SOURCES: Final = "water_sources"
CONF_OUTDOOR_SOURCES: Final = "outdoor_sources"
CONF_SOLAR_SOURCES: Final = "solar_sources"
# Key of an entry of a list, next to CONF_KIND: the subentry_id of its sensor.
CONF_DEVICE_ID: Final = "device_id"

# Why the field of a list is refused: values of models.ExclusionReason.
SOURCE_LIST_ERRORS: Final = (
    "missing_device",
    "sensor_in_room",
    "sensor_of_other_quantity",
)
# The form of a room got a sensor that is on a source list.
ERROR_SENSOR_ON_SOURCE_LIST: Final = "sensor_on_source_list"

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
# The zone whose parameters "Configure" was changing is gone.
ABORT_ZONE_REMOVED: Final = "zone_removed"
# Raised by Home Assistant for a second subentry with the unique_id of a coupling.
ABORT_ALREADY_CONFIGURED: Final = "already_configured"

# --- Form errors of the options flow ----------------------------------------------

ERROR_NOT_ON_STEP: Final = "not_on_step"
# A stored value is invalid and not in use.
ERROR_INVALID_STORED_VALUE: Final = "invalid_stored_value"
# The same at a field of a parameter of a zone, which is shown empty.
ERROR_INVALID_STORED_ZONE_VALUE: Final = "invalid_stored_zone_value"
# A field is refused, but its reason names another number or zone than an error of the
# same kind shown already. The texts of a form share their placeholders.
ERROR_REFUSED_TOO: Final = "refused_too"
# The new setpoint is not lower than the safety limit of the home or of a zone. The
# action raises them too.
ERROR_SETPOINT_NOT_BELOW_LIMIT: Final = "setpoint_not_below_safety_limit"
ERROR_SETPOINT_NOT_BELOW_ZONE_LIMIT: Final = "setpoint_not_below_zone_safety_limit"
# Why the registry refuses a field of a parameter: the values of
# parameters.NumberFault and registry.RuleFault. A value outside its range and a range
# that leaves a value out are one rule shown at two kinds of field.
ERROR_VALUE_OUT_OF_RANGE: Final = "value_out_of_range"
ERROR_RANGE_EXCLUDES_VALUE: Final = "range_excludes_value"
# The key of an error of a parameter whose text names a zone ends with this.
ERROR_ZONE_SUFFIX: Final = "_zone"
# The key of an error of a range that would move a learned value begins with this. The
# moved value then breaks the rule named by the rest of the key.
ERROR_MOVED_PREFIX: Final = "moved_"
# The errors of the registry that have a second text, which names a zone.
ZONE_PARAMETER_ERRORS: Final = (
    ERROR_VALUE_OUT_OF_RANGE,
    ERROR_RANGE_EXCLUDES_VALUE,
    "safety_not_above_setpoint",
    "mass_shorter_than_pulse",
    "veto_above_tolerance",
)
OPTIONS_ERRORS: Final = (
    ERROR_NOT_ON_STEP,
    ERROR_INVALID_STORED_VALUE,
    ERROR_INVALID_STORED_ZONE_VALUE,
    ERROR_REFUSED_TOO,
    ERROR_SETPOINT_NOT_BELOW_LIMIT,
    ERROR_SETPOINT_NOT_BELOW_ZONE_LIMIT,
    "not_a_number",
    "out_of_bounds",
    "reversed_range",
    "incomplete_range",
    *ZONE_PARAMETER_ERRORS,
    *(f"{key}{ERROR_ZONE_SUFFIX}" for key in ZONE_PARAMETER_ERRORS),
    # A range moves a value into itself, so only a zone can have it out of range.
    "moved_value_out_of_range_zone",
    "moved_mass_shorter_than_pulse",
    "moved_mass_shorter_than_pulse_zone",
    "moved_veto_above_tolerance",
    "moved_veto_above_tolerance_zone",
    *SOURCE_LIST_ERRORS,
)

# --- Service actions --------------------------------------------------------------

# Changes the main setpoint; its field is CONF_SETPOINT.
SERVICE_SET_SETPOINT: Final = "set_setpoint"

# Translation keys of the errors a service action raises. The first one also ends
# "Configure" for an entry that is not loaded.
ERROR_ENTRY_NOT_LOADED: Final = "entry_not_loaded"
SERVICE_ERRORS: Final = (
    ERROR_NOT_ON_STEP,
    ERROR_ENTRY_NOT_LOADED,
    ERROR_SETPOINT_NOT_BELOW_LIMIT,
    ERROR_SETPOINT_NOT_BELOW_ZONE_LIMIT,
)
