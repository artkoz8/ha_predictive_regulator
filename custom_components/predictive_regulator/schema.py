"""Boundary between Home Assistant's untyped API and the typed integration.

Every value of a Home Assistant type that carries ``Any`` (flow results, entry
options, subentry data, the config entry of a flow, the data of a service call)
passes through this module and leaves it narrowed. ``cast`` keeps ``Any`` from
reaching the rest of the code: mypy does not report the operand of a cast, only its
result, so each result is cast to a type without ``Any``. This is the only module of
the integration that uses ``cast``.

The forms and the schemas of the service actions are built here too, from probatio,
which Home Assistant's API expects.
"""

from typing import TYPE_CHECKING, TypedDict, cast

import probatio
from homeassistant.helpers import selector

from .const import (
    CONF_SETPOINT,
    DOMAIN,
    SETPOINT_LIMITS,
    SETTING_STEP,
    SETTINGS_LIMITS,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.config_entries import ConfigSubentry, OptionsFlow
    from homeassistant.core import HomeAssistant, ServiceCall
    from homeassistant.data_entry_flow import FlowResultType

    from . import PredictiveRegulatorConfigEntry
    from .const import SettingLimits


class FlowStep(TypedDict, total=False):
    """Result of a flow step, as the integration sees it: no field is Any."""

    type: FlowResultType
    flow_id: str
    step_id: str
    errors: dict[str, str] | None
    title: str
    data: Mapping[str, object]
    reason: str


# --- Schemas -----------------------------------------------------------------


def _setting_selector(limits: SettingLimits) -> selector.NumberSelector:
    # The selector refuses values outside min and max before the step runs, but it
    # does not check the step: the step of the config only drives the UI.
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=limits.minimum,
            max=limits.maximum,
            step=SETTING_STEP,
            unit_of_measurement="°C",
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def options_schema() -> probatio.Schema:
    """Return the form of the regulator settings; values come as suggestions."""
    fields: dict[probatio.Marker, object] = {
        probatio.Required(key): _setting_selector(limits)
        for key, limits in SETTINGS_LIMITS.items()
    }
    return probatio.Schema(fields)


def set_setpoint_schema() -> probatio.Schema:
    """Return the schema of the action that changes the setpoint.

    It validates the value with the selector of the form, so both refuse the same
    range. The selector reads true and false as 1 and 0, which are outside it.
    """
    fields: dict[probatio.Marker, object] = {
        probatio.Required(CONF_SETPOINT): _setting_selector(SETPOINT_LIMITS)
    }
    return probatio.Schema(fields)


# --- Reading HA objects that carry Any ---------------------------------------


def entry_options(entry: PredictiveRegulatorConfigEntry) -> Mapping[str, object]:
    """Return the options of the entry as a read-only mapping of objects."""
    return cast("Mapping[str, object]", entry.options)


def subentry_data(subentry: ConfigSubentry) -> Mapping[str, object]:
    """Return the data of a subentry as a read-only mapping of objects."""
    return cast("Mapping[str, object]", subentry.data)


def options_flow_entry(flow: OptionsFlow) -> PredictiveRegulatorConfigEntry:
    """Return the entry of an options flow."""
    return cast("PredictiveRegulatorConfigEntry", flow.config_entry)


def loaded_entry(hass: HomeAssistant) -> PredictiveRegulatorConfigEntry | None:
    """Return the loaded entry of the integration, which allows one entry only."""
    entries = cast(
        "list[PredictiveRegulatorConfigEntry]",
        hass.config_entries.async_loaded_entries(DOMAIN),
    )
    return entries[0] if entries else None


def service_setpoint(call: ServiceCall) -> float:
    """Return the setpoint of a call that passed set_setpoint_schema."""
    return cast("Mapping[str, float]", call.data)[CONF_SETPOINT]


# --- Flow results ------------------------------------------------------------


def show_options_form(
    flow: OptionsFlow,
    schema: probatio.Schema,
    suggested: Mapping[str, object],
    errors: dict[str, str],
) -> FlowStep:
    """Show the options form filled with the suggested values."""
    filled = flow.add_suggested_values_to_schema(schema, suggested)
    return cast(
        "FlowStep",
        flow.async_show_form(step_id="init", data_schema=filled, errors=errors),
    )


def create_options(flow: OptionsFlow, data: Mapping[str, object]) -> FlowStep:
    """Finish the options flow; Home Assistant stores data as the entry options."""
    return cast("FlowStep", flow.async_create_entry(data=data))
