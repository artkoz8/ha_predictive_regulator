"""Shared fixtures of the Predictive Regulator tests."""

from typing import TYPE_CHECKING

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.predictive_regulator.const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry


@pytest.fixture()
def config_entry(hass: HomeAssistant) -> PredictiveRegulatorConfigEntry:
    """Return the empty entry of the integration, added to hass but not set up."""
    mock_entry = MockConfigEntry(domain=DOMAIN, title="Predictive Regulator", data={})  # type: ignore[misc]  # Any from HA API: MockConfigEntry.__init__(data=None, ...) without annotations
    mock_entry.add_to_hass(hass)
    entry: PredictiveRegulatorConfigEntry = mock_entry
    return entry
