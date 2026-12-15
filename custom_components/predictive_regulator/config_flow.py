"""Config flow of the Predictive Regulator integration."""

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN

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
