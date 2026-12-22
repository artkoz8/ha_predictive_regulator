"""Config flow and options flow of the Predictive Regulator integration."""

from typing import TYPE_CHECKING

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)

from . import schema
from .const import DOMAIN, ERROR_NOT_ON_STEP
from .installation import DEFAULT_SETTINGS, read_settings, settings_options
from .models import RegulatorSettings

if TYPE_CHECKING:
    from collections.abc import Mapping


class PredictiveRegulatorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single, empty config entry.

    The manifest allows one entry only, so Home Assistant aborts a second flow.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: Mapping[str, object] | None = None
    ) -> ConfigFlowResult:
        """Create the entry without asking anything."""
        return self.async_create_entry(title="Predictive Regulator", data={})  # type: ignore[misc]  # Any from HA API: ConfigFlow.async_create_entry(data: Mapping[str, Any]) -> ConfigFlowResult

    # Home Assistant calls the hook directly, not as a job, so it needs no @callback;
    # the decorator's own type carries Any.
    @staticmethod
    def async_get_options_flow(config_entry: ConfigEntry[object]) -> OptionsFlow:
        """Return the flow of the regulator settings."""
        return PredictiveRegulatorOptionsFlow()


class PredictiveRegulatorOptionsFlow(OptionsFlow):
    """Change the setpoint and the bounds of the comfort correction.

    Storing the options fires the update listener of the entry, which reloads it.
    """

    async def async_step_init(
        self, user_input: Mapping[str, object] | None = None
    ) -> schema.FlowStep:
        """Show the current settings and store the entered ones."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entered = read_settings(user_input)
            if isinstance(entered, RegulatorSettings):
                return schema.create_options(self, settings_options(entered))
            # The selectors refuse a wrong type or range before this step runs, so
            # a value is refused here for being off the step. The one exception is
            # NaN, which passes their range check and gets the same error.
            errors = dict.fromkeys(entered.keys, ERROR_NOT_ON_STEP)
            return schema.show_options_form(
                self, schema.options_schema(), user_input, errors
            )
        stored = read_settings(schema.entry_options(schema.options_flow_entry(self)))
        current = stored if isinstance(stored, RegulatorSettings) else DEFAULT_SETTINGS
        return schema.show_options_form(
            self, schema.options_schema(), settings_options(current), errors
        )
