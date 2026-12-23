"""Shared fixtures of the Predictive Regulator tests."""

from typing import TYPE_CHECKING, cast

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components import predictive_regulator as integration
from custom_components.predictive_regulator.const import (
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_SETPOINT,
    DOMAIN,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry

type AddEntry = Callable[[dict[str, object]], PredictiveRegulatorConfigEntry]


@pytest.fixture()
def config_entry(hass: HomeAssistant) -> PredictiveRegulatorConfigEntry:
    """Return the empty entry of the integration, added to hass but not set up."""
    mock_entry = MockConfigEntry(domain=DOMAIN, title="Predictive Regulator", data={})  # type: ignore[misc]  # Any from HA API: MockConfigEntry.__init__(data=None, ...) without annotations
    mock_entry.add_to_hass(hass)
    entry: PredictiveRegulatorConfigEntry = mock_entry
    return entry


@pytest.fixture()
def add_entry(hass: HomeAssistant) -> AddEntry:
    """Return a function that adds an entry with the given options to hass."""

    def _add(options: dict[str, object]) -> PredictiveRegulatorConfigEntry:
        # Typed variables, not literals: a dict literal passed to Mapping[str, Any]
        # would be inferred as dict[Any, Any].
        data: dict[str, object] = {}
        mock_entry = MockConfigEntry(
            domain=DOMAIN, title="Predictive Regulator", data=data, options=options
        )
        mock_entry.add_to_hass(hass)
        entry: PredictiveRegulatorConfigEntry = mock_entry
        return entry

    return _add


@pytest.fixture()
def setups(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Return a list that grows by one at every setup of the entry.

    Home Assistant looks the function up in the module at each setup, so it calls
    the wrapper.
    """
    started: list[str] = []
    setup_entry = cast(
        "Callable[[HomeAssistant, PredictiveRegulatorConfigEntry], Awaitable[None]]",
        integration.async_setup_entry,
    )

    async def _counted(
        hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
    ) -> None:
        started.append(entry.entry_id)
        await setup_entry(hass, entry)

    monkeypatch.setattr(integration, "async_setup_entry", _counted)
    return started


@pytest.fixture()
def config_entry_with_options(add_entry: AddEntry) -> PredictiveRegulatorConfigEntry:
    """Return an entry with stored settings, added to hass but not set up.

    Each value differs from its default (23.5, -1.0, +1.0) and the bounds are
    asymmetric, so reading a default, or one bound for both, gives another result.
    """
    options: dict[str, object] = {
        CONF_SETPOINT: 21.0,
        CONF_OFFSET_LOWER: -0.5,
        CONF_OFFSET_UPPER: 1.5,
    }
    return add_entry(options)
