"""Shared fixtures of the Predictive Regulator tests."""

from datetime import timedelta
from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol, TypedDict, cast

import pytest
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components import predictive_regulator as integration
from custom_components.predictive_regulator.const import (
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_OPEN_STATE,
    CONF_SETPOINT,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    SUBENTRY_CIRCUIT,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.registry import ValueEdit

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine, Mapping

    import probatio
    from freezegun.api import FrozenDateTimeFactory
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


# The device class of the entity of each kind of sensor.
_SENSOR_CLASSES = {
    "temperature_sensor": "temperature",
    "humidity_sensor": "humidity",
    "solar_sensor": "irradiance",
}


class Home:
    """A home with the entities of other integrations and the items of the regulator.

    Devices and entities go to the registries of Home Assistant, as their
    integrations would put them there; the states are what they report.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry: PredictiveRegulatorConfigEntry,
        freezer: FrozenDateTimeFactory,
    ) -> None:
        self._hass = hass
        self._freezer = freezer
        self.entry = entry
        self._integrations: dict[str, MockConfigEntry] = {}

    # --- What other integrations have ----------------------------------------

    def _integration(self, domain: str) -> MockConfigEntry:
        """Return the config entry of another integration, added once."""
        if domain not in self._integrations:
            entry = MockConfigEntry(domain=domain)
            entry.add_to_hass(self._hass)
            self._integrations[domain] = entry
        return self._integrations[domain]

    def device(
        self, name: str, *, parent: str | None = None, integration: str = "zigbee"
    ) -> str:
        """Return the id of a device, a child one when parent is given."""
        registry = dr.async_get(self._hass)
        entry_id = self._integration(integration).entry_id
        identifiers = {(integration, name)}
        if parent is None:
            return registry.async_get_or_create(
                config_entry_id=entry_id, identifiers=identifiers
            ).id
        return registry.async_get_or_create_child(
            config_entry_id=entry_id,
            identifiers=identifiers,
            parent_device_id=parent,
        ).id

    def entity(
        self,
        entity_id: str,
        device_class: str | None = None,
        *,
        device: str | None = None,
        integration: str = "zigbee",
        disabled: bool = False,
    ) -> None:
        """Register an entity, of a device when device is given."""
        domain, object_id = entity_id.split(".")
        registered = er.async_get(self._hass).async_get_or_create(
            domain,
            integration,
            object_id,
            suggested_object_id=object_id,
            original_device_class=device_class,
            config_entry=self._integration(integration),
            device_id=device,
            disabled_by=er.RegistryEntryDisabler.USER if disabled else None,
        )
        assert registered.entity_id == entity_id

    def report(self, entity_id: str, value: str, unit: str | None = None) -> None:
        """Let the entity report a state now, also the one it has already."""
        attributes: dict[str, object] = {}
        if unit is not None:
            attributes["unit_of_measurement"] = unit
        self._hass.states.async_set(entity_id, value, attributes)

    # --- The items of the regulator -------------------------------------------

    def add(
        self,
        subentry_id: str,
        subentry_type: str,
        data: dict[str, object],
        title: str | None = None,
    ) -> None:
        """Add a subentry; its title is its id unless given."""
        stored: MappingProxyType[str, object] = MappingProxyType(data)
        subentry = ConfigSubentry(
            data=stored,
            subentry_id=subentry_id,
            subentry_type=subentry_type,
            title=subentry_id if title is None else title,
            unique_id=None,
        )
        assert self._hass.config_entries.async_add_subentry(self.entry, subentry)

    def sensor(
        self,
        subentry_id: str,
        *,
        kind: str = "temperature_sensor",
        device: str | None = None,
        deviceless: bool = False,
        title: str | None = None,
    ) -> str:
        """Add a sensor of the regulator with its entity; return the entity_id.

        The entity gets a device of its own unless device is given or it is to
        have none. The title of the sensor is its id unless given.
        """
        entity_id = f"sensor.{subentry_id}"
        if device is None and not deviceless:
            device = self.device(subentry_id)
        self.entity(entity_id, _SENSOR_CLASSES[kind], device=device)
        self.add(
            subentry_id,
            SUBENTRY_DEVICE,
            {CONF_KIND: kind, CONF_ENTITY_ID: entity_id},
            title=title,
        )
        return entity_id

    def switch(self, subentry_id: str) -> str:
        """Add a valve switch of the regulator; return the entity_id."""
        entity_id = f"switch.{subentry_id}"
        self.entity(entity_id, device=self.device(subentry_id))
        data: dict[str, object] = {
            CONF_KIND: "valve_switch",
            CONF_ENTITY_ID: entity_id,
            CONF_OPEN_STATE: "off",
        }
        self.add(subentry_id, SUBENTRY_DEVICE, data)
        return entity_id

    @staticmethod
    def source_list(key: str, *device_ids: str) -> dict[str, object]:
        """Return a source list in its stored form."""
        entries = [{"kind": "sensor", "device_id": item} for item in device_ids]
        return {key: entries}

    def circuit(self, subentry_id: str, *water: str) -> None:
        """Add a heating circuit with its list of the water temperature."""
        data = self.source_list("water_sources", *water)
        self.add(subentry_id, SUBENTRY_CIRCUIT, data)

    def zone(self, subentry_id: str, circuit_id: str, *floor: str) -> None:
        """Add a zone with its list of the floor temperature."""
        data = self.source_list("floor_sources", *floor)
        data["circuit_id"] = circuit_id
        self.add(subentry_id, SUBENTRY_ZONE, data)

    def room(self, subentry_id: str, zone_id: str, *device_ids: str) -> None:
        """Add a room of a zone."""
        data: dict[str, object] = {"zone_id": zone_id, "device_ids": [*device_ids]}
        self.add(subentry_id, SUBENTRY_ROOM, data)

    def home_lists(
        self, *, outdoor: tuple[str, ...] = (), solar: tuple[str, ...] = ()
    ) -> None:
        """Store the source lists of the home in the options."""
        options: dict[str, object] = {}
        options |= self.source_list("outdoor_sources", *outdoor)
        options |= self.source_list("solar_sources", *solar)
        self._hass.config_entries.async_update_entry(self.entry, options=options)

    # --- Time ------------------------------------------------------------------

    async def setup(self) -> None:
        """Set the entry up with what was added."""
        assert await self._hass.config_entries.async_setup(self.entry.entry_id)
        await self._hass.async_block_till_done()

    async def reload(self) -> None:
        """Set the entry up again, as after a change of the configuration."""
        assert await self._hass.config_entries.async_reload(self.entry.entry_id)
        await self._hass.async_block_till_done()

    async def cycle(self, after: timedelta = timedelta(minutes=5)) -> None:
        """Move the clock and run what became due; by default one cycle later."""
        self._freezer.tick(after)
        async_fire_time_changed(self._hass)
        await self._hass.async_block_till_done()


@pytest.fixture()
def home(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> Home:
    """Return a home with no item yet, on an entry that is not set up."""
    return Home(hass, config_entry, freezer)
