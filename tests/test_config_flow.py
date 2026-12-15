"""Config flow: one empty entry, a second flow aborts."""

from typing import TYPE_CHECKING, TypedDict, cast

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType

from custom_components.predictive_regulator.const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry


class FlowOutcome(TypedDict, total=False):
    """Fields of a flow result the tests read, typed without Any."""

    type: FlowResultType
    title: str
    data: Mapping[str, object]
    reason: str
    result: PredictiveRegulatorConfigEntry


async def _start_user_flow(hass: HomeAssistant) -> FlowOutcome:
    """Start a flow from the UI and return its result with the fields narrowed."""
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})  # type: ignore[misc]  # Any from HA API: FlowManager.async_init(...) -> ConfigFlowResult, data: Mapping[str, Any]
    return cast("FlowOutcome", result)


async def test_user_flow_creates_single_empty_entry(hass: HomeAssistant) -> None:
    """The first flow creates a loaded, empty entry; the second aborts."""
    assert not hass.config_entries.async_has_entries(DOMAIN)

    result = await _start_user_flow(hass)
    await hass.async_block_till_done()

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "title" in result
    assert result["title"] == "Predictive Regulator"
    assert "data" in result
    assert result["data"] == {}
    assert "result" in result
    created = result["result"]
    assert created.domain == DOMAIN
    assert created.state is ConfigEntryState.LOADED
    assert created.runtime_data.cycle_count == 0

    second = await _start_user_flow(hass)
    await hass.async_block_till_done()

    assert "type" in second
    assert second["type"] is FlowResultType.ABORT
    assert "reason" in second
    assert second["reason"] == "single_instance_allowed"
    assert hass.config_entries.async_entry_ids() == [created.entry_id]
