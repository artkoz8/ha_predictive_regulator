"""Forms of circuits, zones and devices, through hass.config_entries.subentries."""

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

from custom_components.predictive_regulator.const import (
    CONF_CIRCUIT_ID,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    CYCLE_INTERVAL,
    DOMAIN,
    SUBENTRY_CIRCUIT,
    SUBENTRY_DEVICE,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.models import (
    Circuit,
    Device,
    DeviceKind,
    Exclusion,
    ExclusionReason,
    ItemKind,
    OpenState,
    Zone,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping

    import probatio
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from custom_components.predictive_regulator.models import InstallationModel

VALVE = DeviceKind.VALVE_SWITCH.value
TEMPERATURE = DeviceKind.TEMPERATURE_SENSOR.value
HUMIDITY = DeviceKind.HUMIDITY_SENSOR.value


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
    "subentry_type", [SUBENTRY_CIRCUIT, SUBENTRY_ZONE, SUBENTRY_DEVICE]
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
    await _add_zone(hass, entry, "Parter", circuit_id)
    await _add_device(hass, entry, VALVE, "Parter", "switch.one", "on")

    assert [item.title for item in entry.subentries.values()] == ["Parter"] * 3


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
    circuit_input: dict[str, object] = {CONF_NAME: "Ground floor"}
    zone_input: dict[str, object] = {CONF_NAME: "DAY", CONF_CIRCUIT_ID: circuit_id}

    for subentry_type, subentry_id, user_input in (
        (SUBENTRY_CIRCUIT, circuit_id, circuit_input),
        (SUBENTRY_ZONE, zone_id, zone_input),
        (SUBENTRY_DEVICE, device_id, _device_input("Valve", "switch.one", "off")),
    ):
        form = await _start(hass, entry, subentry_type, subentry_id)
        _assert_form(form, "reconfigure", {})
        _assert_abort(await _submit(hass, form, user_input), "reconfigure_successful")

    assert [item.title for item in entry.subentries.values()] == [
        "Ground floor",
        "DAY",
        "Valve",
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
    assert model.exclusions == (
        Exclusion(zone_id, ItemKind.ZONE, ExclusionReason.MISSING_CIRCUIT),
    )
    form = await _start(hass, entry, SUBENTRY_ZONE, zone_id)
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
    assert _model(entry).exclusions == (
        Exclusion(device_id, ItemKind.DEVICE, ExclusionReason.MISSING_ENTITY),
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
    assert _model(entry).exclusions == (
        Exclusion(device_id, ItemKind.DEVICE, ExclusionReason.ENTITY_DISABLED),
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


# --- No entities ------------------------------------------------------------------


async def test_configured_installation_creates_no_entities(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """With a circuit, a zone and devices the integration adds nothing to HA."""
    _register(hass, "switch.valve")
    _register(hass, "sensor.temperature", "temperature")
    _register(hass, "sensor.humidity", "humidity")
    states = hass.states.async_entity_ids()
    circuit_id = await _add_circuit(hass, entry, "Ground floor")
    await _add_zone(hass, entry, "Day", circuit_id)
    await _add_device(hass, entry, VALVE, "Valve", "switch.valve", "off")
    await _add_device(hass, entry, TEMPERATURE, "Air", "sensor.temperature")
    await _add_device(hass, entry, HUMIDITY, "Damp", "sensor.humidity")
    model = _model(entry)
    assert (len(model.circuits), len(model.zones), len(model.devices)) == (1, 1, 3)

    freezer.tick(CYCLE_INTERVAL + timedelta(seconds=1))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()

    assert entry.runtime_data.cycle_count == 1
    registry = er.async_get(hass)
    assert er.async_entries_for_config_entry(registry, entry.entry_id) == []
    assert [
        item.entity_id for item in registry.entities.values() if item.platform == DOMAIN
    ] == []
    assert hass.states.async_entity_ids() == states
