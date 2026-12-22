"""The Predictive Regulator integration."""

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from awesomeversion import AwesomeVersion
from homeassistant import const as ha_const
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import (
    ServiceValidationError,
    Unauthorized,
    UnknownUser,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval

from . import schema
from .const import (
    CONF_SETPOINT,
    CYCLE_INTERVAL,
    DOMAIN,
    ERROR_ENTRY_NOT_LOADED,
    ERROR_INVALID_STORED_OFFSETS,
    ERROR_NOT_ON_STEP,
    ISSUE_UNSUPPORTED_HA_VERSION,
    MIN_HA_VERSION,
    SERVICE_SET_SETPOINT,
)
from .installation import (
    InvalidSettings,
    RegistryEntity,
    SubentryRecord,
    build_model,
    settings_options,
    settings_with_setpoint,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from homeassistant.core import HomeAssistant, ServiceCall

    from .models import InstallationModel

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)  # type: ignore[misc]  # Any from HA API: config_entry_only_config_schema(domain: str) -> Callable[[dict], dict]


@dataclass(slots=True)
class RuntimeData:
    """State of a loaded config entry, kept in memory only."""

    # Frozen; a change of the configuration reloads the entry with a new model.
    model: InstallationModel
    cycle_count: int = 0
    last_cycle_at: datetime | None = None


type PredictiveRegulatorConfigEntry = ConfigEntry[RuntimeData]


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
    changed = settings_with_setpoint(
        schema.entry_options(entry), schema.service_setpoint(call)
    )
    if isinstance(changed, InvalidSettings):
        # The schema refuses a setpoint out of range, so only its step is left. Any
        # other key is a damaged stored bound, which no setpoint would repair.
        only_setpoint = changed.keys == (CONF_SETPOINT,)
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key=(
                ERROR_NOT_ON_STEP if only_setpoint else ERROR_INVALID_STORED_OFFSETS
            ),
        )
    options = settings_options(changed)
    call.hass.config_entries.async_update_entry(entry, options=options)


async def async_setup_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Build the installation model, then start the control cycle."""
    subentries = [
        SubentryRecord(
            subentry_id=subentry.subentry_id,
            subentry_type=subentry.subentry_type,
            title=subentry.title,
            data=schema.subentry_data(subentry),
        )
        for subentry in entry.subentries.values()
    ]
    # No configured item refers to an entity yet, so the registry view is empty.
    registry_view: dict[str, RegistryEntity] = {}
    model = build_model(subentries, schema.entry_options(entry), registry_view)
    runtime = RuntimeData(model=model)
    entry.runtime_data = runtime
    # Adding, changing or removing a subentry and storing the options all fire the
    # update listeners, so one listener reloads the entry after every change.
    entry.async_on_unload(entry.add_update_listener(_async_reload_on_update))

    async def _async_run_cycle(now: datetime) -> None:
        runtime.cycle_count += 1
        runtime.last_cycle_at = now
        _LOGGER.debug("Cycle %d ran at %s", runtime.cycle_count, now.isoformat())

    entry.async_on_unload(
        async_track_time_interval(
            hass, _async_run_cycle, CYCLE_INTERVAL, name=f"{DOMAIN} cycle"
        )
    )


async def _async_reload_on_update(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Schedule a reload, so that the new configuration builds a new model."""
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Unload the entry; Home Assistant cancels the cycle registered for unload."""
