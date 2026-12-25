"""Forms of the items of the installation, through hass.config_entries.subentries."""

from datetime import timedelta
from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol, TypedDict, cast

import pytest
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntryState,
    ConfigSubentry,
    SubentryFlowContext,
)
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.predictive_regulator.config_flow import (
    PredictiveRegulatorConfigFlow,
)
from custom_components.predictive_regulator.const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    DOMAIN,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_TYPES,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.inputs import InputId, Quantity
from custom_components.predictive_regulator.models import (
    Circuit,
    Coupling,
    Device,
    DeviceKind,
    Exclusion,
    ExclusionReason,
    ItemKind,
    OpenState,
    Reference,
    Room,
    Zone,
)
from custom_components.predictive_regulator.parameters import PARAMETERS

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping

    import probatio
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from custom_components.predictive_regulator.models import InstallationModel

VALVE = DeviceKind.VALVE_SWITCH.value
TEMPERATURE = DeviceKind.TEMPERATURE_SENSOR.value
HUMIDITY = DeviceKind.HUMIDITY_SENSOR.value
SOLAR = DeviceKind.SOLAR_SENSOR.value

# The interval of the cycle of an entry with no own parameters.
CYCLE = timedelta(minutes=PARAMETERS["cycle_interval"].default)


class FlowOutcome(TypedDict, total=False):
    """Fields of a flow result the tests read, typed without Any."""

    type: FlowResultType
    flow_id: str
    step_id: str
    reason: str
    translation_domain: str | None
    errors: dict[str, str] | None
    data_schema: probatio.Schema


class SchemaMarker(Protocol):
    """The fields of a probatio marker the tests read, typed without Any."""

    schema: object
    description: object


class SchemaErrors(Protocol):
    """The field of InvalidData the tests read, typed without Any."""

    schema_errors: dict[str, object]


class SchemaSelector(Protocol):
    """The field of a selector the tests read, typed without Any."""

    config: Mapping[str, object]


class SocketClient(Protocol):
    """The methods of the websocket test client the tests call."""

    async def send_json_auto_id(self, data: dict[str, object]) -> None: ...

    async def receive_json(self) -> object: ...


class HttpResponse(Protocol):
    """The parts of a response of the HTTP test client the tests read."""

    status: int

    async def json(self) -> object: ...


class HttpClient(Protocol):
    """The method of the HTTP test client the tests call."""

    async def post(self, path: str, *, json: dict[str, object]) -> HttpResponse: ...


# InvalidData.__init__ takes Any, so the class object itself is an Any expression.
INVALID_DATA = cast("type[Exception]", InvalidData)


@pytest.fixture()
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Use a temporary config directory: the config component writes files into it."""
    return hass_tmp_config_dir


@pytest.fixture()
async def entry(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> PredictiveRegulatorConfigEntry:
    """Return the loaded entry of the integration, with no items."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


# --- Driving the flows ------------------------------------------------------------


# A cast of the un-awaited call keeps the Any of HA's result type out of the test:
# mypy does not report the operand of a cast.
async def _start(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    subentry_id: str | None = None,
) -> FlowOutcome:
    """Open the add form of a type, or the change form of the given item."""
    context: SubentryFlowContext = {"source": SOURCE_USER}
    if subentry_id is not None:
        context = {"source": SOURCE_RECONFIGURE, "subentry_id": subentry_id}
    return await cast(
        "Coroutine[object, object, FlowOutcome]",
        hass.config_entries.subentries.async_init(
            (entry.entry_id, subentry_type), context=context
        ),
    )


async def _submit(
    hass: HomeAssistant, form: FlowOutcome, user_input: dict[str, object]
) -> FlowOutcome:
    assert "flow_id" in form
    result = await cast(
        "Coroutine[object, object, FlowOutcome]",
        hass.config_entries.subentries.async_configure(form["flow_id"], user_input),
    )
    await hass.async_block_till_done()
    return result


def _assert_form(form: FlowOutcome, step_id: str, errors: dict[str, str]) -> None:
    assert "type" in form
    assert form["type"] is FlowResultType.FORM
    assert "step_id" in form
    assert form["step_id"] == step_id
    assert "errors" in form
    assert form["errors"] == errors


def _assert_abort(result: FlowOutcome, reason: str) -> None:
    """The flow ended with the reason, shown in the text of the integration."""
    assert "type" in result
    assert result["type"] is FlowResultType.ABORT
    assert "reason" in result
    assert result["reason"] == reason
    # With a domain, the UI takes the text of that domain instead.
    assert result.get("translation_domain") is None


def _assert_created(result: FlowOutcome) -> None:
    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY


def _suggested_values(form: FlowOutcome) -> dict[str, object]:
    """Return the value the form shows in each filled field, by field name."""
    assert "data_schema" in form
    fields = cast("Mapping[object, object]", form["data_schema"].schema)
    values: dict[str, object] = {}
    for marker in cast("list[SchemaMarker]", list(fields)):
        name = marker.schema
        assert isinstance(name, str)
        description = cast("Mapping[str, object] | None", marker.description)
        if description is not None and "suggested_value" in description:
            values[name] = description["suggested_value"]
    return values


def _selector_config(form: FlowOutcome, field: str) -> Mapping[str, object]:
    """Return what the selector of a field tells the UI to offer."""
    assert "data_schema" in form
    fields = cast("Mapping[object, SchemaSelector]", form["data_schema"].schema)
    return fields[field].config


async def _schema_errors(
    hass: HomeAssistant, form: FlowOutcome, user_input: dict[str, object]
) -> dict[str, object]:
    """Submit input the schema of the form refuses and return its errors.

    They are keyed by field; an input with a key the form does not have is reported
    under "base", with the key in the message.
    """
    with pytest.raises(INVALID_DATA) as raised:
        await _submit(hass, form, user_input)
    return cast("SchemaErrors", raised.value).schema_errors


async def _assert_field_not_taken(
    hass: HomeAssistant,
    form: FlowOutcome,
    user_input: dict[str, object],
    field: str,
) -> None:
    """The form refuses the input because it has no such field."""
    errors = await _schema_errors(hass, form, user_input)
    assert list(errors) == ["base"]
    assert f"'{field}'" in str(errors["base"])


# --- Items of the entry -----------------------------------------------------------


def _items(
    entry: PredictiveRegulatorConfigEntry, subentry_type: str
) -> list[ConfigSubentry]:
    return [
        item
        for item in entry.subentries.values()
        if item.subentry_type == subentry_type
    ]


def _titles(entry: PredictiveRegulatorConfigEntry, subentry_type: str) -> list[str]:
    return [item.title for item in _items(entry, subentry_type)]


def _item(
    entry: PredictiveRegulatorConfigEntry, subentry_type: str, title: str
) -> ConfigSubentry:
    found = [item for item in _items(entry, subentry_type) if item.title == title]
    assert len(found) == 1
    return found[0]


def _data(item: ConfigSubentry) -> Mapping[str, object]:
    return cast("Mapping[str, object]", item.data)


def _model(entry: PredictiveRegulatorConfigEntry) -> InstallationModel:
    return entry.runtime_data.model


async def _add_circuit(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, name: str
) -> str:
    form = await _start(hass, entry, SUBENTRY_CIRCUIT)
    _assert_created(await _submit(hass, form, {CONF_NAME: name}))
    return _item(entry, SUBENTRY_CIRCUIT, name.strip()).subentry_id


async def _add_zone(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    name: str,
    circuit_id: str,
) -> str:
    form = await _start(hass, entry, SUBENTRY_ZONE)
    user_input: dict[str, object] = {CONF_NAME: name, CONF_CIRCUIT_ID: circuit_id}
    _assert_created(await _submit(hass, form, user_input))
    return _item(entry, SUBENTRY_ZONE, name.strip()).subentry_id


async def _device_form(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, kind: str
) -> FlowOutcome:
    """Open the add form of a device and choose its kind."""
    first = await _start(hass, entry, SUBENTRY_DEVICE)
    _assert_form(first, "user", {})
    form = await _submit(hass, first, {CONF_KIND: kind})
    _assert_form(form, "entity", {})
    return form


def _device_input(
    name: str, entity_id: str, open_state: str | None = None
) -> dict[str, object]:
    user_input: dict[str, object] = {CONF_NAME: name, CONF_ENTITY_ID: entity_id}
    if open_state is not None:
        user_input[CONF_OPEN_STATE] = open_state
    return user_input


async def _add_device(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    kind: str,
    name: str,
    entity_id: str,
    open_state: str | None = None,
) -> str:
    form = await _device_form(hass, entry, kind)
    user_input = _device_input(name, entity_id, open_state)
    _assert_created(await _submit(hass, form, user_input))
    return _item(entry, SUBENTRY_DEVICE, name.strip()).subentry_id


def _register(
    hass: HomeAssistant,
    entity_id: str,
    device_class: str | None = None,
    *,
    disabled_by: er.RegistryEntryDisabler | None = None,
    hidden: bool = False,
) -> str:
    """Add an entity to the registry and return its UUID."""
    domain, object_id = entity_id.split(".")
    registered = er.async_get(hass).async_get_or_create(
        domain,
        "test",
        object_id,
        suggested_object_id=object_id,
        original_device_class=device_class,
        disabled_by=disabled_by,
        hidden_by=er.RegistryEntryHider.USER if hidden else None,
    )
    assert registered.entity_id == entity_id
    return registered.id


def _room_input(name: str, zone_id: str, *device_ids: str) -> dict[str, object]:
    return {
        CONF_NAME: name,
        CONF_ZONE_ID: zone_id,
        CONF_DEVICE_IDS: list(device_ids),
    }


async def _add_room(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    name: str,
    zone_id: str,
    *device_ids: str,
) -> str:
    form = await _start(hass, entry, SUBENTRY_ROOM)
    user_input = _room_input(name, zone_id, *device_ids)
    _assert_created(await _submit(hass, form, user_input))
    return _item(entry, SUBENTRY_ROOM, name.strip()).subentry_id


async def _add_switch(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    name: str,
    open_state: str = "on",
) -> str:
    """Add a valve switch device with a switch entity of its own."""
    entity_id = f"switch.{name.lower()}"
    _register(hass, entity_id)
    return await _add_device(hass, entry, VALVE, name, entity_id, open_state)


async def _add_sensor(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    name: str,
    kind: str = TEMPERATURE,
) -> str:
    """Add a sensor device with a sensor entity of its own."""
    entity_id = f"sensor.{name.lower()}"
    _register(hass, entity_id, "temperature" if kind == TEMPERATURE else "humidity")
    return await _add_device(hass, entry, kind, name, entity_id)


async def _add_zones(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, *names: str
) -> list[str]:
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    return [await _add_zone(hass, entry, name, circuit_id) for name in names]


def _coupling_input(zone_a: str, zone_b: str) -> dict[str, object]:
    return {CONF_ZONE_A: zone_a, CONF_ZONE_B: zone_b}


async def _add_coupling(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    zone_a: str,
    zone_b: str,
) -> str:
    known = {item.subentry_id for item in _items(entry, SUBENTRY_COUPLING)}
    form = await _start(hass, entry, SUBENTRY_COUPLING)
    _assert_created(await _submit(hass, form, _coupling_input(zone_a, zone_b)))
    added = [
        item.subentry_id
        for item in _items(entry, SUBENTRY_COUPLING)
        if item.subentry_id not in known
    ]
    assert len(added) == 1
    return added[0]


async def _remove(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, subentry_id: str
) -> None:
    assert hass.config_entries.async_remove_subentry(entry, subentry_id)
    await hass.async_block_till_done()


def _zone_of(entry: PredictiveRegulatorConfigEntry, zone_id: str) -> Zone:
    found = [zone for zone in _model(entry).zones if zone.subentry_id == zone_id]
    assert len(found) == 1
    return found[0]


# --- Circuits and zones (rule N1) -------------------------------------------------


