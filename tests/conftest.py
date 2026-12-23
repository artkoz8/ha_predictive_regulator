"""Shared fixtures of the Predictive Regulator tests."""

from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol, TypedDict, cast

import pytest
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from pytest_homeassistant.common import MockConfigEntry

from custom_components import predictive_regulator as integration
from custom_components.predictive_regulator.const import (
    CONF_SETPOINT,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.registry import ValueEdit

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine, Mapping

    import probatio
    from homeassistant.core import HomeAssistant
    from homeassistant.data_entry_flow import FlowResultType

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from custom_components.predictive_regulator.registry import ParameterEdit

type AddEntry = Callable[[dict[str, object]], PredictiveRegulatorConfigEntry]


@pytest.fixture()
def config_entry(hass: HomeAssistant) -> PredictiveRegulatorConfigEntry:
    """Return the empty entry of the integration, added to hass but not set up."""
    # A typed variable: a dict literal would be inferred as dict[Any, Any].
    data: dict[str, object] = {}
    mock_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Predictive Regulator",
        data=data,
        minor_version=ENTRY_MINOR_VERSION,
    )
    mock_entry.add_to_hass(hass)
    entry: PredictiveRegulatorConfigEntry = mock_entry
    return entry


@pytest.fixture()
def add_entry(hass: HomeAssistant) -> AddEntry:
    """Return a function that adds an entry with the given options to hass.

    The entry is of the current version, so its setup migrates nothing.
    """

    def _add(options: dict[str, object]) -> PredictiveRegulatorConfigEntry:
        # Typed variables, not literals: a dict literal passed to Mapping[str, Any]
        # would be inferred as dict[Any, Any].
        data: dict[str, object] = {}
        mock_entry = MockConfigEntry(
            domain=DOMAIN,
            title="Predictive Regulator",
            data=data,
            options=options,
            minor_version=ENTRY_MINOR_VERSION,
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
    """Return an entry with a stored setpoint, added to hass but not set up.

    It differs from the default 23.5, so reading the default gives another result.
    """
    options: dict[str, object] = {CONF_SETPOINT: 21.0}
    return add_entry(options)


class FlowOutcome(TypedDict, total=False):
    """Fields of a flow result the tests read, typed without Any."""

    type: FlowResultType
    flow_id: str
    step_id: str
    data_schema: probatio.Schema
    errors: dict[str, str] | None
    description_placeholders: Mapping[str, str] | None
    menu_options: list[str]
    reason: str
    data: Mapping[str, object]


class SchemaMarker(Protocol):
    """The fields of a probatio marker the tests read, typed without Any."""

    schema: object
    description: object


class Configure:
    """Drive "Configure" and prepare what it works on."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass

    async def load(self, entry: PredictiveRegulatorConfigEntry) -> None:
        """Set the entry up, unless it is loaded already."""
        if entry.state is ConfigEntryState.LOADED:
            return
        assert await self._hass.config_entries.async_setup(entry.entry_id)
        await self._hass.async_block_till_done()

    # A cast of the un-awaited call keeps the Any of HA's result type out of the test:
    # mypy does not report the operand of a cast.
    async def start(self, entry_id: str) -> FlowOutcome:
        """Start the flow, as the button of the integration page does."""
        return await cast(
            "Coroutine[object, object, FlowOutcome]",
            self._hass.config_entries.options.async_init(entry_id),
        )

    async def submit(
        self, result: FlowOutcome, user_input: dict[str, object]
    ) -> FlowOutcome:
        """Send the input to the current step and let HA finish its work."""
        assert "flow_id" in result
        options = self._hass.config_entries.options
        outcome = await cast(
            "Coroutine[object, object, FlowOutcome]",
            options.async_configure(result["flow_id"], user_input),
        )
        await self._hass.async_block_till_done()
        return outcome

    async def choose(self, menu: FlowOutcome, step_id: str) -> FlowOutcome:
        """Pick an entry of a menu."""
        return await self.submit(menu, {"next_step_id": step_id})

    async def open_step(self, entry_id: str, *steps: str) -> FlowOutcome:
        """Start the flow and walk the menus down to the last step."""
        result = await self.start(entry_id)
        for step_id in steps:
            result = await self.choose(result, step_id)
        return result

    def suggested_values(self, form: FlowOutcome) -> dict[str, object]:
        """Return the value the form shows in each filled field, by field name."""
        assert "data_schema" in form
        fields = cast("Mapping[object, object]", form["data_schema"].schema)
        values: dict[str, object] = {}
        # Every key of a form schema is a probatio marker; its schema is the name.
        for marker in cast("list[SchemaMarker]", list(fields)):
            name = marker.schema
            assert isinstance(name, str)
            description = cast("Mapping[str, object] | None", marker.description)
            # An empty field, which only the form of a zone has.
            if description is None:
                continue
            assert "suggested_value" in description
            values[name] = description["suggested_value"]
        return values

    def stored_options(
        self, entry: PredictiveRegulatorConfigEntry
    ) -> Mapping[str, object]:
        """Return the options of the entry."""
        return cast("Mapping[str, object]", entry.options)

    async def add_zone(self, entry: PredictiveRegulatorConfigEntry, title: str) -> str:
        """Add a zone without a circuit, so the model leaves it out; return its id.

        A loaded entry reloads after it.
        """
        # A typed variable: built in the call, the proxy would be inferred with Any.
        data: MappingProxyType[str, object] = MappingProxyType({})
        zone = ConfigSubentry(
            data=data, subentry_type=SUBENTRY_ZONE, title=title, unique_id=None
        )
        assert self._hass.config_entries.async_add_subentry(entry, zone)
        await self._hass.async_block_till_done()
        return zone.subentry_id

    async def write(
        self,
        entry: PredictiveRegulatorConfigEntry,
        *edits: ParameterEdit,
        zone_id: str | None = None,
    ) -> None:
        """Change the registry past the forms."""
        zone_ids = [
            item.subentry_id
            for item in entry.subentries.values()
            if item.subentry_type == SUBENTRY_ZONE
        ]
        registry = entry.runtime_data.parameters
        rejection = await registry.async_change_by_administrator(
            list(edits),
            zone_id=zone_id,
            # The lowest setpoint, so that no safety limit is refused here.
            setpoint=18.0,
            zone_ids=zone_ids,
        )
        assert rejection is None, rejection

    async def set_safety_limit(
        self,
        entry: PredictiveRegulatorConfigEntry,
        limit: float,
        zone_id: str | None = None,
    ) -> None:
        """Store a safety limit of the home, or of a zone."""
        await self.write(entry, ValueEdit("safety_limit", limit), zone_id=zone_id)


@pytest.fixture()
def configure(hass: HomeAssistant) -> Configure:
    """Return the driver of "Configure"."""
    return Configure(hass)