async def test_added_circuit_and_zone_are_in_the_model(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The zone refers to its circuit by subentry_id; neither has a unique_id."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    zone_id = await _add_zone(hass, entry, "Day", circuit_id)

    assert dict(_data(_item(entry, SUBENTRY_CIRCUIT, "Ground floor"))) == {}
    zone = _item(entry, SUBENTRY_ZONE, "Day")
    assert dict(_data(zone)) == {CONF_CIRCUIT_ID: circuit_id}
    assert [item.unique_id for item in entry.subentries.values()] == [None, None]
    model = _model(entry)
    assert model.circuits == (Circuit(circuit_id, "Ground floor"),)
    assert model.zones == (Zone(zone_id, "Day", circuit_id),)
    assert model.exclusions == ()


@pytest.mark.parametrize(
    ("first", "second"),
    [("Parter", " parter "), ("Ground Floor", "ground   FLOOR")],
)
@pytest.mark.parametrize(
    "subentry_type",
    [SUBENTRY_CIRCUIT, SUBENTRY_ZONE, SUBENTRY_DEVICE, SUBENTRY_ROOM],
)
async def test_name_of_another_item_of_the_type_is_refused(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    first: str,
    second: str,
) -> None:
    """Case and spaces do not tell names apart; nothing is stored."""
    circuit_id = await _add_circuit(hass, entry, "Circuit")
    _register(hass, "switch.one")
    _register(hass, "switch.two")
    if subentry_type == SUBENTRY_CIRCUIT:
        await _add_circuit(hass, entry, first)
        form = await _start(hass, entry, SUBENTRY_CIRCUIT)
        user_input: dict[str, object] = {CONF_NAME: second}
        step_id = "user"
    elif subentry_type == SUBENTRY_ZONE:
        await _add_zone(hass, entry, first, circuit_id)
        form = await _start(hass, entry, SUBENTRY_ZONE)
        user_input = {CONF_NAME: second, CONF_CIRCUIT_ID: circuit_id}
        step_id = "user"
    elif subentry_type == SUBENTRY_ROOM:
        zone_id = await _add_zone(hass, entry, "Zone", circuit_id)
        await _add_room(hass, entry, first, zone_id)
        form = await _start(hass, entry, SUBENTRY_ROOM)
        user_input = _room_input(second, zone_id)
        step_id = "user"
    else:
        await _add_device(hass, entry, VALVE, first, "switch.one", "on")
        form = await _device_form(hass, entry, VALVE)
        user_input = _device_input(second, "switch.two", "on")
        step_id = "entity"
    titles = _titles(entry, subentry_type)

    result = await _submit(hass, form, user_input)

    _assert_form(result, step_id, {CONF_NAME: "duplicate_name"})
    assert _titles(entry, subentry_type) == titles
    # The entered values stay in the form.
    assert _suggested_values(result)[CONF_NAME] == second


async def test_same_name_in_another_type_is_accepted(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Names are unique within one type only."""
    _register(hass, "switch.one")
    circuit_id = await _add_circuit(hass, entry, "Parter")
    zone_id = await _add_zone(hass, entry, "Parter", circuit_id)
    await _add_device(hass, entry, VALVE, "Parter", "switch.one", "on")
    await _add_room(hass, entry, "Parter", zone_id)

    assert [item.title for item in entry.subentries.values()] == ["Parter"] * 4


@pytest.mark.parametrize("name", ["", "   "])
async def test_name_without_characters_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, name: str
) -> None:
    """An item with no visible name is not stored."""
    form = await _start(hass, entry, SUBENTRY_CIRCUIT)

    result = await _submit(hass, form, {CONF_NAME: name})

    _assert_form(result, "user", {CONF_NAME: "name_required"})
    assert _items(entry, SUBENTRY_CIRCUIT) == []


async def test_name_is_stored_without_spaces_at_the_ends(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The title is the entered name, trimmed."""
    await _add_circuit(hass, entry, "  Ground floor ")

    assert _titles(entry, SUBENTRY_CIRCUIT) == ["Ground floor"]


async def test_change_of_a_circuit_shows_its_name_and_trims_the_new_one(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The change form starts from the title and stores the new one trimmed."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    form = await _start(hass, entry, SUBENTRY_CIRCUIT, circuit_id)
    assert _suggested_values(form) == {CONF_NAME: "Ground floor"}

    result = await _submit(hass, form, {CONF_NAME: " Downstairs "})

    _assert_abort(result, "reconfigure_successful")
    assert _titles(entry, SUBENTRY_CIRCUIT) == ["Downstairs"]


async def test_items_keep_their_own_names_when_changed(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The changed item is not a duplicate of itself."""
    _register(hass, "switch.one")
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    zone_id = await _add_zone(hass, entry, "Day", circuit_id)
    device_id = await _add_device(hass, entry, VALVE, "Valve", "switch.one", "off")
    room_id = await _add_room(hass, entry, "Hall", zone_id, device_id)
    circuit_input: dict[str, object] = {CONF_NAME: "Ground floor"}
    zone_input: dict[str, object] = {CONF_NAME: "DAY", CONF_CIRCUIT_ID: circuit_id}

    for subentry_type, subentry_id, user_input in (
        (SUBENTRY_CIRCUIT, circuit_id, circuit_input),
        (SUBENTRY_ZONE, zone_id, zone_input),
        (SUBENTRY_DEVICE, device_id, _device_input("Valve", "switch.one", "off")),
        (SUBENTRY_ROOM, room_id, _room_input("hall", zone_id, device_id)),
    ):
        form = await _start(hass, entry, subentry_type, subentry_id)
        _assert_form(form, "reconfigure", {})
        _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    assert [item.title for item in entry.subentries.values()] == [
        "Ground floor",
        "DAY",
        "Valve",
        "hall",
    ]


async def test_change_to_the_name_of_another_zone_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A rename in the form keeps names unique."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    await _add_zone(hass, entry, "Day", circuit_id)
    night_id = await _add_zone(hass, entry, "Night", circuit_id)
    form = await _start(hass, entry, SUBENTRY_ZONE, night_id)

    user_input: dict[str, object] = {CONF_NAME: "day", CONF_CIRCUIT_ID: circuit_id}
    result = await _submit(hass, form, user_input)

    _assert_form(result, "reconfigure", {CONF_NAME: "duplicate_name"})
    assert _titles(entry, SUBENTRY_ZONE) == ["Day", "Night"]


async def test_renaming_keeps_the_references(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A zone stays in its circuit after both are renamed."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    zone_id = await _add_zone(hass, entry, "Day", circuit_id)

    form = await _start(hass, entry, SUBENTRY_CIRCUIT, circuit_id)
    _assert_abort(
        await _submit(hass, form, {CONF_NAME: "Downstairs"}),
        "reconfigure_successful",
    )
    form = await _start(hass, entry, SUBENTRY_ZONE, zone_id)
    user_input: dict[str, object] = {
        CONF_NAME: "Living",
        CONF_CIRCUIT_ID: circuit_id,
    }
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    model = _model(entry)
    assert model.circuits == (Circuit(circuit_id, "Downstairs"),)
    assert model.zones == (Zone(zone_id, "Living", circuit_id),)
    assert model.exclusions == ()


async def test_zone_moves_to_another_circuit(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The change form shows the stored circuit and stores the chosen one."""
    ground_id = await _add_circuit(hass, entry, "Ground floor")
    upper_id = await _add_circuit(hass, entry, "Upper floor")
    zone_id = await _add_zone(hass, entry, "Day", upper_id)
    form = await _start(hass, entry, SUBENTRY_ZONE, zone_id)
    assert _suggested_values(form) == {CONF_NAME: "Day", CONF_CIRCUIT_ID: upper_id}

    user_input: dict[str, object] = {CONF_NAME: "Day", CONF_CIRCUIT_ID: ground_id}
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    assert _model(entry).zones == (Zone(zone_id, "Day", ground_id),)


async def test_zone_form_offers_circuits_by_name(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The list shows the names of the circuits and stores their subentry_id."""
    ground_id = await _add_circuit(hass, entry, "Ground floor")
    upper_id = await _add_circuit(hass, entry, "Upper floor")

    form = await _start(hass, entry, SUBENTRY_ZONE)

    assert _selector_config(form, CONF_CIRCUIT_ID)["options"] == [
        {"value": ground_id, "label": "Ground floor"},
        {"value": upper_id, "label": "Upper floor"},
    ]


async def test_zone_without_any_circuit_has_no_form(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Adding and changing a zone end with a reason when no circuit exists."""
    _assert_abort(await _start(hass, entry, SUBENTRY_ZONE), "no_circuits")

    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    zone_id = await _add_zone(hass, entry, "Day", circuit_id)
    assert hass.config_entries.async_remove_subentry(entry, circuit_id)
    await hass.async_block_till_done()

    _assert_abort(await _start(hass, entry, SUBENTRY_ZONE, zone_id), "no_circuits")


async def test_circuit_removed_while_the_zone_form_is_open(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A form does not store a zone of a circuit that is gone."""
    ground_id = await _add_circuit(hass, entry, "Ground floor")
    upper_id = await _add_circuit(hass, entry, "Upper floor")
    form = await _start(hass, entry, SUBENTRY_ZONE)
    assert hass.config_entries.async_remove_subentry(entry, ground_id)
    await hass.async_block_till_done()
    user_input: dict[str, object] = {CONF_NAME: "Day", CONF_CIRCUIT_ID: ground_id}

    result = await _submit(hass, form, user_input)

    _assert_form(result, "user", {CONF_CIRCUIT_ID: "missing_circuit"})
    assert _suggested_values(result) == {CONF_NAME: "Day"}
    assert _items(entry, SUBENTRY_ZONE) == []

    assert hass.config_entries.async_remove_subentry(entry, upper_id)
    await hass.async_block_till_done()
    user_input = {CONF_NAME: "Day", CONF_CIRCUIT_ID: upper_id}
    _assert_abort(await _submit(hass, result, user_input), "no_circuits")
    assert _items(entry, SUBENTRY_ZONE) == []


async def test_removing_a_circuit_leaves_its_zone_out_of_the_model(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The zone stays stored, is excluded, and its form suggests no circuit."""
    ground_id = await _add_circuit(hass, entry, "Ground floor")
    upper_id = await _add_circuit(hass, entry, "Upper floor")
    zone_id = await _add_zone(hass, entry, "Day", ground_id)

    assert hass.config_entries.async_remove_subentry(entry, ground_id)
    await hass.async_block_till_done()

    model = _model(entry)
    assert model.circuits == (Circuit(upper_id, "Upper floor"),)
    assert model.zones == ()
    reason = ExclusionReason.MISSING_CIRCUIT
    assert model.exclusions == (
        Exclusion(zone_id, ItemKind.ZONE, reason, (Reference(reason),)),
    )
    form = await _start(hass, entry, SUBENTRY_ZONE, zone_id)
    _assert_form(form, "reconfigure", {CONF_CIRCUIT_ID: "missing_circuit"})
    assert _suggested_values(form) == {CONF_NAME: "Day"}


async def test_title_changed_by_the_command_of_ha(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    hass_ws_client: object,
) -> None:
    """The command skips the forms: the model takes a duplicate, the form not."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    day_id = await _add_zone(hass, entry, "Day", circuit_id)
    night_id = await _add_zone(hass, entry, "Night", circuit_id)
    config: dict[str, object] = {}
    assert await async_setup_component(hass, "config", config)
    connect = cast(
        "Callable[[HomeAssistant], Coroutine[object, object, SocketClient]]",
        hass_ws_client,
    )
    client = await connect(hass)
    command: dict[str, object] = {
        "type": "config_entries/subentries/update",
        "entry_id": entry.entry_id,
        "subentry_id": night_id,
        "title": "Day",
    }

    await client.send_json_auto_id(command)
    response = cast("Mapping[str, object]", await client.receive_json())
    await hass.async_block_till_done()

    assert response["success"] is True
    model = _model(entry)
    assert model.zones == (
        Zone(day_id, "Day", circuit_id),
        Zone(night_id, "Day", circuit_id),
    )
    assert model.exclusions == ()
    # The former name of the renamed zone is free again.
    await _add_zone(hass, entry, "Night", circuit_id)
    # The next change of either duplicate in the form asks for another name.
    for zone_id in (day_id, night_id):
        form = await _start(hass, entry, SUBENTRY_ZONE, zone_id)
        user_input: dict[str, object] = {
            CONF_NAME: "Day",
            CONF_CIRCUIT_ID: circuit_id,
        }
        result = await _submit(hass, form, user_input)
        _assert_form(result, "reconfigure", {CONF_NAME: "duplicate_name"})


# --- Meaning of the switch state (rule N4) ----------------------------------------


@pytest.mark.parametrize("open_state", ["off", "on"])
async def test_valve_switch_stores_the_state_that_means_open(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    open_state: str,
) -> None:
    """The chosen state is stored and reaches the model."""
    _register(hass, "switch.valve")

    device_id = await _add_device(
        hass, entry, VALVE, "Valve", "switch.valve", open_state
    )

    assert dict(_data(_item(entry, SUBENTRY_DEVICE, "Valve"))) == {
        CONF_KIND: VALVE,
        CONF_ENTITY_ID: "switch.valve",
        CONF_OPEN_STATE: open_state,
    }
    assert _model(entry).devices == (
        Device(
            device_id,
            "Valve",
            DeviceKind.VALVE_SWITCH,
            "switch.valve",
            OpenState(open_state),
        ),
    )


@pytest.mark.parametrize("open_state", ["open", "", True])
async def test_valve_switch_takes_on_and_off_only(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    open_state: object,
) -> None:
    """Any other value of the state is refused."""
    _register(hass, "switch.valve")
    form = await _device_form(hass, entry, VALVE)
    user_input = _device_input("Valve", "switch.valve")
    user_input[CONF_OPEN_STATE] = open_state

    assert list(await _schema_errors(hass, form, user_input)) == [CONF_OPEN_STATE]
    assert _items(entry, SUBENTRY_DEVICE) == []


async def test_valve_switch_is_not_added_without_a_chosen_state(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The field gets the error and the other entered values stay."""
    _register(hass, "switch.valve")
    form = await _device_form(hass, entry, VALVE)

    result = await _submit(hass, form, _device_input("Valve", "switch.valve"))

    _assert_form(result, "entity", {CONF_OPEN_STATE: "open_state_required"})
    assert _suggested_values(result) == {
        CONF_NAME: "Valve",
        CONF_ENTITY_ID: "switch.valve",
    }
    assert _items(entry, SUBENTRY_DEVICE) == []


async def test_valve_switch_is_not_changed_without_a_chosen_state(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The stored device stays as it was."""
    _register(hass, "switch.one")
    _register(hass, "switch.two")
    device_id = await _add_device(hass, entry, VALVE, "Valve", "switch.one", "off")
    form = await _start(hass, entry, SUBENTRY_DEVICE, device_id)

    result = await _submit(hass, form, _device_input("Main valve", "switch.two"))

    _assert_form(result, "reconfigure", {CONF_OPEN_STATE: "open_state_required"})
    assert _suggested_values(result) == {
        CONF_NAME: "Main valve",
        CONF_ENTITY_ID: "switch.two",
    }
    item = _item(entry, SUBENTRY_DEVICE, "Valve")
    assert dict(_data(item)) == {
        CONF_KIND: VALVE,
        CONF_ENTITY_ID: "switch.one",
        CONF_OPEN_STATE: "off",
    }


def _panel_field(form: Mapping[str, object], name: str) -> Mapping[str, object]:
    """Return a field of a form as the panel receives it."""
    fields = cast("list[Mapping[str, object]]", form["data_schema"])
    found = [field for field in fields if field["name"] == name]
    assert len(found) == 1
    return found[0]


async def test_panel_cannot_preselect_the_state_that_means_open(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    hass_client: object,
) -> None:
    """The panel selects the first option of a required list, so it is optional.

    It gets no default and no suggestion for a new switch, and the stored state for
    one being changed.
    """
    _register(hass, "switch.valve")
    config: dict[str, object] = {}
    assert await async_setup_component(hass, "config", config)
    connect = cast(
        "Callable[[], Coroutine[object, object, HttpClient]]",
        hass_client,
    )
    client = await connect()
    url = "/api/config/config_entries/subentries/flow"
    handler = [entry.entry_id, SUBENTRY_DEVICE]

    async def post(path: str, body: dict[str, object]) -> Mapping[str, object]:
        response = await client.post(path, json=body)
        assert response.status == 200
        return cast("Mapping[str, object]", await response.json())

    first = await post(url, {"handler": handler})
    new = await post(f"{url}/{first['flow_id']}", {CONF_KIND: VALVE})
    # The same list as the panel gets, with a field it does mark as required.
    assert _panel_field(new, CONF_ENTITY_ID)["required"] is True
    field = _panel_field(new, CONF_OPEN_STATE)
    assert field.get("required") is not True
    assert "default" not in field
    assert "description" not in field

    device_id = await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "off")
    change = await post(url, {"handler": handler, "subentry_id": device_id})
    field = _panel_field(change, CONF_OPEN_STATE)
    assert field.get("required") is not True
    assert "default" not in field
    assert field["description"] == {"suggested_value": "off"}


@pytest.mark.parametrize(
    ("kind", "device_class"),
    [(TEMPERATURE, "temperature"), (HUMIDITY, "humidity")],
)
async def test_sensor_has_no_state_that_means_open(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    kind: str,
    device_class: str,
) -> None:
    """The form of a sensor does not take the field and does not store it."""
    _register(hass, "sensor.probe", device_class)
    form = await _device_form(hass, entry, kind)
    user_input = _device_input("Probe", "sensor.probe", "on")
    await _assert_field_not_taken(hass, form, user_input, CONF_OPEN_STATE)

    device_id = await _add_device(hass, entry, kind, "Probe", "sensor.probe")

    assert dict(_data(_item(entry, SUBENTRY_DEVICE, "Probe"))) == {
        CONF_KIND: kind,
        CONF_ENTITY_ID: "sensor.probe",
    }
    assert _model(entry).devices == (
        Device(device_id, "Probe", DeviceKind(kind), "sensor.probe", None),
    )


# --- Entities of devices (rule N5) ------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "entity_id", "original_class", "user_class"),
    [
        # A humidity sensor is not a temperature sensor, and the other way round.
        (TEMPERATURE, "sensor.probe", "humidity", None),
        (HUMIDITY, "sensor.probe", "temperature", None),
        (TEMPERATURE, "sensor.probe", None, None),
        # The class set by the user wins over the one of the integration.
        (TEMPERATURE, "sensor.probe", "temperature", "humidity"),
        (VALVE, "valve.probe", None, None),
        (VALVE, "input_boolean.probe", None, None),
        (VALVE, "binary_sensor.probe", None, None),
        (TEMPERATURE, "number.probe", "temperature", None),
        # A light sensor in lux is no solar sensor.
        (SOLAR, "sensor.probe", "illuminance", None),
        (SOLAR, "sensor.probe", "temperature", None),
    ],
)
async def test_entity_that_does_not_fit_the_kind_is_refused(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    kind: str,
    entity_id: str,
    original_class: str | None,
    user_class: str | None,
) -> None:
    """Domain and device class are checked against the registry."""
    _register(hass, entity_id, original_class)
    if user_class is not None:
        er.async_get(hass).async_update_entity(entity_id, device_class=user_class)
    form = await _device_form(hass, entry, kind)
    open_state = "on" if kind == VALVE else None

    result = await _submit(hass, form, _device_input("Probe", entity_id, open_state))

    _assert_form(result, "entity", {CONF_ENTITY_ID: "entity_mismatch"})
    assert _items(entry, SUBENTRY_DEVICE) == []


async def test_device_class_set_by_the_user_is_accepted(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A sensor the user marked as temperature is a temperature sensor."""
    _register(hass, "sensor.probe")
    er.async_get(hass).async_update_entity("sensor.probe", device_class="temperature")

    await _add_device(hass, entry, TEMPERATURE, "Probe", "sensor.probe")

    assert [device.entity_id for device in _model(entry).devices] == ["sensor.probe"]


@pytest.mark.parametrize(
    ("kind", "entity_filter"),
    [
        (VALVE, {"domain": ["switch"]}),
        (TEMPERATURE, {"domain": ["sensor"], "device_class": ["temperature"]}),
        (HUMIDITY, {"domain": ["sensor"], "device_class": ["humidity"]}),
        (SOLAR, {"domain": ["sensor"], "device_class": ["irradiance"]}),
    ],
)
async def test_device_form_offers_entities_of_the_kind(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    kind: str,
    entity_filter: dict[str, list[str]],
) -> None:
    """The list of the UI holds only entities that can be a device of the kind."""
    form = await _device_form(hass, entry, kind)

    assert _selector_config(form, CONF_ENTITY_ID)["filter"] == [entity_filter]


async def test_device_choices_are_shown_translated(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The lists point to the texts that test_package.py requires."""
    kinds = await _start(hass, entry, SUBENTRY_DEVICE)
    valve = await _device_form(hass, entry, VALVE)

    assert _selector_config(kinds, CONF_KIND)["translation_key"] == "device_kind"
    assert _selector_config(valve, CONF_OPEN_STATE)["translation_key"] == "open_state"


@pytest.mark.parametrize(
    "selected",
    [
        "switch.without_unique_id",
        # A UUID the registry does not know.
        "0123456789abcdef0123456789abcdef",
    ],
)
async def test_entity_outside_the_registry_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, selected: str
) -> None:
    """A state is not enough: the entity has to be in the registry."""
    hass.states.async_set("switch.without_unique_id", "off")
    form = await _device_form(hass, entry, VALVE)

    result = await _submit(hass, form, _device_input("Valve", selected, "on"))

    _assert_form(result, "entity", {CONF_ENTITY_ID: "missing_entity"})
    assert _items(entry, SUBENTRY_DEVICE) == []


async def test_registry_uuid_is_stored_as_entity_id(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The stored value stays readable."""
    uuid = _register(hass, "switch.valve")

    await _add_device(hass, entry, VALVE, "Valve", uuid, "on")

    item = _item(entry, SUBENTRY_DEVICE, "Valve")
    assert _data(item)[CONF_ENTITY_ID] == "switch.valve"
    assert [device.entity_id for device in _model(entry).devices] == ["switch.valve"]


@pytest.mark.parametrize("by_uuid", [False, True])
async def test_one_entity_makes_one_device(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, by_uuid: bool
) -> None:
    """A second device of the same entity is refused, however it is selected."""
    uuid = _register(hass, "switch.valve")
    await _add_device(hass, entry, VALVE, "First", "switch.valve", "on")
    form = await _device_form(hass, entry, VALVE)
    selected = uuid if by_uuid else "switch.valve"

    result = await _submit(hass, form, _device_input("Second", selected, "off"))

    _assert_form(result, "entity", {CONF_ENTITY_ID: "duplicate_entity"})
    assert _titles(entry, SUBENTRY_DEVICE) == ["First"]


async def test_entity_of_a_left_out_device_is_still_taken(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The model lost the device while its entity was disabled; the device exists."""
    _register(hass, "switch.valve")
    await _add_device(hass, entry, VALVE, "First", "switch.valve", "on")
    registry = er.async_get(hass)
    registry.async_update_entity(
        "switch.valve", disabled_by=er.RegistryEntryDisabler.USER
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    registry.async_update_entity("switch.valve", disabled_by=None)
    assert _model(entry).devices == ()
    form = await _device_form(hass, entry, VALVE)

    result = await _submit(hass, form, _device_input("Second", "switch.valve", "off"))

    _assert_form(result, "entity", {CONF_ENTITY_ID: "duplicate_entity"})
    assert _titles(entry, SUBENTRY_DEVICE) == ["First"]


@pytest.mark.parametrize(
    "disabled_by",
    [er.RegistryEntryDisabler.USER, er.RegistryEntryDisabler.INTEGRATION],
)
async def test_disabled_entity_is_refused(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    disabled_by: er.RegistryEntryDisabler,
) -> None:
    """A disabled entity never has a state, whoever disabled it."""
    _register(hass, "switch.valve", disabled_by=disabled_by)
    form = await _device_form(hass, entry, VALVE)

    result = await _submit(hass, form, _device_input("Valve", "switch.valve", "on"))

    _assert_form(result, "entity", {CONF_ENTITY_ID: "entity_disabled"})
    assert _items(entry, SUBENTRY_DEVICE) == []


async def test_hidden_entity_is_accepted(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A hidden entity works, it is only not shown."""
    _register(hass, "switch.valve", hidden=True)

    await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "on")

    assert [device.entity_id for device in _model(entry).devices] == ["switch.valve"]


async def test_entity_of_an_integration_that_failed_is_accepted(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The registry knows the entity although its integration did not load."""
    data: dict[str, object] = {}
    broken = MockConfigEntry(
        domain="test", data=data, state=ConfigEntryState.SETUP_ERROR
    )
    broken.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "switch",
        "test",
        "valve",
        suggested_object_id="valve",
        config_entry=broken,
    )

    await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "on")

    assert [device.entity_id for device in _model(entry).devices] == ["switch.valve"]


# --- Changing and removing devices ------------------------------------------------


async def test_change_of_a_device_keeps_its_kind(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The change form shows the stored values and does not ask for the kind."""
    _register(hass, "switch.one")
    _register(hass, "switch.two")
    device_id = await _add_device(hass, entry, VALVE, "Valve", "switch.one", "off")
    form = await _start(hass, entry, SUBENTRY_DEVICE, device_id)
    _assert_form(form, "reconfigure", {})
    assert _suggested_values(form) == {
        CONF_NAME: "Valve",
        CONF_ENTITY_ID: "switch.one",
        CONF_OPEN_STATE: "off",
    }
    user_input = _device_input("Main valve", "switch.two", "on")
    with_kind = {**user_input, CONF_KIND: TEMPERATURE}
    await _assert_field_not_taken(hass, form, with_kind, CONF_KIND)

    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    assert _model(entry).devices == (
        Device(
            device_id,
            "Main valve",
            DeviceKind.VALVE_SWITCH,
            "switch.two",
            OpenState.ON,
        ),
    )


@pytest.mark.parametrize(
    ("kind", "device_class", "other_class"),
    [
        (TEMPERATURE, "temperature", "humidity"),
        (HUMIDITY, "humidity", "temperature"),
    ],
)
async def test_change_of_a_sensor_checks_the_entity(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    kind: str,
    device_class: str,
    other_class: str,
) -> None:
    """The change form refuses what the add form refuses, by the stored kind."""
    _register(hass, "sensor.old", device_class)
    _register(hass, "sensor.new", device_class)
    _register(hass, "sensor.other_class", other_class)
    _register(hass, "switch.valve")
    _register(
        hass,
        "sensor.disabled",
        device_class,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    device_id = await _add_device(hass, entry, kind, "Probe", "sensor.old")
    form = await _start(hass, entry, SUBENTRY_DEVICE, device_id)
    assert _suggested_values(form) == {
        CONF_NAME: "Probe",
        CONF_ENTITY_ID: "sensor.old",
    }

    for entity_id, error in (
        ("sensor.other_class", "entity_mismatch"),
        ("switch.valve", "entity_mismatch"),
        ("sensor.disabled", "entity_disabled"),
        ("sensor.unknown", "missing_entity"),
    ):
        form = await _submit(hass, form, _device_input("Probe", entity_id))
        _assert_form(form, "reconfigure", {CONF_ENTITY_ID: error})
        stored = _data(_item(entry, SUBENTRY_DEVICE, "Probe"))
        assert stored[CONF_ENTITY_ID] == "sensor.old"

    result = await _submit(hass, form, _device_input("Probe", "sensor.new"))
    _assert_abort(result, "reconfigure_successful")
    assert _model(entry).devices == (
        Device(device_id, "Probe", DeviceKind(kind), "sensor.new", None),
    )


async def test_change_to_the_entity_of_another_device_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A change keeps one entity in one device."""
    _register(hass, "switch.one")
    _register(hass, "switch.two")
    await _add_device(hass, entry, VALVE, "One", "switch.one", "on")
    second_id = await _add_device(hass, entry, VALVE, "Two", "switch.two", "on")
    form = await _start(hass, entry, SUBENTRY_DEVICE, second_id)

    result = await _submit(hass, form, _device_input("Two", "switch.one", "on"))

    _assert_form(result, "reconfigure", {CONF_ENTITY_ID: "duplicate_entity"})
    assert _data(_item(entry, SUBENTRY_DEVICE, "Two"))[CONF_ENTITY_ID] == "switch.two"


def _add_stored(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    stored: dict[str, object],
) -> str:
    """Store an item as a damaged or hand-edited file would hold it."""
    data: MappingProxyType[str, object] = MappingProxyType(stored)
    item = ConfigSubentry(
        data=data, subentry_type=subentry_type, title="Stored", unique_id=None
    )
    assert hass.config_entries.async_add_subentry(entry, item)
    return item.subentry_id


async def test_device_of_unknown_kind_cannot_be_changed(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """There is no form for it, so the flow says why."""
    device_id = _add_stored(hass, entry, SUBENTRY_DEVICE, {CONF_KIND: "pump"})
    await hass.async_block_till_done()

    _assert_abort(await _start(hass, entry, SUBENTRY_DEVICE, device_id), "unknown_kind")


@pytest.mark.parametrize(
    ("subentry_type", "stored", "kind", "reason"),
    [
        (SUBENTRY_ZONE, {}, ItemKind.ZONE, ExclusionReason.INVALID_DATA),
        (
            SUBENTRY_ZONE,
            {CONF_CIRCUIT_ID: ["a"]},
            ItemKind.ZONE,
            ExclusionReason.INVALID_DATA,
        ),
        (
            SUBENTRY_DEVICE,
            {CONF_KIND: ["valve_switch"], CONF_ENTITY_ID: {}},
            ItemKind.DEVICE,
            ExclusionReason.INVALID_DATA,
        ),
        (SUBENTRY_ROOM, {}, ItemKind.ROOM, ExclusionReason.INVALID_DATA),
        (SUBENTRY_COUPLING, {}, ItemKind.COUPLING, ExclusionReason.INVALID_DATA),
    ],
)
async def test_damaged_item_is_left_out_and_the_entry_loads(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    stored: dict[str, object],
    kind: ItemKind,
    reason: ExclusionReason,
) -> None:
    """Damaged data of one item does not stop the setup."""
    item_id = _add_stored(hass, entry, subentry_type, stored)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert _model(entry).exclusions == (Exclusion(item_id, kind, reason),)


async def test_stored_uuid_is_not_an_entity_id(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The model takes entity_ids only, although the registry also finds a UUID."""
    uuid = _register(hass, "switch.valve")
    stored: dict[str, object] = {
        CONF_KIND: VALVE,
        CONF_ENTITY_ID: uuid,
        CONF_OPEN_STATE: "on",
    }
    device_id = _add_stored(hass, entry, SUBENTRY_DEVICE, stored)
    await hass.async_block_till_done()

    assert _model(entry).devices == ()
    reason = ExclusionReason.MISSING_ENTITY
    assert _model(entry).exclusions == (
        Exclusion(device_id, ItemKind.DEVICE, reason, (Reference(reason, uuid),)),
    )


async def test_registry_change_reaches_the_model_with_the_next_reload(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """An entity disabled after saving drops its device once the entry reloads."""
    _register(hass, "switch.valve")
    device_id = await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "on")
    er.async_get(hass).async_update_entity(
        "switch.valve", disabled_by=er.RegistryEntryDisabler.USER
    )
    await hass.async_block_till_done()

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert _model(entry).devices == ()
    reason = ExclusionReason.ENTITY_DISABLED
    assert _model(entry).exclusions == (
        Exclusion(
            device_id, ItemKind.DEVICE, reason, (Reference(reason, "switch.valve"),)
        ),
    )


async def test_removing_a_device_takes_it_out_of_the_model(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The entity is free for another device afterwards."""
    _register(hass, "switch.valve")
    device_id = await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "on")

    assert hass.config_entries.async_remove_subentry(entry, device_id)
    await hass.async_block_till_done()

    assert _model(entry).devices == ()
    assert _model(entry).exclusions == ()
    await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "off")


# --- Rooms (rules N1 and N6) ------------------------------------------------------


async def test_added_room_is_in_the_model_of_its_zone(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A room stores its zone and devices only, no circuit and no unique_id."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    form = await _start(hass, entry, SUBENTRY_ROOM)
    user_input = _room_input("Living", day_id, valve_id, air_id)
    with_circuit = {**user_input, CONF_CIRCUIT_ID: "any"}
    await _assert_field_not_taken(hass, form, with_circuit, CONF_CIRCUIT_ID)

    _assert_created(await _submit(hass, form, user_input))

    room = _item(entry, SUBENTRY_ROOM, "Living")
    assert dict(_data(room)) == {
        CONF_ZONE_ID: day_id,
        CONF_DEVICE_IDS: [valve_id, air_id],
    }
    assert room.unique_id is None
    assert _model(entry).rooms == (
        Room(room.subentry_id, "Living", day_id, (valve_id, air_id)),
    )
    assert _model(entry).exclusions == ()
    day = _zone_of(entry, day_id)
    assert day.switch_ids == (valve_id,)
    assert day.temperature_sensor_ids == (air_id,)
    assert day.humidity_sensor_ids == ()
    assert day.controlled is True
    assert _zone_of(entry, night_id).switch_ids == ()


async def test_zone_has_the_devices_of_all_its_rooms_once_each(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A valve switch of three rooms of one zone is one switch of the zone."""
    day_id, night_id, hall_id = await _add_zones(hass, entry, "Day", "Night", "Hall")
    shared_id = await _add_switch(hass, entry, "Shared")
    own_id = await _add_switch(hass, entry, "Own")
    first_id = await _add_sensor(hass, entry, "First")
    second_id = await _add_sensor(hass, entry, "Second")
    damp_id = await _add_sensor(hass, entry, "Damp", HUMIDITY)
    alone_id = await _add_sensor(hass, entry, "Alone")

    await _add_room(hass, entry, "Living", day_id, shared_id, first_id)
    await _add_room(hass, entry, "Kitchen", day_id, shared_id, second_id, damp_id)
    await _add_room(hass, entry, "Dining", day_id, shared_id, own_id)
    await _add_room(hass, entry, "Study", night_id, alone_id)

    day = _zone_of(entry, day_id)
    assert day.switch_ids == (shared_id, own_id)
    assert day.temperature_sensor_ids == (first_id, second_id)
    assert day.humidity_sensor_ids == (damp_id,)
    # A zone without a valve switch is not controlled, but may have sensors.
    night = _zone_of(entry, night_id)
    assert night.temperature_sensor_ids == (alone_id,)
    assert night.controlled is False
    # A zone without rooms is allowed.
    hall = _zone_of(entry, hall_id)
    assert (hall.switch_ids, hall.temperature_sensor_ids, hall.controlled) == (
        (),
        (),
        False,
    )
    assert _model(entry).exclusions == ()


async def test_switches_of_one_zone_keep_their_own_open_state(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Two valve switches of a zone may open in opposite states."""
    (day_id,) = await _add_zones(hass, entry, "Day")
    on_id = await _add_switch(hass, entry, "Normal", "on")
    off_id = await _add_switch(hass, entry, "Inverted", "off")

    await _add_room(hass, entry, "Living", day_id, on_id, off_id)

    assert _zone_of(entry, day_id).switch_ids == (on_id, off_id)
    assert [
        (device.subentry_id, device.open_state) for device in _model(entry).devices
    ] == [(on_id, OpenState.ON), (off_id, OpenState.OFF)]
    assert _model(entry).exclusions == ()


@pytest.mark.parametrize("user_devices", [None, []])
async def test_room_without_devices_is_saved(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    user_devices: list[str] | None,
) -> None:
    """No device exists, and the panel may leave the empty list out."""
    (day_id,) = await _add_zones(hass, entry, "Day")
    form = await _start(hass, entry, SUBENTRY_ROOM)
    user_input: dict[str, object] = {CONF_NAME: "Hall", CONF_ZONE_ID: day_id}
    if user_devices is not None:
        user_input[CONF_DEVICE_IDS] = user_devices

    _assert_created(await _submit(hass, form, user_input))

    room = _item(entry, SUBENTRY_ROOM, "Hall")
    assert dict(_data(room)) == {CONF_ZONE_ID: day_id, CONF_DEVICE_IDS: []}
    assert _model(entry).rooms == (Room(room.subentry_id, "Hall", day_id, ()),)
    change = await _start(hass, entry, SUBENTRY_ROOM, room.subentry_id)
    _assert_form(change, "reconfigure", {})


async def test_room_without_a_zone_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The zone is required."""
    await _add_zones(hass, entry, "Day")
    form = await _start(hass, entry, SUBENTRY_ROOM)

    errors = await _schema_errors(hass, form, {CONF_NAME: "Hall"})

    assert list(errors) == [CONF_ZONE_ID]
    assert _items(entry, SUBENTRY_ROOM) == []


async def test_valve_switch_of_another_zone_is_refused_in_a_new_room(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A valve switch serves rooms of one zone only; the entered values stay."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    other_id = await _add_switch(hass, entry, "Other")
    await _add_room(hass, entry, "Living", day_id, valve_id)
    form = await _start(hass, entry, SUBENTRY_ROOM)
    user_input = _room_input("Study", night_id, other_id, valve_id)

    result = await _submit(hass, form, user_input)

    _assert_form(result, "user", {CONF_DEVICE_IDS: "switch_in_other_zone"})
    assert _suggested_values(result) == user_input
    assert _titles(entry, SUBENTRY_ROOM) == ["Living"]


async def test_valve_switch_of_a_zone_without_its_circuit_is_still_taken(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The zone is out of the model only until it gets a circuit again."""
    ground_id = await _add_circuit(hass, entry, "Ground floor")
    upper_id = await _add_circuit(hass, entry, "Upper floor")
    day_id = await _add_zone(hass, entry, "Day", ground_id)
    night_id = await _add_zone(hass, entry, "Night", upper_id)
    valve_id = await _add_switch(hass, entry, "Valve")
    await _add_room(hass, entry, "Living", day_id, valve_id)
    await _remove(hass, entry, ground_id)
    assert [zone.subentry_id for zone in _model(entry).zones] == [night_id]

    form = await _start(hass, entry, SUBENTRY_ROOM)
    result = await _submit(hass, form, _room_input("Study", night_id, valve_id))

    _assert_form(result, "user", {CONF_DEVICE_IDS: "switch_in_other_zone"})
    form = await _start(hass, entry, SUBENTRY_ZONE, day_id)
    user_input: dict[str, object] = {CONF_NAME: "Day", CONF_CIRCUIT_ID: upper_id}
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")
    assert _zone_of(entry, day_id).switch_ids == (valve_id,)
    assert _model(entry).exclusions == ()


async def test_rooms_of_a_removed_zone_move_one_by_one_with_their_shared_switch(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The gone zone never comes back, so its other room does not hold the switch."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    rooms = {
        name: await _add_room(hass, entry, name, day_id, valve_id)
        for name in ("Living", "Kitchen")
    }
    await _remove(hass, entry, day_id)

    for name, room_id in rooms.items():
        form = await _start(hass, entry, SUBENTRY_ROOM, room_id)
        result = await _submit(hass, form, _room_input(name, night_id, valve_id))
        _assert_abort(result, "reconfigure_successful")

    assert _model(entry).rooms == tuple(
        Room(room_id, name, night_id, (valve_id,)) for name, room_id in rooms.items()
    )
    assert _zone_of(entry, night_id).switch_ids == (valve_id,)
    assert _model(entry).exclusions == ()


async def test_switch_of_a_room_without_a_zone_is_free_but_its_sensor_is_not(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Another zone can take the switch; the old room then cannot bring it elsewhere."""
    day_id, night_id, study_id = await _add_zones(hass, entry, "Day", "Night", "Study")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    living_id = await _add_room(hass, entry, "Living", day_id, valve_id, air_id)
    await _remove(hass, entry, day_id)

    form = await _start(hass, entry, SUBENTRY_ROOM)
    taken = _room_input("Bedroom", night_id, valve_id, air_id)
    result = await _submit(hass, form, taken)
    _assert_form(result, "user", {CONF_DEVICE_IDS: "sensor_in_other_room"})
    result = await _submit(hass, result, _room_input("Bedroom", night_id, valve_id))
    _assert_created(result)

    form = await _start(hass, entry, SUBENTRY_ROOM, living_id)
    moved = _room_input("Living", study_id, valve_id, air_id)
    result = await _submit(hass, form, moved)
    _assert_form(result, "reconfigure", {CONF_DEVICE_IDS: "switch_in_other_zone"})
    assert _data(entry.subentries[living_id])[CONF_ZONE_ID] == day_id
    result = await _submit(hass, result, _room_input("Living", study_id, air_id))
    _assert_abort(result, "reconfigure_successful")
    assert _zone_of(entry, night_id).switch_ids == (valve_id,)
    assert _zone_of(entry, study_id).switch_ids == ()
    assert _model(entry).exclusions == ()


async def test_room_with_a_shared_valve_switch_cannot_move_to_another_zone(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A move is checked like a new room; the own former zone does not count."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    shared_id = await _add_switch(hass, entry, "Shared")
    own_id = await _add_switch(hass, entry, "Own")
    await _add_room(hass, entry, "Living", day_id, shared_id)
    kitchen_id = await _add_room(hass, entry, "Kitchen", day_id, shared_id)
    study_id = await _add_room(hass, entry, "Study", day_id, own_id)

    form = await _start(hass, entry, SUBENTRY_ROOM, kitchen_id)
    moved = _room_input("Kitchen", night_id, shared_id)
    result = await _submit(hass, form, moved)

    _assert_form(result, "reconfigure", {CONF_DEVICE_IDS: "switch_in_other_zone"})
    stored = _data(_item(entry, SUBENTRY_ROOM, "Kitchen"))
    assert stored[CONF_ZONE_ID] == day_id

    # The only room of its switch moves with it.
    form = await _start(hass, entry, SUBENTRY_ROOM, study_id)
    moved = _room_input("Study", night_id, own_id)
    _assert_abort(await _submit(hass, form, moved), "reconfigure_successful")
    # Without the shared switch the kitchen moves too, but cannot take it back.
    form = await _start(hass, entry, SUBENTRY_ROOM, kitchen_id)
    moved = _room_input("Kitchen", night_id)
    _assert_abort(await _submit(hass, form, moved), "reconfigure_successful")
    form = await _start(hass, entry, SUBENTRY_ROOM, kitchen_id)
    result = await _submit(hass, form, _room_input("Kitchen", night_id, shared_id))
    _assert_form(result, "reconfigure", {CONF_DEVICE_IDS: "switch_in_other_zone"})

    assert _zone_of(entry, day_id).switch_ids == (shared_id,)
    assert _zone_of(entry, night_id).switch_ids == (own_id,)
    assert _model(entry).exclusions == ()


@pytest.mark.parametrize("kind", [TEMPERATURE, HUMIDITY])
@pytest.mark.parametrize("other_zone", ["Day", "Night"])
async def test_sensor_of_another_room_is_refused(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    kind: str,
    other_zone: str,
) -> None:
    """A sensor belongs to one room, also among the rooms of one zone."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    zone_ids = {"Day": day_id, "Night": night_id}
    sensor_id = await _add_sensor(hass, entry, "Probe", kind)
    await _add_room(hass, entry, "Living", zone_ids["Day"], sensor_id)
    other_id = await _add_room(hass, entry, "Study", zone_ids[other_zone])
    user_input = _room_input("Office", zone_ids[other_zone], sensor_id)

    form = await _start(hass, entry, SUBENTRY_ROOM)
    result = await _submit(hass, form, user_input)

    _assert_form(result, "user", {CONF_DEVICE_IDS: "sensor_in_other_room"})
    assert _titles(entry, SUBENTRY_ROOM) == ["Living", "Study"]

    form = await _start(hass, entry, SUBENTRY_ROOM, other_id)
    changed = _room_input("Study", zone_ids[other_zone], sensor_id)
    result = await _submit(hass, form, changed)

    _assert_form(result, "reconfigure", {CONF_DEVICE_IDS: "sensor_in_other_room"})
    assert _data(_item(entry, SUBENTRY_ROOM, "Study"))[CONF_DEVICE_IDS] == []


async def test_change_of_a_room_shows_and_keeps_its_values(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The own devices are no conflict; a moved sensor goes with the room."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    room_id = await _add_room(hass, entry, "Living", night_id, valve_id, air_id)
    form = await _start(hass, entry, SUBENTRY_ROOM, room_id)
    _assert_form(form, "reconfigure", {})
    assert _suggested_values(form) == _room_input("Living", night_id, valve_id, air_id)

    user_input = _room_input("Lounge", day_id, valve_id, air_id)
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    assert _model(entry).rooms == (Room(room_id, "Lounge", day_id, (valve_id, air_id)),)
    assert _zone_of(entry, day_id).switch_ids == (valve_id,)
    assert _zone_of(entry, night_id).switch_ids == ()


async def test_change_to_the_name_of_another_room_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A rename in the form keeps names unique."""
    (day_id,) = await _add_zones(hass, entry, "Day")
    await _add_room(hass, entry, "Living", day_id)
    study_id = await _add_room(hass, entry, "Study", day_id)
    form = await _start(hass, entry, SUBENTRY_ROOM, study_id)

    result = await _submit(hass, form, _room_input(" living ", day_id))

    _assert_form(result, "reconfigure", {CONF_NAME: "duplicate_name"})
    assert _titles(entry, SUBENTRY_ROOM) == ["Living", "Study"]


async def test_renaming_a_zone_keeps_its_rooms(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A room refers to its zone by subentry_id."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    day_id = await _add_zone(hass, entry, "Day", circuit_id)
    room_id = await _add_room(hass, entry, "Living", day_id)
    form = await _start(hass, entry, SUBENTRY_ZONE, day_id)
    user_input: dict[str, object] = {CONF_NAME: "Open", CONF_CIRCUIT_ID: circuit_id}

    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    assert _model(entry).rooms == (Room(room_id, "Living", day_id, ()),)
    assert _model(entry).exclusions == ()


async def test_room_form_offers_zones_and_devices_by_name(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The lists show the names and store the subentry_ids; many devices fit."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    _add_stored(hass, entry, SUBENTRY_DEVICE, {CONF_KIND: "pump"})
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_ROOM)

    assert _selector_config(form, CONF_ZONE_ID)["options"] == [
        {"value": day_id, "label": "Day"},
        {"value": night_id, "label": "Night"},
    ]
    devices = _selector_config(form, CONF_DEVICE_IDS)
    assert devices["multiple"] is True
    # A device of an unknown kind is not offered.
    assert devices["options"] == [
        {"value": valve_id, "label": "Valve"},
        {"value": air_id, "label": "Air"},
    ]


async def test_change_of_a_room_keeps_a_device_left_out_of_the_model(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A device of a disabled entity is still a device of the room."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    room_id = await _add_room(hass, entry, "Living", day_id, valve_id)
    er.async_get(hass).async_update_entity(
        "switch.valve", disabled_by=er.RegistryEntryDisabler.USER
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _model(entry).devices == ()
    form = await _start(hass, entry, SUBENTRY_ROOM, room_id)
    _assert_form(form, "reconfigure", {})
    assert _suggested_values(form)[CONF_DEVICE_IDS] == [valve_id]

    user_input = _room_input("Lounge", day_id, valve_id)
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    stored = _data(_item(entry, SUBENTRY_ROOM, "Lounge"))
    assert stored[CONF_DEVICE_IDS] == [valve_id]
    assert _model(entry).rooms == (Room(room_id, "Lounge", day_id, ()),)
    reason = ExclusionReason.MISSING_DEVICE
    left_out = Reference(reason, "Valve")
    assert Exclusion(room_id, ItemKind.ROOM, reason, (left_out,)) in (
        _model(entry).exclusions
    )
    # Its zone rule holds while it is disabled.
    form = await _start(hass, entry, SUBENTRY_ROOM)
    result = await _submit(hass, form, _room_input("Study", night_id, valve_id))
    _assert_form(result, "user", {CONF_DEVICE_IDS: "switch_in_other_zone"})


async def test_room_without_any_zone_has_no_form(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Adding and changing a room end with a reason when no zone exists."""
    _assert_abort(await _start(hass, entry, SUBENTRY_ROOM), "no_zones")

    (day_id,) = await _add_zones(hass, entry, "Day")
    room_id = await _add_room(hass, entry, "Living", day_id)
    await _remove(hass, entry, day_id)

    _assert_abort(await _start(hass, entry, SUBENTRY_ROOM, room_id), "no_zones")


async def test_zone_or_device_removed_while_the_room_form_is_open(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The form stores no reference to an item that is gone."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    form = await _start(hass, entry, SUBENTRY_ROOM)
    await _remove(hass, entry, day_id)

    result = await _submit(hass, form, _room_input("Living", day_id, valve_id))

    _assert_form(result, "user", {CONF_ZONE_ID: "missing_zone"})
    assert _suggested_values(result) == {
        CONF_NAME: "Living",
        CONF_DEVICE_IDS: [valve_id],
    }
    await _remove(hass, entry, valve_id)
    result = await _submit(
        hass, result, _room_input("Living", night_id, air_id, valve_id)
    )
    _assert_form(result, "user", {CONF_DEVICE_IDS: "missing_device"})
    assert _suggested_values(result) == _room_input("Living", night_id, air_id)
    assert _items(entry, SUBENTRY_ROOM) == []


async def test_change_of_a_room_after_its_zone_or_device_was_removed(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """What is gone is not suggested; the rest of the room is."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    room_id = await _add_room(hass, entry, "Living", day_id, valve_id, air_id)

    await _remove(hass, entry, day_id)
    await _remove(hass, entry, valve_id)

    assert _model(entry).rooms == ()
    form = await _start(hass, entry, SUBENTRY_ROOM, room_id)
    errors = {CONF_ZONE_ID: "missing_zone", CONF_DEVICE_IDS: "missing_device"}
    _assert_form(form, "reconfigure", errors)
    assert _suggested_values(form) == {
        CONF_NAME: "Living",
        CONF_DEVICE_IDS: [air_id],
    }
    user_input = _room_input("Living", night_id, air_id)
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")
    assert _model(entry).rooms == (Room(room_id, "Living", night_id, (air_id,)),)
    assert _model(entry).exclusions == ()


async def test_change_of_a_room_says_that_its_removed_device_is_gone(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The form says it on opening; saving without the device is accepted."""
    (day_id,) = await _add_zones(hass, entry, "Day")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    await _add_room(hass, entry, "Hall", day_id)
    room_id = await _add_room(hass, entry, "Living", day_id, valve_id, air_id)
    await _remove(hass, entry, valve_id)

    form = await _start(hass, entry, SUBENTRY_ROOM, room_id)

    _assert_form(form, "reconfigure", {CONF_DEVICE_IDS: "missing_device"})
    assert _suggested_values(form) == {
        CONF_NAME: "Living",
        CONF_ZONE_ID: day_id,
        CONF_DEVICE_IDS: [air_id],
    }
    # A refused submit is about what was entered, not about what is stored.
    refused = await _submit(hass, form, _room_input("Hall", day_id, air_id))
    _assert_form(refused, "reconfigure", {CONF_NAME: "duplicate_name"})

    user_input = _room_input("Living", day_id, air_id)
    _assert_abort(await _submit(hass, refused, user_input), "reconfigure_successful")
    assert _model(entry).exclusions == ()
    _assert_form(await _start(hass, entry, SUBENTRY_ROOM, room_id), "reconfigure", {})


# None: the data has no list at all.
@pytest.mark.parametrize("stored_ids", [None, "air", ["air", 5]])
async def test_change_of_a_room_with_an_unreadable_device_list_says_so(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    stored_ids: object,
) -> None:
    """Nothing is suggested from a damaged list, so the form must not be silent."""
    (day_id,) = await _add_zones(hass, entry, "Day")
    room_id = await _add_room(hass, entry, "Living", day_id)
    stored: dict[str, object] = {CONF_ZONE_ID: day_id}
    if stored_ids is not None:
        stored[CONF_DEVICE_IDS] = stored_ids
    room = entry.subentries[room_id]
    assert hass.config_entries.async_update_subentry(entry, room, data=stored)
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_ROOM, room_id)

    _assert_form(form, "reconfigure", {CONF_DEVICE_IDS: "missing_device"})
    assert CONF_DEVICE_IDS not in _suggested_values(form)
    # The panel leaves an empty list out.
    user_input: dict[str, object] = {CONF_NAME: "Living", CONF_ZONE_ID: day_id}
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")
    assert _model(entry).rooms == (Room(room_id, "Living", day_id, ()),)
    assert _model(entry).exclusions == ()


async def test_change_of_a_room_says_that_a_damaged_device_is_not_offered(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A device of an unknown kind still exists, but the list does not have it."""
    (day_id,) = await _add_zones(hass, entry, "Day")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    room_id = await _add_room(hass, entry, "Living", day_id, valve_id, air_id)
    damaged: dict[str, object] = {CONF_KIND: "pump", CONF_ENTITY_ID: "switch.valve"}
    valve = entry.subentries[valve_id]
    assert hass.config_entries.async_update_subentry(entry, valve, data=damaged)
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_ROOM, room_id)

    _assert_form(form, "reconfigure", {CONF_DEVICE_IDS: "missing_device"})
    assert _suggested_values(form)[CONF_DEVICE_IDS] == [air_id]
    user_input = _room_input("Living", day_id, air_id)
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")
    assert _model(entry).rooms == (Room(room_id, "Living", day_id, (air_id,)),)


async def test_removing_a_room_keeps_the_switch_another_room_shares(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The zone loses only the devices no other room of it has."""
    (day_id,) = await _add_zones(hass, entry, "Day")
    valve_id = await _add_switch(hass, entry, "Valve")
    air_id = await _add_sensor(hass, entry, "Air")
    await _add_room(hass, entry, "Living", day_id, valve_id)
    kitchen_id = await _add_room(hass, entry, "Kitchen", day_id, valve_id, air_id)

    await _remove(hass, entry, kitchen_id)

    day = _zone_of(entry, day_id)
    assert day.switch_ids == (valve_id,)
    assert day.temperature_sensor_ids == ()


async def test_panel_cannot_preselect_a_device_of_a_room(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    hass_client: object,
) -> None:
    """The panel selects the first option of a required list, so it is optional."""
    await _add_zones(hass, entry, "Day")
    await _add_switch(hass, entry, "Valve")
    config: dict[str, object] = {}
    assert await async_setup_component(hass, "config", config)
    connect = cast(
        "Callable[[], Coroutine[object, object, HttpClient]]",
        hass_client,
    )
    client = await connect()
    body: dict[str, object] = {"handler": [entry.entry_id, SUBENTRY_ROOM]}

    response = await client.post(
        "/api/config/config_entries/subentries/flow", json=body
    )

    assert response.status == 200
    form = cast("Mapping[str, object]", await response.json())
    assert _panel_field(form, CONF_ZONE_ID)["required"] is True
    field = _panel_field(form, CONF_DEVICE_IDS)
    assert field.get("required") is not True
    assert "default" not in field
    assert "description" not in field


# --- Couplings (rule N3) ----------------------------------------------------------


async def test_coupling_is_stored_with_its_zones_in_one_order(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """zone_a is the lower subentry_id, however the zones were chosen."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    names = {day_id: "Day", night_id: "Night"}
    lower, higher = sorted(names)

    coupling_id = await _add_coupling(hass, entry, higher, lower)

    (item,) = _items(entry, SUBENTRY_COUPLING)
    assert dict(_data(item)) == {CONF_ZONE_A: lower, CONF_ZONE_B: higher}
    assert item.unique_id == f"{lower}_{higher}"
    assert item.title == f"{names[lower]} - {names[higher]}"
    # Neither zone has a valve switch; they can be coupled all the same.
    assert _model(entry).couplings == (Coupling(coupling_id, lower, higher),)
    assert _model(entry).exclusions == ()


@pytest.mark.parametrize("reversed_order", [False, True])
async def test_second_coupling_of_the_same_zones_is_refused(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    reversed_order: bool,
) -> None:
    """A pair has no direction, so (B, A) is (A, B) again."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    await _add_coupling(hass, entry, day_id, night_id)
    pair = (night_id, day_id) if reversed_order else (day_id, night_id)
    form = await _start(hass, entry, SUBENTRY_COUPLING)

    result = await _submit(hass, form, _coupling_input(*pair))

    _assert_form(result, "user", {CONF_ZONE_B: "duplicate_coupling"})
    assert _suggested_values(result) == _coupling_input(*pair)
    assert len(_items(entry, SUBENTRY_COUPLING)) == 1


async def test_coupling_of_a_zone_with_itself_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The panel starts with the first zone on both sides; that is not stored."""
    day_id, _ = await _add_zones(hass, entry, "Day", "Night")
    form = await _start(hass, entry, SUBENTRY_COUPLING)
    first = cast("list[dict[str, str]]", _selector_config(form, CONF_ZONE_A)["options"])
    assert first[0] == {"value": day_id, "label": "Day"}
    assert _selector_config(form, CONF_ZONE_B)["options"] == first

    result = await _submit(hass, form, _coupling_input(day_id, day_id))

    _assert_form(result, "user", {CONF_ZONE_B: "same_zone"})
    assert _items(entry, SUBENTRY_COUPLING) == []


async def test_couplings_of_a_triangle_are_accepted(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """One zone may be coupled with many."""
    a_id, b_id, c_id = await _add_zones(hass, entry, "A", "B", "C")

    await _add_coupling(hass, entry, a_id, b_id)
    await _add_coupling(hass, entry, b_id, c_id)
    await _add_coupling(hass, entry, a_id, c_id)

    assert [
        {coupling.zone_a, coupling.zone_b} for coupling in _model(entry).couplings
    ] == [{a_id, b_id}, {b_id, c_id}, {a_id, c_id}]
    assert _model(entry).exclusions == ()


async def test_change_of_a_coupling_is_checked_like_a_new_one(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The changed coupling is no duplicate of itself, another pair is."""
    a_id, b_id, c_id = await _add_zones(hass, entry, "A", "B", "C")
    first_id = await _add_coupling(hass, entry, a_id, b_id)
    second_id = await _add_coupling(hass, entry, b_id, c_id)
    lower, higher = sorted((b_id, c_id))

    form = await _start(hass, entry, SUBENTRY_COUPLING, second_id)
    _assert_form(form, "reconfigure", {})
    assert _suggested_values(form) == _coupling_input(lower, higher)
    for pair, error in (
        ((b_id, a_id), "duplicate_coupling"),
        ((c_id, c_id), "same_zone"),
    ):
        form = await _submit(hass, form, _coupling_input(*pair))
        _assert_form(form, "reconfigure", {CONF_ZONE_B: error})
    result = await _submit(hass, form, _coupling_input(c_id, b_id))

    _assert_abort(result, "reconfigure_successful")
    assert [coupling.subentry_id for coupling in _model(entry).couplings] == [
        first_id,
        second_id,
    ]
    assert _model(entry).exclusions == ()


async def test_changed_pair_changes_the_unique_id(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The former pair is free again, the new one is taken."""
    a_id, b_id, c_id = await _add_zones(hass, entry, "A", "B", "C")
    coupling_id = await _add_coupling(hass, entry, a_id, b_id)
    lower, higher = sorted((a_id, c_id))
    form = await _start(hass, entry, SUBENTRY_COUPLING, coupling_id)

    result = await _submit(hass, form, _coupling_input(c_id, a_id))

    _assert_abort(result, "reconfigure_successful")
    item = entry.subentries[coupling_id]
    assert dict(_data(item)) == {CONF_ZONE_A: lower, CONF_ZONE_B: higher}
    assert item.unique_id == f"{lower}_{higher}"
    assert item.title == " - ".join(
        entry.subentries[zone_id].title for zone_id in (lower, higher)
    )
    await _add_coupling(hass, entry, b_id, a_id)
    assert len(_model(entry).couplings) == 2


async def test_coupling_with_a_taken_unique_id_is_not_stored(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A damaged coupling still holds its unique_id; HA ends the flow."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    lower, higher = sorted((day_id, night_id))
    data: MappingProxyType[str, object] = MappingProxyType({})
    damaged = ConfigSubentry(
        data=data,
        subentry_type=SUBENTRY_COUPLING,
        title="Stored",
        unique_id=f"{lower}_{higher}",
    )
    assert hass.config_entries.async_add_subentry(entry, damaged)
    await hass.async_block_till_done()
    form = await _start(hass, entry, SUBENTRY_COUPLING)

    result = await _submit(hass, form, _coupling_input(day_id, night_id))

    _assert_abort(result, "already_configured")
    assert len(_items(entry, SUBENTRY_COUPLING)) == 1


async def test_coupling_needs_two_zones(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Adding and changing a coupling end with a reason with fewer than two."""
    _assert_abort(await _start(hass, entry, SUBENTRY_COUPLING), "not_enough_zones")
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    day_id = await _add_zone(hass, entry, "Day", circuit_id)
    _assert_abort(await _start(hass, entry, SUBENTRY_COUPLING), "not_enough_zones")
    night_id = await _add_zone(hass, entry, "Night", circuit_id)
    coupling_id = await _add_coupling(hass, entry, day_id, night_id)

    await _remove(hass, entry, night_id)

    form = await _start(hass, entry, SUBENTRY_COUPLING, coupling_id)
    _assert_abort(form, "not_enough_zones")


async def test_coupling_of_a_removed_zone_stays_out_of_the_model(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A new zone of the same name does not revive it."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    day_id = await _add_zone(hass, entry, "Day", circuit_id)
    night_id = await _add_zone(hass, entry, "Night", circuit_id)
    coupling_id = await _add_coupling(hass, entry, day_id, night_id)

    await _remove(hass, entry, night_id)
    new_night_id = await _add_zone(hass, entry, "Night", circuit_id)

    assert _model(entry).couplings == ()
    # The new zone has the old name, but the coupling does not refer to it.
    reason = ExclusionReason.MISSING_ZONE
    assert _model(entry).exclusions == (
        Exclusion(coupling_id, ItemKind.COUPLING, reason, (Reference(reason),)),
    )
    form = await _start(hass, entry, SUBENTRY_COUPLING, coupling_id)
    assert list(_suggested_values(form).values()) == [day_id]
    new_id = await _add_coupling(hass, entry, day_id, new_night_id)
    assert [coupling.subentry_id for coupling in _model(entry).couplings] == [new_id]


@pytest.mark.parametrize(
    "gone", [(CONF_ZONE_A,), (CONF_ZONE_B,), (CONF_ZONE_A, CONF_ZONE_B)]
)
async def test_zone_removed_while_the_coupling_form_is_open(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, gone: tuple[str, ...]
) -> None:
    """The field of each gone zone gets the error, the other one keeps its zone."""
    day_id, night_id, study_id, hall_id = await _add_zones(
        hass, entry, "Day", "Night", "Study", "Hall"
    )
    chosen = {CONF_ZONE_A: day_id, CONF_ZONE_B: night_id}
    form = await _start(hass, entry, SUBENTRY_COUPLING)
    for field in gone:
        await _remove(hass, entry, chosen[field])

    result = await _submit(hass, form, _coupling_input(day_id, night_id))

    _assert_form(result, "user", dict.fromkeys(gone, "missing_zone"))
    assert _suggested_values(result) == {
        field: zone_id for field, zone_id in chosen.items() if field not in gone
    }
    result = await _submit(hass, result, _coupling_input(study_id, hall_id))
    _assert_created(result)


@pytest.mark.parametrize("missing", [CONF_ZONE_A, CONF_ZONE_B])
async def test_coupling_without_one_of_its_zones_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, missing: str
) -> None:
    """Both zones are required."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    form = await _start(hass, entry, SUBENTRY_COUPLING)
    user_input = _coupling_input(day_id, night_id)
    del user_input[missing]

    errors = await _schema_errors(hass, form, user_input)

    assert list(errors) == [missing]
    assert _items(entry, SUBENTRY_COUPLING) == []


async def test_damaged_rooms_and_couplings_do_not_break_the_forms(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The forms compare with every stored item, also one with damaged data."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    valve_id = await _add_switch(hass, entry, "Valve")
    damaged: tuple[tuple[str, dict[str, object]], ...] = (
        (SUBENTRY_ROOM, {CONF_ZONE_ID: day_id}),
        (SUBENTRY_ROOM, {CONF_ZONE_ID: [day_id], CONF_DEVICE_IDS: [valve_id]}),
        (SUBENTRY_COUPLING, {CONF_ZONE_A: [day_id], CONF_ZONE_B: night_id}),
        (SUBENTRY_COUPLING, {CONF_ZONE_A: day_id, CONF_ZONE_B: [night_id]}),
    )
    for subentry_type, stored in damaged:
        _add_stored(hass, entry, subentry_type, stored)
    await hass.async_block_till_done()

    room_id = await _add_room(hass, entry, "Living", day_id, valve_id)
    coupling_id = await _add_coupling(hass, entry, day_id, night_id)

    assert [room.subentry_id for room in _model(entry).rooms] == [room_id]
    assert [item.subentry_id for item in _model(entry).couplings] == [coupling_id]
    assert [item.reason for item in _model(entry).exclusions] == (
        [ExclusionReason.INVALID_DATA] * len(damaged)
    )


async def test_renaming_a_zone_keeps_its_coupling(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A coupling refers to its zones by subentry_id."""
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    day_id = await _add_zone(hass, entry, "Day", circuit_id)
    night_id = await _add_zone(hass, entry, "Night", circuit_id)
    coupling_id = await _add_coupling(hass, entry, day_id, night_id)
    form = await _start(hass, entry, SUBENTRY_ZONE, night_id)
    user_input: dict[str, object] = {CONF_NAME: "Sleep", CONF_CIRCUIT_ID: circuit_id}

    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    assert _model(entry).couplings == (
        Coupling(coupling_id, *sorted((day_id, night_id))),
    )
    assert _model(entry).exclusions == ()


async def _rename_zone_in_form(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    zone_id: str,
    name: str,
) -> None:
    circuit_id = _data(entry.subentries[zone_id])[CONF_CIRCUIT_ID]
    form = await _start(hass, entry, SUBENTRY_ZONE, zone_id)
    user_input: dict[str, object] = {CONF_NAME: name, CONF_CIRCUIT_ID: circuit_id}
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")


@pytest.mark.parametrize("by_command", [False, True])
async def test_renaming_a_zone_retitles_its_couplings_in_one_reload(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    hass_ws_client: object,
    setups: list[str],
    by_command: bool,
) -> None:
    """The title follows the zone, in the order of the pair; nothing else changes."""
    day_id, night_id, hall_id = await _add_zones(hass, entry, "Day", "Night", "Hall")
    first_id = await _add_coupling(hass, entry, night_id, day_id)
    second_id = await _add_coupling(hass, entry, hall_id, day_id)
    other_id = await _add_coupling(hass, entry, night_id, hall_id)
    before = {
        item_id: (dict(_data(item)), item.unique_id)
        for item_id, item in entry.subentries.items()
    }
    other_title = entry.subentries[other_id].title
    config: dict[str, object] = {}
    assert await async_setup_component(hass, "config", config)
    connect = cast(
        "Callable[[HomeAssistant], Coroutine[object, object, SocketClient]]",
        hass_ws_client,
    )
    client = await connect(hass)
    setups.clear()

    if by_command:
        command: dict[str, object] = {
            "type": "config_entries/subentries/update",
            "entry_id": entry.entry_id,
            "subentry_id": day_id,
            "title": "Attic",
        }
        await client.send_json_auto_id(command)
        response = cast("Mapping[str, object]", await client.receive_json())
        assert response["success"] is True
        await hass.async_block_till_done()
    else:
        await _rename_zone_in_form(hass, entry, day_id, "Attic")

    assert len(setups) == 1
    assert entry.state is ConfigEntryState.LOADED
    names = {day_id: "Attic", night_id: "Night", hall_id: "Hall"}
    for coupling_id, other_zone in ((first_id, night_id), (second_id, hall_id)):
        lower, higher = sorted((day_id, other_zone))
        title = entry.subentries[coupling_id].title
        assert title == f"{names[lower]} - {names[higher]}"
    assert entry.subentries[other_id].title == other_title
    assert {
        item_id: (dict(_data(item)), item.unique_id)
        for item_id, item in entry.subentries.items()
    } == before


async def test_removing_a_coupling_frees_its_zones(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The model has no pair and the pair can be added again."""
    day_id, night_id = await _add_zones(hass, entry, "Day", "Night")
    coupling_id = await _add_coupling(hass, entry, day_id, night_id)

    await _remove(hass, entry, coupling_id)

    assert _model(entry).couplings == ()
    await _add_coupling(hass, entry, night_id, day_id)
    assert len(_model(entry).couplings) == 1


# --- References to items that are gone --------------------------------------------


class Panel:
    """The requests with which the panel of HA opens and submits a form."""

    def __init__(self, client: HttpClient, entry_id: str) -> None:
        """Take the client of an administrator."""
        self._client = client
        self._entry_id = entry_id

    async def _post(self, path: str, body: dict[str, object]) -> Mapping[str, object]:
        url = f"/api/config/config_entries/subentries/flow{path}"
        response = await self._client.post(url, json=body)
        assert response.status == 200
        return cast("Mapping[str, object]", await response.json())

    async def open(
        self, subentry_type: str, subentry_id: str | None = None
    ) -> Mapping[str, object]:
        """Open the add form, or the change form of the given item."""
        body: dict[str, object] = {"handler": [self._entry_id, subentry_type]}
        if subentry_id is not None:
            body["subentry_id"] = subentry_id
        return await self._post("", body)

    async def submit(
        self, form: Mapping[str, object], user_input: dict[str, object]
    ) -> Mapping[str, object]:
        """Submit the form with the entered values."""
        return await self._post(f"/{form['flow_id']}", user_input)


@pytest.fixture()
async def panel(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, hass_client: object
) -> Panel:
    """Return the panel of HA, opened on the page of the integration."""
    config: dict[str, object] = {}
    assert await async_setup_component(hass, "config", config)
    connect = cast("Callable[[], Coroutine[object, object, HttpClient]]", hass_client)
    return Panel(await connect(), entry.entry_id)


REFERENCES = pytest.mark.parametrize(
    ("subentry_type", "field", "error"),
    [
        (SUBENTRY_ZONE, CONF_CIRCUIT_ID, "missing_circuit"),
        (SUBENTRY_ROOM, CONF_ZONE_ID, "missing_zone"),
        (SUBENTRY_COUPLING, CONF_ZONE_A, "missing_zone"),
        (SUBENTRY_COUPLING, CONF_ZONE_B, "missing_zone"),
    ],
)


async def _add_referring_item(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, subentry_type: str
) -> ConfigSubentry:
    """Add an item of the type; enough others stay when one it refers to goes."""
    ground_id = await _add_circuit(hass, entry, "Ground floor")
    upper_id = await _add_circuit(hass, entry, "Upper floor")
    day_id = await _add_zone(hass, entry, "Day", ground_id)
    night_id = await _add_zone(hass, entry, "Night", upper_id)
    await _add_zone(hass, entry, "Hall", upper_id)
    item_id = day_id
    if subentry_type == SUBENTRY_ROOM:
        item_id = await _add_room(hass, entry, "Living", day_id)
    elif subentry_type == SUBENTRY_COUPLING:
        item_id = await _add_coupling(hass, entry, day_id, night_id)
    return entry.subentries[item_id]


def _entered(item: ConfigSubentry, name: str) -> dict[str, object]:
    """Return the values of the item as its form sends them."""
    values = dict(_data(item))
    if item.subentry_type != SUBENTRY_COUPLING:
        values[CONF_NAME] = name
    return values


def _offered_ids(form: Mapping[str, object], field: str) -> list[str]:
    """Return the subentry_ids the list of a field offers in the panel."""
    selector = cast(
        "Mapping[str, Mapping[str, list[dict[str, str]]]]",
        _panel_field(form, field)["selector"],
    )
    return [option["value"] for option in selector["select"]["options"]]


def _assert_empty_choice(form: Mapping[str, object], field: str, error: str) -> None:
    """The form has the error, and nothing the panel could fill the field with."""
    assert form["errors"] == {field: error}
    shown = _panel_field(form, field)
    # The panel puts the first option into a required list without a suggestion.
    assert shown.get("required") is not True
    assert "default" not in shown
    assert "description" not in shown


@REFERENCES
async def test_reference_to_an_existing_item_is_required(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    panel: Panel,
    subentry_type: str,
    field: str,
    error: str,
) -> None:
    """Adding, and changing an item whose reference is fine, stay as they are."""
    item = await _add_referring_item(hass, entry, subentry_type)

    new = await panel.open(subentry_type)
    change = await panel.open(subentry_type, item.subentry_id)

    assert new["errors"] == {}
    assert _panel_field(new, field)["required"] is True
    assert change["errors"] == {}
    shown = _panel_field(change, field)
    assert shown["required"] is True
    assert shown["description"] == {"suggested_value": _data(item)[field]}


@REFERENCES
async def test_change_after_the_referred_item_was_removed_needs_a_choice(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    panel: Panel,
    subentry_type: str,
    field: str,
    error: str,
) -> None:
    """A change of the name alone does not move the item to the first one offered."""
    item = await _add_referring_item(hass, entry, subentry_type)
    before = dict(_data(item))
    title = item.title
    gone_id = before[field]
    assert isinstance(gone_id, str)
    await _remove(hass, entry, gone_id)

    form = await panel.open(subentry_type, item.subentry_id)

    _assert_empty_choice(form, field, error)
    # The other side of a coupling still exists, so it stays required.
    for other in {CONF_ZONE_A, CONF_ZONE_B} & set(before) - {field}:
        shown = _panel_field(form, other)
        assert shown["required"] is True
        assert shown["description"] == {"suggested_value": before[other]}

    user_input = _entered(item, "Renamed")
    del user_input[field]
    form = await panel.submit(form, user_input)

    _assert_empty_choice(form, field, error)
    assert dict(_data(item)) == before
    assert item.title == title

    offered = _offered_ids(form, field)
    assert gone_id not in offered
    chosen = next(value for value in offered if value not in user_input.values())
    result = await panel.submit(form, {**user_input, field: chosen})
    assert result["reason"] == "reconfigure_successful"
    assert chosen in _data(item).values()
    assert gone_id not in _data(item).values()


@pytest.mark.parametrize("change", [False, True])
@REFERENCES
async def test_item_removed_while_a_form_is_open_needs_another_choice(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    panel: Panel,
    subentry_type: str,
    field: str,
    error: str,
    change: bool,
) -> None:
    """The refused form does not offer the first item as if it was chosen."""
    item = await _add_referring_item(hass, entry, subentry_type)
    before = dict(_data(item))
    count = len(_items(entry, subentry_type))
    form = await panel.open(subentry_type, item.subentry_id if change else None)
    gone_id = before[field]
    assert isinstance(gone_id, str)
    await _remove(hass, entry, gone_id)
    user_input = _entered(item, "Other")

    form = await panel.submit(form, user_input)

    _assert_empty_choice(form, field, error)
    del user_input[field]
    form = await panel.submit(form, user_input)
    _assert_empty_choice(form, field, error)
    assert dict(_data(item)) == before
    assert len(_items(entry, subentry_type)) == count


@pytest.mark.parametrize(
    ("subentry_type", "field", "error"),
    [
        (SUBENTRY_ZONE, CONF_CIRCUIT_ID, "missing_circuit"),
        (SUBENTRY_ROOM, CONF_ZONE_ID, "missing_zone"),
    ],
)
async def test_taken_name_and_removed_reference_are_both_shown(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    panel: Panel,
    subentry_type: str,
    field: str,
    error: str,
) -> None:
    """The administrator learns of both at once, not one after the other."""
    item = await _add_referring_item(hass, entry, subentry_type)
    count = len(_items(entry, subentry_type))
    gone_id = _data(item)[field]
    assert isinstance(gone_id, str)
    form = await panel.open(subentry_type)
    await _remove(hass, entry, gone_id)

    form = await panel.submit(form, _entered(item, item.title))

    assert form["errors"] == {CONF_NAME: "duplicate_name", field: error}
    assert len(_items(entry, subentry_type)) == count


# --- Source lists of zones and circuits -------------------------------------------


def _listed(*device_ids: str) -> list[object]:
    """Return a source list of sensors in the stored form, the best first."""
    return [{"kind": "sensor", "device_id": item} for item in device_ids]


def _zone_input(
    name: str, circuit_id: str, *sources: str, key: str = "floor_sources"
) -> dict[str, object]:
    """Return what the panel sends: it leaves an empty list out."""
    user_input: dict[str, object] = {CONF_NAME: name, CONF_CIRCUIT_ID: circuit_id}
    if sources:
        user_input[key] = list(sources)
    return user_input


def _circuit_input(name: str, *sources: str) -> dict[str, object]:
    user_input: dict[str, object] = {CONF_NAME: name}
    if sources:
        user_input["water_sources"] = list(sources)
    return user_input


async def _add_listed_zone(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    name: str,
    circuit_id: str,
    *sources: str,
) -> str:
    form = await _start(hass, entry, SUBENTRY_ZONE)
    _assert_created(await _submit(hass, form, _zone_input(name, circuit_id, *sources)))
    return _item(entry, SUBENTRY_ZONE, name).subentry_id


async def _add_listed_circuit(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    name: str,
    *sources: str,
) -> str:
    form = await _start(hass, entry, SUBENTRY_CIRCUIT)
    _assert_created(await _submit(hass, form, _circuit_input(name, *sources)))
    return _item(entry, SUBENTRY_CIRCUIT, name).subentry_id


def _input_sources(
    entry: PredictiveRegulatorConfigEntry, quantity: Quantity, owner_id: str | None
) -> tuple[str, ...]:
    """Return the devices of the sources of an input of the model, in order."""
    input_id = InputId(quantity, owner_id)
    found = [item for item in _model(entry).inputs if item.input_id == input_id]
    assert len(found) == 1
    return tuple(source.device_id for source in found[0].sources)


def _floor_sources(
    entry: PredictiveRegulatorConfigEntry, zone_id: str
) -> tuple[str, ...]:
    return _input_sources(entry, Quantity.FLOOR_TEMPERATURE, zone_id)


def _water_sources(
    entry: PredictiveRegulatorConfigEntry, circuit_id: str
) -> tuple[str, ...]:
    return _input_sources(entry, Quantity.WATER_TEMPERATURE, circuit_id)


async def _set_home_lists(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    options: dict[str, object],
) -> None:
    assert hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()


async def test_zones_and_circuits_keep_their_own_lists_in_the_order_of_choosing(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The order is that of choosing, not of adding the sensors."""
    one, two, three, four = [
        await _add_sensor(hass, entry, name) for name in ("One", "Two", "Three", "Four")
    ]
    ground = await _add_listed_circuit(hass, entry, "Ground", two, one)
    upper = await _add_listed_circuit(hass, entry, "Upper", one)
    day = await _add_listed_zone(hass, entry, "Day", ground, four, three)
    night = await _add_listed_zone(hass, entry, "Night", upper, three)

    assert _data(entry.subentries[ground]) == {"water_sources": _listed(two, one)}
    assert _data(entry.subentries[day]) == {
        CONF_CIRCUIT_ID: ground,
        "floor_sources": _listed(four, three),
    }
    assert _water_sources(entry, ground) == (two, one)
    assert _water_sources(entry, upper) == (one,)
    assert _floor_sources(entry, day) == (four, three)
    assert _floor_sources(entry, night) == (three,)
    assert _model(entry).exclusions == ()
    zone_form = await _start(hass, entry, SUBENTRY_ZONE, day)
    assert _suggested_values(zone_form)["floor_sources"] == [four, three]
    circuit_form = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
    assert _suggested_values(circuit_form)["water_sources"] == [two, one]


async def test_renaming_and_moving_an_item_keep_its_list(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The panel sends back the list the form shows."""
    probe = await _add_sensor(hass, entry, "Probe")
    water = await _add_sensor(hass, entry, "Pipe")
    ground = await _add_listed_circuit(hass, entry, "Ground", water)
    upper = await _add_listed_circuit(hass, entry, "Upper")
    day = await _add_listed_zone(hass, entry, "Day", ground, probe)

    zone_form = await _start(hass, entry, SUBENTRY_ZONE, day)
    changed = _suggested_values(zone_form) | {
        CONF_NAME: "Living",
        CONF_CIRCUIT_ID: upper,
    }
    _assert_abort(await _submit(hass, zone_form, changed), "reconfigure_successful")
    circuit_form = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
    renamed = _suggested_values(circuit_form) | {CONF_NAME: "Cellar"}
    _assert_abort(await _submit(hass, circuit_form, renamed), "reconfigure_successful")

    assert _data(entry.subentries[day]) == {
        CONF_CIRCUIT_ID: upper,
        "floor_sources": _listed(probe),
    }
    assert _data(entry.subentries[ground]) == {"water_sources": _listed(water)}
    assert _floor_sources(entry, day) == (probe,)
    assert _water_sources(entry, ground) == (water,)


async def test_choosing_the_sensors_again_changes_the_order_of_a_list(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The new order is stored and used, not the one the list had before."""
    one, two, three, four = [
        await _add_sensor(hass, entry, name) for name in ("One", "Two", "Three", "Four")
    ]
    ground = await _add_listed_circuit(hass, entry, "Ground", one, two)
    day = await _add_listed_zone(hass, entry, "Day", ground, three, four)

    circuit_form = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
    _assert_abort(
        await _submit(hass, circuit_form, _circuit_input("Ground", two, one)),
        "reconfigure_successful",
    )
    zone_form = await _start(hass, entry, SUBENTRY_ZONE, day)
    _assert_abort(
        await _submit(hass, zone_form, _zone_input("Day", ground, four, three)),
        "reconfigure_successful",
    )

    assert _data(entry.subentries[ground])["water_sources"] == _listed(two, one)
    assert _data(entry.subentries[day])["floor_sources"] == _listed(four, three)
    assert _water_sources(entry, ground) == (two, one)
    assert _floor_sources(entry, day) == (four, three)


async def test_taking_every_sensor_off_a_list_empties_it(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The panel sends no key for an empty list."""
    probe = await _add_sensor(hass, entry, "Probe")
    water = await _add_sensor(hass, entry, "Pipe")
    ground = await _add_listed_circuit(hass, entry, "Ground", water)
    day = await _add_listed_zone(hass, entry, "Day", ground, probe)

    zone_form = await _start(hass, entry, SUBENTRY_ZONE, day)
    _assert_abort(
        await _submit(hass, zone_form, _zone_input("Day", ground)),
        "reconfigure_successful",
    )
    circuit_form = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
    _assert_abort(
        await _submit(hass, circuit_form, _circuit_input("Ground")),
        "reconfigure_successful",
    )

    assert _data(entry.subentries[day]) == {CONF_CIRCUIT_ID: ground}
    assert _data(entry.subentries[ground]) == {}
    assert _floor_sources(entry, day) == ()
    assert _water_sources(entry, ground) == ()


async def test_sensor_of_a_disabled_entity_stays_on_a_zone_list(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The model leaves it out for now; a change of the zone must not drop it."""
    probe = await _add_sensor(hass, entry, "Probe")
    ground = await _add_listed_circuit(hass, entry, "Ground")
    day = await _add_listed_zone(hass, entry, "Day", ground, probe)
    er.async_get(hass).async_update_entity(
        "sensor.probe", disabled_by=er.RegistryEntryDisabler.USER
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_ZONE, day)

    _assert_form(form, "reconfigure", {})
    assert _suggested_values(form)["floor_sources"] == [probe]
    changed = _zone_input("Living", ground, probe)
    _assert_abort(await _submit(hass, form, changed), "reconfigure_successful")
    assert _data(entry.subentries[day])["floor_sources"] == _listed(probe)


@pytest.mark.parametrize("subentry_type", [SUBENTRY_ZONE, SUBENTRY_CIRCUIT])
async def test_removed_sensor_of_a_list_is_said_when_the_change_form_opens(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """The other sensors are suggested, and saving them drops the removed one."""
    gone = await _add_sensor(hass, entry, "Gone")
    kept = await _add_sensor(hass, entry, "Kept")
    ground = await _add_listed_circuit(hass, entry, "Ground", gone, kept)
    day = await _add_listed_zone(hass, entry, "Day", ground)
    field, item_id = "water_sources", ground
    user_input = _circuit_input("Ground", kept)
    if subentry_type == SUBENTRY_ZONE:
        form = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
        await _submit(hass, form, _circuit_input("Ground"))
        form = await _start(hass, entry, SUBENTRY_ZONE, day)
        await _submit(hass, form, _zone_input("Day", ground, gone, kept))
        field, item_id = "floor_sources", day
        user_input = _zone_input("Day", ground, kept)
    await _remove(hass, entry, gone)

    form = await _start(hass, entry, subentry_type, item_id)

    _assert_form(form, "reconfigure", {field: "missing_device"})
    assert _suggested_values(form)[field] == [kept]
    _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")
    assert _data(entry.subentries[item_id])[field] == _listed(kept)


@pytest.mark.parametrize(
    "stored",
    ["probe", [{"kind": "pump", "device_id": "x"}]],
    ids=["no list", "damaged entry"],
)
async def test_unreadable_list_is_said_when_the_change_form_opens(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    stored: object,
) -> None:
    """Saving would drop what cannot be read, so the form must not be silent."""
    ground = await _add_listed_circuit(hass, entry, "Ground")
    circuit = entry.subentries[ground]
    data: dict[str, object] = {"water_sources": stored}
    assert hass.config_entries.async_update_subentry(entry, circuit, data=data)
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)

    _assert_form(form, "reconfigure", {"water_sources": "missing_device"})
    assert "water_sources" not in _suggested_values(form)
    _assert_abort(
        await _submit(hass, form, _circuit_input("Ground")),
        "reconfigure_successful",
    )
    assert _data(entry.subentries[ground]) == {}


async def test_sensor_removed_while_a_zone_form_is_open_is_refused(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The form stores no reference to an item that is gone."""
    gone = await _add_sensor(hass, entry, "Gone")
    kept = await _add_sensor(hass, entry, "Kept")
    ground = await _add_listed_circuit(hass, entry, "Ground")
    form = await _start(hass, entry, SUBENTRY_ZONE)
    await _remove(hass, entry, gone)

    result = await _submit(hass, form, _zone_input("Day", ground, gone, kept))

    _assert_form(result, "user", {"floor_sources": "missing_device"})
    assert _suggested_values(result) == _zone_input("Day", ground, kept)
    assert _items(entry, SUBENTRY_ZONE) == []


async def test_list_offers_temperature_sensors_only(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """No humidity sensor, switch or solar sensor is a source of a temperature."""
    probe = await _add_sensor(hass, entry, "Probe")
    await _add_sensor(hass, entry, "Damp", HUMIDITY)
    await _add_switch(hass, entry, "Valve")
    await _add_solar(hass, entry, "Roof")
    ground = await _add_listed_circuit(hass, entry, "Ground")

    zone = await _start(hass, entry, SUBENTRY_ZONE)
    circuit = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)

    for form, field in ((zone, "floor_sources"), (circuit, "water_sources")):
        config = _selector_config(form, field)
        assert config["multiple"] is True
        assert config["options"] == [{"value": probe, "label": "Probe"}]


async def test_items_are_saved_without_any_sensor(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A list without a sensor to offer does not block the form."""
    ground = await _add_listed_circuit(hass, entry, "Ground")

    day = await _add_listed_zone(hass, entry, "Day", ground)

    assert _data(entry.subentries[day]) == {CONF_CIRCUIT_ID: ground}
    assert _floor_sources(entry, day) == ()


async def test_sensor_sent_twice_is_stored_once(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A list holds a sensor once."""
    one = await _add_sensor(hass, entry, "One")
    two = await _add_sensor(hass, entry, "Two")

    ground = await _add_listed_circuit(hass, entry, "Ground", two, one, two)

    assert _data(entry.subentries[ground]) == {"water_sources": _listed(two, one)}


async def test_sensor_of_a_room_is_refused_on_the_lists(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A room of a removed zone still holds its sensor."""
    air = await _add_sensor(hass, entry, "Air")
    ground = await _add_listed_circuit(hass, entry, "Ground")
    day = await _add_listed_zone(hass, entry, "Day", ground)
    await _add_room(hass, entry, "Living", day, air)

    zone = await _start(hass, entry, SUBENTRY_ZONE, day)
    result = await _submit(hass, zone, _zone_input("Day", ground, air))
    _assert_form(result, "reconfigure", {"floor_sources": "sensor_in_room"})
    await _remove(hass, entry, day)
    circuit = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
    result = await _submit(hass, circuit, _circuit_input("Ground", air))

    _assert_form(result, "reconfigure", {"water_sources": "sensor_in_room"})
    assert _suggested_values(result) == _circuit_input("Ground", air)
    assert _data(entry.subentries[ground]) == {}


@pytest.mark.parametrize("place", ["floor", "water", "outdoor"])
async def test_sensor_of_a_list_is_refused_in_a_room(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, place: str
) -> None:
    """One role: a room or the lists."""
    probe = await _add_sensor(hass, entry, "Probe")
    ground = await _add_listed_circuit(
        hass, entry, "Ground", *([probe] if place == "water" else [])
    )
    day = await _add_listed_zone(
        hass, entry, "Day", ground, *([probe] if place == "floor" else [])
    )
    if place == "outdoor":
        await _set_home_lists(hass, entry, {"outdoor_sources": _listed(probe)})

    form = await _start(hass, entry, SUBENTRY_ROOM)
    result = await _submit(hass, form, _room_input("Living", day, probe))

    _assert_form(result, "user", {CONF_DEVICE_IDS: "sensor_on_source_list"})
    assert _items(entry, SUBENTRY_ROOM) == []


@pytest.mark.parametrize("left_out", ["zone", "sensor"])
async def test_sensor_of_a_list_the_model_leaves_out_is_refused_in_a_room(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, left_out: str
) -> None:
    """The stored list counts: its zone can get a circuit, or the sensor its entity."""
    probe = await _add_sensor(hass, entry, "Probe")
    ground = await _add_listed_circuit(hass, entry, "Ground")
    day = await _add_listed_zone(hass, entry, "Day", ground, probe)
    if left_out == "zone":
        await _remove(hass, entry, ground)
        assert _model(entry).zones == ()
    else:
        er.async_get(hass).async_update_entity(
            "sensor.probe", disabled_by=er.RegistryEntryDisabler.USER
        )
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert _model(entry).devices == ()

    form = await _start(hass, entry, SUBENTRY_ROOM)
    result = await _submit(hass, form, _room_input("Living", day, probe))

    _assert_form(result, "user", {CONF_DEVICE_IDS: "sensor_on_source_list"})
    assert _items(entry, SUBENTRY_ROOM) == []


async def test_list_holding_a_sensor_of_a_room_is_saved_only_without_it(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Data stored past the forms can give a sensor two roles; the room wins."""
    air = await _add_sensor(hass, entry, "Air")
    ground = await _add_listed_circuit(hass, entry, "Ground", air)
    day = await _add_listed_zone(hass, entry, "Day", ground)
    room = await _add_room(hass, entry, "Living", day)
    stored: dict[str, object] = {CONF_ZONE_ID: day, CONF_DEVICE_IDS: [air]}
    assert hass.config_entries.async_update_subentry(
        entry, entry.subentries[room], data=stored
    )
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
    refused = await _submit(hass, form, _suggested_values(form))

    _assert_form(refused, "reconfigure", {"water_sources": "sensor_in_room"})
    _assert_abort(
        await _submit(hass, refused, _circuit_input("Ground")),
        "reconfigure_successful",
    )
    room_form = await _start(hass, entry, SUBENTRY_ROOM, room)
    _assert_abort(
        await _submit(hass, room_form, _suggested_values(room_form)),
        "reconfigure_successful",
    )
    assert _data(entry.subentries[ground]) == {}
    assert _data(entry.subentries[room]) == stored
    assert _model(entry).exclusions == ()


async def test_damaged_list_of_the_home_does_not_block_the_other_forms(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The roles are read from every stored list, also one that is no list."""
    probe = await _add_sensor(hass, entry, "Probe")
    air = await _add_sensor(hass, entry, "Air")
    await _set_home_lists(hass, entry, {"outdoor_sources": "damaged"})

    ground = await _add_listed_circuit(hass, entry, "Ground")
    day = await _add_listed_zone(hass, entry, "Day", ground, probe)
    room = await _add_room(hass, entry, "Living", day, air)

    assert _floor_sources(entry, day) == (probe,)
    assert _data(entry.subentries[room])[CONF_DEVICE_IDS] == [air]


async def test_sensor_on_a_list_that_cannot_take_it_is_free_for_another(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A temperature sensor is no source of the irradiance, so it has no role there."""
    probe = await _add_sensor(hass, entry, "Probe")
    await _set_home_lists(hass, entry, {"solar_sources": _listed(probe)})
    ground = await _add_listed_circuit(hass, entry, "Ground")

    day = await _add_listed_zone(hass, entry, "Day", ground, probe)

    assert _floor_sources(entry, day) == (probe,)


async def test_sensor_of_a_list_is_refused_for_another_quantity(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Floor, water and outdoor temperature each need their own sensors."""
    floor = await _add_sensor(hass, entry, "Floor")
    water = await _add_sensor(hass, entry, "Pipe")
    outside = await _add_sensor(hass, entry, "Outside")
    ground = await _add_listed_circuit(hass, entry, "Ground", water)
    day = await _add_listed_zone(hass, entry, "Day", ground, floor)
    await _set_home_lists(hass, entry, {"outdoor_sources": _listed(outside)})

    circuit = await _start(hass, entry, SUBENTRY_CIRCUIT, ground)
    result = await _submit(hass, circuit, _circuit_input("Ground", water, floor))
    error = "sensor_of_other_quantity"
    _assert_form(result, "reconfigure", {"water_sources": error})
    zone = await _start(hass, entry, SUBENTRY_ZONE, day)
    result = await _submit(hass, zone, _zone_input("Day", ground, water))
    _assert_form(result, "reconfigure", {"floor_sources": error})
    result = await _submit(hass, result, _zone_input("Day", ground, outside))
    _assert_form(result, "reconfigure", {"floor_sources": error})
    assert _data(entry.subentries[day])["floor_sources"] == _listed(floor)


async def test_zones_and_circuits_share_sensors_of_their_quantity(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Also a list saved again is accepted."""
    floor = await _add_sensor(hass, entry, "Floor")
    water = await _add_sensor(hass, entry, "Pipe")
    ground = await _add_listed_circuit(hass, entry, "Ground", water)
    upper = await _add_listed_circuit(hass, entry, "Upper", water)
    day = await _add_listed_zone(hass, entry, "Day", ground, floor)

    night = await _add_listed_zone(hass, entry, "Night", upper, floor)

    form = await _start(hass, entry, SUBENTRY_ZONE, day)
    saved = await _submit(hass, form, _zone_input("Day", ground, floor))
    _assert_abort(saved, "reconfigure_successful")
    assert _floor_sources(entry, day) == _floor_sources(entry, night) == (floor,)
    assert _water_sources(entry, ground) == _water_sources(entry, upper) == (water,)
    assert _model(entry).exclusions == ()


async def test_removing_a_circuit_removes_its_water_input(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Its zones are left out, so their floor lists are not read."""
    water = await _add_sensor(hass, entry, "Pipe")
    floor = await _add_sensor(hass, entry, "Floor")
    ground = await _add_listed_circuit(hass, entry, "Ground", water)
    day = await _add_listed_zone(hass, entry, "Day", ground, floor)

    await _remove(hass, entry, ground)

    owners = {item.input_id.owner_id for item in _model(entry).inputs}
    assert owners == {None}
    assert [device.subentry_id for device in _model(entry).devices] == [water, floor]
    assert [item.item_id for item in _model(entry).exclusions] == [day]


# --- A list stored in another window -----------------------------------------------

LISTED_ITEMS = pytest.mark.parametrize(
    "subentry_type", [SUBENTRY_ZONE, SUBENTRY_CIRCUIT]
)


class _Listed:
    """A zone or a circuit with a source list, and what its form sends."""

    def __init__(self, subentry_type: str, circuit_id: str, item_id: str) -> None:
        self.subentry_type = subentry_type
        self.item_id = item_id
        self._circuit_id = circuit_id
        self.field = (
            "floor_sources" if subentry_type == SUBENTRY_ZONE else "water_sources"
        )

    def input(self, name: str, *sources: str) -> dict[str, object]:
        if self.subentry_type == SUBENTRY_ZONE:
            return _zone_input(name, self._circuit_id, *sources)
        return _circuit_input(name, *sources)

    async def open(
        self, hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
    ) -> FlowOutcome:
        """Open its change form, as one more window of the panel does."""
        return await _start(hass, entry, self.subentry_type, self.item_id)

    async def save(
        self,
        hass: HomeAssistant,
        entry: PredictiveRegulatorConfigEntry,
        name: str,
        *sources: str,
    ) -> None:
        """Change it in a window of its own."""
        form = await self.open(hass, entry)
        result = await _submit(hass, form, self.input(name, *sources))
        _assert_abort(result, "reconfigure_successful")

    def stored(self, entry: PredictiveRegulatorConfigEntry) -> object:
        return _data(entry.subentries[self.item_id]).get(self.field)


async def _add_listed(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    *sources: str,
) -> _Listed:
    """Add a circuit or a zone "Day" with the sensors on its list."""
    in_circuit = sources if subentry_type == SUBENTRY_CIRCUIT else ()
    ground = await _add_listed_circuit(hass, entry, "Ground", *in_circuit)
    if subentry_type == SUBENTRY_CIRCUIT:
        return _Listed(subentry_type, ground, ground)
    day = await _add_listed_zone(hass, entry, "Day", ground, *sources)
    return _Listed(subentry_type, ground, day)


@pytest.mark.parametrize("shown", [0, 1], ids=["empty list", "list of one"])
@LISTED_ITEMS
async def test_list_stored_in_another_window_is_kept_when_another_field_changes(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    shown: int,
) -> None:
    """The form did not touch its list, so it does not undo the other window."""
    one = await _add_sensor(hass, entry, "One")
    two = await _add_sensor(hass, entry, "Two")
    item = await _add_listed(hass, entry, subentry_type, *[one][:shown])
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", two, one)

    renamed = _suggested_values(first) | {CONF_NAME: "Renamed"}
    result = await _submit(hass, first, renamed)

    _assert_abort(result, "reconfigure_successful")
    assert entry.subentries[item.item_id].title == "Renamed"
    assert item.stored(entry) == _listed(two, one)


@LISTED_ITEMS
async def test_list_emptied_in_a_window_stays_empty_after_a_change_in_another(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """The panel sends no key, and the form showed a sensor: the list was emptied."""
    one = await _add_sensor(hass, entry, "One")
    two = await _add_sensor(hass, entry, "Two")
    item = await _add_listed(hass, entry, subentry_type, one)
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", one, two)

    result = await _submit(hass, first, item.input("Day"))

    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) is None


@LISTED_ITEMS
async def test_new_order_chosen_in_a_window_is_stored_over_a_change_in_another(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """Of two changes of one list the last one stored wins."""
    one = await _add_sensor(hass, entry, "One")
    two = await _add_sensor(hass, entry, "Two")
    three = await _add_sensor(hass, entry, "Three")
    item = await _add_listed(hass, entry, subentry_type, one, two)
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", one, two, three)

    result = await _submit(hass, first, item.input("Day", two, one))

    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) == _listed(two, one)


@pytest.mark.parametrize("fate", ["removed", "moved outside"])
@LISTED_ITEMS
async def test_untouched_list_is_checked_as_stored_not_as_the_form_showed_it(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    fate: str,
) -> None:
    """A sensor the other window took off the list does not refuse this one."""
    old = await _add_sensor(hass, entry, "Old")
    new = await _add_sensor(hass, entry, "New")
    item = await _add_listed(hass, entry, subentry_type, old)
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", new)
    if fate == "removed":
        await _remove(hass, entry, old)
    else:
        await _set_home_lists(hass, entry, {"outdoor_sources": _listed(old)})

    renamed = _suggested_values(first) | {CONF_NAME: "Renamed"}
    result = await _submit(hass, first, renamed)

    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) == _listed(new)


@LISTED_ITEMS
async def test_removed_sensor_of_a_list_stored_in_another_window_is_said_first(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """Saving drops it, so the form says it and shows the list that is left."""
    kept = await _add_sensor(hass, entry, "Kept")
    gone = await _add_sensor(hass, entry, "Gone")
    item = await _add_listed(hass, entry, subentry_type)
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", gone, kept)
    await _remove(hass, entry, gone)

    refused = await _submit(hass, first, item.input("Renamed"))

    _assert_form(refused, "reconfigure", {item.field: "missing_device"})
    assert _suggested_values(refused) == item.input("Renamed", kept)
    result = await _submit(hass, refused, item.input("Renamed", kept))
    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) == _listed(kept)


@LISTED_ITEMS
async def test_refused_form_takes_a_list_stored_in_another_window(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """The list the form did not touch is shown and saved as it is stored now."""
    one = await _add_sensor(hass, entry, "One")
    two = await _add_sensor(hass, entry, "Two")
    item = await _add_listed(hass, entry, subentry_type, one)
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", two)

    refused = await _submit(hass, first, item.input("", one))

    _assert_form(refused, "reconfigure", {CONF_NAME: "name_required"})
    assert _suggested_values(refused)[item.field] == [two]
    result = await _submit(hass, refused, item.input("Renamed", two))
    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) == _listed(two)


@LISTED_ITEMS
async def test_refused_form_keeps_the_list_changed_in_it(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """A change made in another window before the refusal does not replace it."""
    one = await _add_sensor(hass, entry, "One")
    two = await _add_sensor(hass, entry, "Two")
    three = await _add_sensor(hass, entry, "Three")
    item = await _add_listed(hass, entry, subentry_type, one)
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", two)

    refused = await _submit(hass, first, item.input("", three))

    assert _suggested_values(refused)[item.field] == [three]
    result = await _submit(hass, refused, item.input("Day", three))
    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) == _listed(three)


@LISTED_ITEMS
async def test_list_emptied_after_a_refusal_stays_empty(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """The refused form showed the sensor of the other window: it was taken off."""
    one = await _add_sensor(hass, entry, "One")
    item = await _add_listed(hass, entry, subentry_type)
    first = await item.open(hass, entry)
    await item.save(hass, entry, "Day", one)
    refused = await _submit(hass, first, item.input(""))
    _assert_form(refused, "reconfigure", {CONF_NAME: "name_required"})
    assert _suggested_values(refused)[item.field] == [one]

    result = await _submit(hass, refused, item.input("Day"))

    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) is None


@LISTED_ITEMS
async def test_list_changed_before_a_refusal_is_stored_over_a_later_window(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
) -> None:
    """Of two changes of one list the last one stored wins, after a refusal too."""
    one = await _add_sensor(hass, entry, "One")
    two = await _add_sensor(hass, entry, "Two")
    three = await _add_sensor(hass, entry, "Three")
    item = await _add_listed(hass, entry, subentry_type, one)
    first = await item.open(hass, entry)
    refused = await _submit(hass, first, item.input("", two))
    _assert_form(refused, "reconfigure", {CONF_NAME: "name_required"})
    await item.save(hass, entry, "Day", three)

    result = await _submit(hass, refused, item.input("Day", two))

    _assert_abort(result, "reconfigure_successful")
    assert item.stored(entry) == _listed(two)


async def test_room_with_a_sensor_that_is_also_on_a_list_cannot_even_be_renamed(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Data stored past the forms can give a sensor two roles; one has to go."""
    air = await _add_sensor(hass, entry, "Air")
    ground = await _add_listed_circuit(hass, entry, "Ground")
    day = await _add_listed_zone(hass, entry, "Day", ground)
    room = await _add_room(hass, entry, "Living", day, air)
    data: dict[str, object] = {"water_sources": _listed(air)}
    assert hass.config_entries.async_update_subentry(
        entry, entry.subentries[ground], data=data
    )
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_ROOM, room)
    renamed = _suggested_values(form) | {CONF_NAME: "Lounge"}
    result = await _submit(hass, form, renamed)

    _assert_form(result, "reconfigure", {CONF_DEVICE_IDS: "sensor_on_source_list"})
    assert entry.subentries[room].title == "Living"


# --- Solar sensors ----------------------------------------------------------------


async def _add_solar(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, name: str
) -> str:
    """Add a solar sensor device with an entity of its own."""
    entity_id = f"sensor.{name.lower()}"
    _register(hass, entity_id, "irradiance")
    return await _add_device(hass, entry, SOLAR, name, entity_id)


async def test_solar_sensor_with_the_class_of_its_integration_is_accepted(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """The class set by the integration counts when the user set none."""
    solar = await _add_solar(hass, entry, "Roof")

    assert _model(entry).devices == (
        Device(solar, "Roof", DeviceKind.SOLAR_SENSOR, "sensor.roof", None),
    )


async def test_room_does_not_offer_solar_sensors_and_says_one_it_holds(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """A stored room with a solar sensor is said when its form opens."""
    probe = await _add_sensor(hass, entry, "Probe")
    solar = await _add_solar(hass, entry, "Roof")
    (day,) = await _add_zones(hass, entry, "Day")
    room = await _add_room(hass, entry, "Living", day, probe)
    form = await _start(hass, entry, SUBENTRY_ROOM)
    assert _selector_config(form, CONF_DEVICE_IDS)["options"] == [
        {"value": probe, "label": "Probe"}
    ]
    stored: dict[str, object] = {CONF_ZONE_ID: day, CONF_DEVICE_IDS: [probe, solar]}
    assert hass.config_entries.async_update_subentry(
        entry, entry.subentries[room], data=stored
    )
    await hass.async_block_till_done()

    form = await _start(hass, entry, SUBENTRY_ROOM, room)

    _assert_form(form, "reconfigure", {CONF_DEVICE_IDS: "solar_sensor_in_room"})
    assert _suggested_values(form)[CONF_DEVICE_IDS] == [probe]
    saved = await _submit(hass, form, _room_input("Living", day, probe))
    _assert_abort(saved, "reconfigure_successful")
    assert _model(entry).exclusions == ()


# --- Item types -------------------------------------------------------------------


def test_every_item_type_has_a_form(entry: PredictiveRegulatorConfigEntry) -> None:
    """The texts are checked for SUBENTRY_TYPES, so the forms have the same types."""
    flows = PredictiveRegulatorConfigFlow.async_get_supported_subentry_types(
        cast("ConfigEntry[object]", entry)
    )

    assert set(flows) == set(SUBENTRY_TYPES)


# --- No entities ------------------------------------------------------------------


async def test_configured_installation_creates_no_entities(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """With every kind of item the integration adds nothing to HA."""
    _register(hass, "switch.valve")
    _register(hass, "sensor.temperature", "temperature")
    _register(hass, "sensor.humidity", "humidity")
    states = hass.states.async_entity_ids()
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    day_id = await _add_zone(hass, entry, "Day", circuit_id)
    night_id = await _add_zone(hass, entry, "Night", circuit_id)
    valve_id = await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "off")
    await _add_device(hass, entry, TEMPERATURE, "Air", "sensor.temperature")
    await _add_device(hass, entry, HUMIDITY, "Damp", "sensor.humidity")
    await _add_room(hass, entry, "Living", day_id, valve_id)
    await _add_coupling(hass, entry, day_id, night_id)
    model = _model(entry)
    assert (len(model.circuits), len(model.zones), len(model.devices)) == (1, 2, 3)
    assert (len(model.rooms), len(model.couplings)) == (1, 1)

    freezer.tick(CYCLE + timedelta(seconds=1))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()

    assert entry.runtime_data.cycle_count == 1
    registry = er.async_get(hass)
    assert er.async_entries_for_config_entry(registry, entry.entry_id) == []
    assert [
        item.entity_id for item in registry.entities.values() if item.platform == DOMAIN
    ] == []
    assert hass.states.async_entity_ids() == states
