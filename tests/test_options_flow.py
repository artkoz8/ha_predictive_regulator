"""The main setpoint in "Configure", through hass.config_entries.options."""

from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol, cast

import pytest
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.core import Context
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.predictive_regulator.const import (
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_SETPOINT,
    DOMAIN,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.inputs import InputId, Quantity
from custom_components.predictive_regulator.models import RegulatorSettings

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockUser

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from tests.conftest import Configure, FlowOutcome


class SchemaErrors(Protocol):
    """The field of InvalidData the tests read, typed without Any."""

    schema_errors: dict[str, object]


class SchemaSelector(Protocol):
    """The field of a selector the tests read, typed without Any."""

    config: Mapping[str, object]


# InvalidData.__init__ takes Any, so the class object itself is an Any expression.
INVALID_DATA = cast("type[Exception]", InvalidData)


def _settings(setpoint: float) -> dict[str, object]:
    return {CONF_SETPOINT: setpoint}


async def _open_form(
    configure: Configure, entry: PredictiveRegulatorConfigEntry
) -> FlowOutcome:
    """Load the entry and open the form of the setpoint from the menu."""
    await configure.load(entry)
    form = await configure.open_step(entry.entry_id, "setpoint")
    assert "type" in form
    assert form["type"] is FlowResultType.FORM
    assert "step_id" in form
    assert form["step_id"] == "setpoint"
    return form


def _assert_aborted_as_not_loaded(result: FlowOutcome) -> None:
    assert "type" in result
    assert result["type"] is FlowResultType.ABORT
    assert "reason" in result
    assert result["reason"] == "entry_not_loaded"


async def test_configure_offers_the_setpoint_the_parameters_and_the_sources(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The first step is a menu."""
    await configure.load(config_entry)

    menu = await configure.start(config_entry.entry_id)

    assert "type" in menu
    assert menu["type"] is FlowResultType.MENU
    assert "menu_options" in menu
    assert menu["menu_options"] == ["setpoint", "home", "zone", "sources"]


@pytest.mark.parametrize(
    ("stored", "shown"),
    [({}, 23.5), ({CONF_SETPOINT: 21.0}, 21.0)],
)
async def test_form_shows_the_setpoint_only(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    stored: dict[str, object],
    shown: float,
) -> None:
    """The offset has moved to the parameters; a missing setpoint is no damaged one."""
    form = await _open_form(configure, add_entry(stored))

    assert configure.suggested_values(form) == _settings(shown)
    assert form.get("errors") == {}


@pytest.mark.parametrize(
    ("stored", "shown", "errors"),
    [
        (99.0, 23.5, {CONF_SETPOINT: "invalid_stored_value"}),
        (float("nan"), 23.5, {CONF_SETPOINT: "invalid_stored_value"}),
        ("21.0", 23.5, {CONF_SETPOINT: "invalid_stored_value"}),
        (True, 23.5, {CONF_SETPOINT: "invalid_stored_value"}),
        # Off the step by a floating point error only: valid, and shown rounded.
        (18.1 + 0.1, 18.2, {}),
    ],
)
async def test_form_shows_the_default_with_an_error_for_an_invalid_setpoint(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    stored: object,
    shown: float,
    errors: dict[str, str],
) -> None:
    """The error is at the field already when the form opens."""
    form = await _open_form(configure, add_entry({CONF_SETPOINT: stored}))

    assert configure.suggested_values(form) == _settings(shown)
    assert form.get("errors") == errors


async def test_submitting_the_form_repairs_damaged_settings(
    hass: HomeAssistant,
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
) -> None:
    """The stored error is of the opening only: the shown values are accepted."""
    entry = add_entry(_settings(99.0))
    form = await _open_form(configure, entry)
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "item_settings") is not None

    refused = await configure.submit(form, _settings(21.05))

    assert refused.get("errors") == {CONF_SETPOINT: "not_on_step"}

    result = await configure.submit(refused, configure.suggested_values(form))

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert configure.stored_options(entry) == _settings(23.5)
    assert entry.runtime_data.model.settings == RegulatorSettings(23.5)
    assert issues.async_get_issue(DOMAIN, "item_settings") is None


@pytest.mark.parametrize(
    ("entered", "stored"),
    [
        (21.0, 21.0),
        # Bounds of the range.
        (18.0, 18.0),
        (26.0, 26.0),
        # 23.3 % 0.1 is not 0.
        (23.3, 23.3),
        # A floating point sum just off the step is accepted and stored rounded.
        (18.1 + 0.1, 18.2),
    ],
)
async def test_valid_setpoint_is_stored_and_reloads_the_entry(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    entered: float,
    stored: float,
) -> None:
    """A valid value ends the flow and a new model takes it."""
    form = await _open_form(configure, config_entry)
    old_runtime = config_entry.runtime_data

    result = await configure.submit(form, _settings(entered))

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert configure.stored_options(config_entry) == _settings(stored)
    assert config_entry.runtime_data is not old_runtime
    assert config_entry.runtime_data.model.settings == RegulatorSettings(stored)


@pytest.mark.parametrize(
    ("entered", "schema_errors"),
    [
        (17.9, {CONF_SETPOINT: "Value 17.9 is too small"}),
        (26.1, {CONF_SETPOINT: "Value 26.1 is too large"}),
        # The selector turns true into 1.0, which is no setpoint.
        (True, {CONF_SETPOINT: "Value 1.0 is too small"}),
    ],
)
async def test_out_of_range_value_is_refused_before_the_step(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    entered: float,
    schema_errors: dict[str, object],
) -> None:
    """The selector refuses the value with the field name; the options stay."""
    form = await _open_form(configure, config_entry_with_options)

    with pytest.raises(INVALID_DATA) as raised:
        await configure.submit(form, _settings(entered))
    await hass.async_block_till_done()

    assert cast("SchemaErrors", raised.value).schema_errors == schema_errors
    assert configure.stored_options(config_entry_with_options) == _settings(21.0)


# NaN passes the range check of the selector, but it is never stored.
@pytest.mark.parametrize("entered", [23.25, float("nan")])
async def test_value_off_the_step_shows_field_error(
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    entered: float,
) -> None:
    """A value off the 0.1 step keeps the form open with an error on its field."""
    form = await _open_form(configure, config_entry_with_options)

    result = await configure.submit(form, _settings(entered))

    assert "type" in result
    assert result["type"] is FlowResultType.FORM
    assert "errors" in result
    assert result["errors"] == {CONF_SETPOINT: "not_on_step"}
    # The form keeps what was entered, so the user corrects it.
    shown = configure.suggested_values(result)[CONF_SETPOINT]
    assert shown == entered or shown != shown
    assert configure.stored_options(config_entry_with_options) == _settings(21.0)


async def test_form_without_the_setpoint_is_refused(
    configure: Configure, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """An empty form would otherwise store the default setpoint."""
    form = await _open_form(configure, config_entry_with_options)

    with pytest.raises(INVALID_DATA) as raised:
        await configure.submit(form, {})

    assert cast("SchemaErrors", raised.value).schema_errors == {
        CONF_SETPOINT: "required key not provided"
    }
    assert configure.stored_options(config_entry_with_options) == _settings(21.0)


# --- The setpoint against the safety limits (rule N8) ------------------------------


# The setpoint of the entry is 21.0, so a limit of 23.0 contradicts nothing yet.
@pytest.mark.parametrize(
    ("home", "zone", "entered", "error", "placeholders"),
    [
        pytest.param(
            23.0,
            None,
            23.5,
            "setpoint_not_below_safety_limit",
            {"limit": "23"},
            id="above the limit of the home",
        ),
        pytest.param(
            23.0,
            None,
            23.0,
            "setpoint_not_below_safety_limit",
            {"limit": "23"},
            id="equal to the limit of the home",
        ),
        pytest.param(
            None,
            22.5,
            22.5,
            "setpoint_not_below_zone_safety_limit",
            {"limit": "22.5", "zone": "Bathroom"},
            id="equal to the limit of a zone",
        ),
        pytest.param(
            24.0,
            23.0,
            25.0,
            "setpoint_not_below_zone_safety_limit",
            {"limit": "23", "zone": "Bathroom"},
            id="the lower limit is the one to name",
        ),
        pytest.param(
            23.0,
            24.0,
            25.0,
            "setpoint_not_below_safety_limit",
            {"limit": "23"},
            id="a higher limit of a zone is not",
        ),
    ],
)
async def test_setpoint_not_below_a_safety_limit_is_refused(
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    home: float | None,
    zone: float | None,
    entered: float,
    error: str,
    placeholders: dict[str, str],
) -> None:
    """The field names the limit, and the zone whose limit it is."""
    entry = config_entry_with_options
    await configure.load(entry)
    zone_id = await configure.add_zone(entry, "Bathroom")
    if home is not None:
        await configure.set_safety_limit(entry, home)
    if zone is not None:
        await configure.set_safety_limit(entry, zone, zone_id)
    form = await _open_form(configure, entry)

    result = await configure.submit(form, _settings(entered))

    assert "type" in result
    assert result["type"] is FlowResultType.FORM
    assert result.get("errors") == {CONF_SETPOINT: error}
    assert result.get("description_placeholders") == placeholders
    assert configure.stored_options(entry) == _settings(21.0)


async def test_setpoint_below_the_safety_limit_is_stored_after_a_refusal(
    configure: Configure, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """One step below the limit is enough."""
    entry = config_entry_with_options
    await configure.load(entry)
    await configure.set_safety_limit(entry, 23.0)
    form = await _open_form(configure, entry)
    refused = await configure.submit(form, _settings(23.0))

    result = await configure.submit(refused, _settings(22.9))

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert configure.stored_options(entry) == _settings(22.9)


# --- An entry that is not loaded (rule N11) -----------------------------------------


async def test_configure_of_an_entry_that_never_loaded_ends_with_a_message(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """There is no menu to choose from."""
    result = await configure.start(config_entry.entry_id)

    _assert_aborted_as_not_loaded(result)


async def test_configure_of_an_entry_that_failed_to_start_ends_with_a_message(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """A file of a newer version of the integration stops the start."""
    newer: dict[str, object] = {
        "version": 99,
        "minor_version": 1,
        "key": "predictive_regulator.parameters",
        "data": {},
    }
    hass_storage["predictive_regulator.parameters"] = newer
    assert not await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR

    result = await configure.start(config_entry.entry_id)

    _assert_aborted_as_not_loaded(result)


async def test_entry_unloaded_at_the_menu_shows_no_form(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The entry is checked again at the next step."""
    await configure.load(config_entry)
    menu = await configure.start(config_entry.entry_id)
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    result = await configure.choose(menu, "setpoint")

    _assert_aborted_as_not_loaded(result)


async def test_entry_unloaded_at_the_open_form_stores_no_setpoint(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
) -> None:
    """Nothing is saved, and the message says so."""
    form = await _open_form(configure, config_entry_with_options)
    assert await hass.config_entries.async_unload(config_entry_with_options.entry_id)

    result = await configure.submit(form, _settings(22.0))

    _assert_aborted_as_not_loaded(result)
    assert configure.stored_options(config_entry_with_options) == _settings(21.0)


async def test_entry_reloaded_at_the_open_form_takes_the_setpoint(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
) -> None:
    """A loaded entry is enough, also when it was loaded again."""
    form = await _open_form(configure, config_entry_with_options)
    assert await hass.config_entries.async_reload(config_entry_with_options.entry_id)

    result = await configure.submit(form, _settings(22.0))

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert configure.stored_options(config_entry_with_options) == _settings(22.0)


# --- The source lists of the home -------------------------------------------------

OUTDOOR = InputId(Quantity.OUTDOOR_TEMPERATURE)
SOLAR = InputId(Quantity.SOLAR_IRRADIANCE)


def _listed(*device_ids: str) -> list[object]:
    """Return a source list of sensors in the stored form, the best first."""
    return [{"kind": "sensor", "device_id": item} for item in device_ids]


async def _add_item(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    subentry_type: str,
    title: str,
    data: dict[str, object],
) -> str:
    """Add an item past the forms and return its id; a loaded entry reloads."""
    # A typed variable: built in the call, the proxy would be inferred with Any.
    stored: MappingProxyType[str, object] = MappingProxyType(data)
    item = ConfigSubentry(
        data=stored, subentry_type=subentry_type, title=title, unique_id=None
    )
    assert hass.config_entries.async_add_subentry(entry, item)
    await hass.async_block_till_done()
    return item.subentry_id


async def _add_sensor(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    name: str,
    device_class: str = "temperature",
) -> str:
    """Add a sensor of the regulator with an entity of its own; return its id."""
    object_id = name.lower()
    er.async_get(hass).async_get_or_create(
        "sensor",
        "test",
        object_id,
        suggested_object_id=object_id,
        original_device_class=device_class,
    )
    kind = {"temperature": "temperature_sensor", "irradiance": "solar_sensor"}
    data: dict[str, object] = {
        CONF_KIND: kind[device_class],
        CONF_ENTITY_ID: f"sensor.{object_id}",
    }
    return await _add_item(hass, entry, SUBENTRY_DEVICE, name, data)


async def _open_sources(
    configure: Configure, entry: PredictiveRegulatorConfigEntry
) -> FlowOutcome:
    """Load the entry and open the form of the source lists from the menu."""
    await configure.load(entry)
    form = await configure.open_step(entry.entry_id, "sources")
    assert "type" in form
    assert form["type"] is FlowResultType.FORM
    assert "step_id" in form
    assert form["step_id"] == "sources"
    return form


def _sources_input(
    outdoor: tuple[str, ...] = (), solar: tuple[str, ...] = ()
) -> dict[str, object]:
    """Return what the panel sends: it leaves an empty list out."""
    lists = {"outdoor_sources": list(outdoor), "solar_sources": list(solar)}
    return {key: ids for key, ids in lists.items() if ids}


def _assert_saved(result: FlowOutcome) -> None:
    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY


def _offered(form: FlowOutcome, field: str) -> list[str]:
    """Return the labels the list of a field offers."""
    assert "data_schema" in form
    fields = cast("Mapping[object, SchemaSelector]", form["data_schema"].schema)
    options = cast("list[dict[str, str]]", fields[field].config["options"])
    return [option["label"] for option in options]


def _model_sources(
    entry: PredictiveRegulatorConfigEntry, input_id: InputId
) -> tuple[str, ...]:
    """Return the devices of the sources of an input of the model, in order."""
    found = [
        item for item in entry.runtime_data.model.inputs if item.input_id == input_id
    ]
    assert len(found) == 1
    return tuple(source.device_id for source in found[0].sources)


async def test_lists_of_the_home_keep_the_order_of_choosing(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The stored lists go into the model and are shown again in the same order."""
    await configure.load(config_entry)
    north = await _add_sensor(hass, config_entry, "North")
    south = await _add_sensor(hass, config_entry, "South")
    roof = await _add_sensor(hass, config_entry, "Roof", "irradiance")
    wall = await _add_sensor(hass, config_entry, "Wall", "irradiance")
    form = await _open_sources(configure, config_entry)
    assert configure.suggested_values(form) == {}

    result = await configure.submit(form, _sources_input((south, north), (wall, roof)))

    _assert_saved(result)
    assert configure.stored_options(config_entry) == {
        "outdoor_sources": _listed(south, north),
        "solar_sources": _listed(wall, roof),
    }
    assert _model_sources(config_entry, OUTDOOR) == (south, north)
    assert _model_sources(config_entry, SOLAR) == (wall, roof)
    again = await _open_sources(configure, config_entry)
    assert configure.suggested_values(again) == _sources_input(
        (south, north), (wall, roof)
    )
    assert again.get("errors") == {}


async def test_choosing_the_sensors_again_changes_the_order_of_the_lists(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The new order is stored and used, not the one the list had before."""
    await configure.load(config_entry)
    north = await _add_sensor(hass, config_entry, "North")
    south = await _add_sensor(hass, config_entry, "South")
    form = await _open_sources(configure, config_entry)
    _assert_saved(await configure.submit(form, _sources_input((north, south))))

    form = await _open_sources(configure, config_entry)
    _assert_saved(await configure.submit(form, _sources_input((south, north))))

    assert configure.stored_options(config_entry) == {
        "outdoor_sources": _listed(south, north)
    }
    assert _model_sources(config_entry, OUTDOOR) == (south, north)


async def test_each_list_of_the_home_offers_sensors_of_its_kind(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """Temperature sensors outside, solar sensors for the irradiance, nothing else."""
    await configure.load(config_entry)
    await _add_sensor(hass, config_entry, "North")
    await _add_sensor(hass, config_entry, "Roof", "irradiance")
    switch: dict[str, object] = {CONF_KIND: "valve_switch", CONF_ENTITY_ID: "switch.a"}
    await _add_item(hass, config_entry, SUBENTRY_DEVICE, "Valve", switch)
    damp: dict[str, object] = {CONF_KIND: "humidity_sensor", CONF_ENTITY_ID: "sensor.b"}
    await _add_item(hass, config_entry, SUBENTRY_DEVICE, "Damp", damp)

    form = await _open_sources(configure, config_entry)

    assert _offered(form, "outdoor_sources") == ["North"]
    assert _offered(form, "solar_sources") == ["Roof"]


async def test_submitting_the_form_without_sensors_empties_the_lists(
    hass: HomeAssistant,
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
) -> None:
    """The panel leaves an empty list out; the setpoint stays."""
    entry = add_entry(_settings(21.0))
    await configure.load(entry)
    north = await _add_sensor(hass, entry, "North")
    form = await _open_sources(configure, entry)
    _assert_saved(await configure.submit(form, _sources_input((north,))))
    form = await _open_sources(configure, entry)

    result = await configure.submit(form, {})

    _assert_saved(result)
    assert configure.stored_options(entry) == _settings(21.0)
    assert _model_sources(entry, OUTDOOR) == ()


async def test_setpoint_form_keeps_the_lists_of_the_home(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
) -> None:
    """A new setpoint changes the setpoint only, also next to a damaged list."""
    lists: dict[str, object] = {
        "outdoor_sources": _listed("gone"),
        "solar_sources": "damaged",
    }
    entry = add_entry(_settings(21.0) | lists)
    form = await _open_form(configure, entry)

    result = await configure.submit(form, _settings(22.0))

    _assert_saved(result)
    assert configure.stored_options(entry) == _settings(22.0) | lists


async def test_lists_stored_while_the_setpoint_form_is_open_are_kept(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
) -> None:
    """The setpoint goes into the options of the moment of the submit."""
    entry = config_entry_with_options
    form = await _open_form(configure, entry)
    north = await _add_sensor(hass, entry, "North")
    lists = await _open_sources(configure, entry)
    _assert_saved(await configure.submit(lists, _sources_input((north,))))

    _assert_saved(await configure.submit(form, _settings(22.0)))

    assert configure.stored_options(entry) == _settings(22.0) | {
        "outdoor_sources": _listed(north)
    }


async def test_parameter_form_keeps_the_lists_of_the_home(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
) -> None:
    """The parameters are in the registry; the flow ends with the options as they are.

    Also with a list that is damaged.
    """
    stored = _settings(21.0) | {
        "outdoor_sources": _listed("gone"),
        "solar_sources": "damaged",
    }
    entry = add_entry(stored)
    await configure.load(entry)
    form = await configure.open_step(entry.entry_id, "home", "home_comfort")
    changed = configure.suggested_values(form) | {"tolerance": 0.7}

    _assert_saved(await configure.submit(form, changed))

    assert entry.runtime_data.parameters.state.value("tolerance") == 0.7
    assert configure.stored_options(entry) == stored


async def test_unreadable_lists_of_the_home_are_said_on_opening(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
) -> None:
    """Saving drops what cannot be read, so the form must not be silent."""
    entry = add_entry(
        _settings(21.0) | {"outdoor_sources": "damaged", "solar_sources": [None]}
    )

    form = await _open_sources(configure, entry)

    assert form.get("errors") == {
        "outdoor_sources": "missing_device",
        "solar_sources": "missing_device",
    }
    assert configure.suggested_values(form) == {}
    _assert_saved(await configure.submit(form, {}))
    assert configure.stored_options(entry) == _settings(21.0)


@pytest.mark.parametrize("setpoint", [21.0, "warm"], ids=["valid", "damaged"])
async def test_saving_the_lists_keeps_the_setpoint(
    hass: HomeAssistant,
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    setpoint: object,
) -> None:
    """A damaged setpoint is left to its own form."""
    entry = add_entry({CONF_SETPOINT: setpoint})
    await configure.load(entry)
    north = await _add_sensor(hass, entry, "North")
    form = await _open_sources(configure, entry)

    result = await configure.submit(form, _sources_input((north,)))

    _assert_saved(result)
    assert configure.stored_options(entry) == {
        CONF_SETPOINT: setpoint,
        "outdoor_sources": _listed(north),
    }


async def test_setpoint_changed_while_the_list_form_is_open_is_kept(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
) -> None:
    """The action runs between the opening of the form and its saving."""
    entry = config_entry_with_options
    await configure.load(entry)
    north = await _add_sensor(hass, entry, "North")
    form = await _open_sources(configure, entry)
    await hass.services.async_call(
        DOMAIN,
        "set_setpoint",
        _settings(22.0),
        blocking=True,
        context=Context(user_id=hass_admin_user.id),
    )
    await hass.async_block_till_done()

    result = await configure.submit(form, _sources_input((north,)))

    _assert_saved(result)
    assert configure.stored_options(entry) == _settings(22.0) | {
        "outdoor_sources": _listed(north)
    }


async def test_sensor_of_a_room_or_of_a_floor_list_is_refused_outside(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """A sensor has one role; a room of a removed zone still holds its sensor."""
    await configure.load(config_entry)
    air = await _add_sensor(hass, config_entry, "Air")
    floor = await _add_sensor(hass, config_entry, "Floor")
    free = await _add_sensor(hass, config_entry, "Free")
    room: dict[str, object] = {"zone_id": "removed", "device_ids": [air]}
    await _add_item(hass, config_entry, SUBENTRY_ROOM, "Living", room)
    zone: dict[str, object] = {"floor_sources": _listed(floor)}
    await _add_item(hass, config_entry, SUBENTRY_ZONE, "Day", zone)
    form = await _open_sources(configure, config_entry)

    in_room = await configure.submit(form, _sources_input((free, air)))

    assert in_room.get("errors") == {"outdoor_sources": "sensor_in_room"}
    on_floor = await configure.submit(in_room, _sources_input((floor,)))
    assert on_floor.get("errors") == {"outdoor_sources": "sensor_of_other_quantity"}
    assert configure.suggested_values(on_floor) == _sources_input((floor,))
    assert configure.stored_options(config_entry) == {}


async def test_removed_sensor_of_a_list_of_the_home_is_said_on_opening(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The other sensors are suggested, and saving them drops the removed one."""
    await configure.load(config_entry)
    north = await _add_sensor(hass, config_entry, "North")
    south = await _add_sensor(hass, config_entry, "South")
    form = await _open_sources(configure, config_entry)
    _assert_saved(await configure.submit(form, _sources_input((north, south))))
    assert hass.config_entries.async_remove_subentry(config_entry, north)
    await hass.async_block_till_done()

    form = await _open_sources(configure, config_entry)

    assert form.get("errors") == {"outdoor_sources": "missing_device"}
    assert configure.suggested_values(form) == _sources_input((south,))
    _assert_saved(await configure.submit(form, _sources_input((south,))))
    assert configure.stored_options(config_entry) == {"outdoor_sources": _listed(south)}


async def test_sensor_removed_while_the_list_form_is_open_is_refused(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The form stores no reference to an item that is gone."""
    await configure.load(config_entry)
    north = await _add_sensor(hass, config_entry, "North")
    south = await _add_sensor(hass, config_entry, "South")
    form = await _open_sources(configure, config_entry)
    assert hass.config_entries.async_remove_subentry(config_entry, north)
    await hass.async_block_till_done()

    result = await configure.submit(form, _sources_input((north, south)))

    assert result.get("errors") == {"outdoor_sources": "missing_device"}
    assert configure.suggested_values(result) == _sources_input((south,))
    assert configure.stored_options(config_entry) == {}


async def test_sensor_of_a_disabled_entity_stays_on_a_list_of_the_home(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The model leaves it out for now; saving the form must not drop it."""
    await configure.load(config_entry)
    north = await _add_sensor(hass, config_entry, "North")
    form = await _open_sources(configure, config_entry)
    _assert_saved(await configure.submit(form, _sources_input((north,))))
    er.async_get(hass).async_update_entity(
        "sensor.north", disabled_by=er.RegistryEntryDisabler.USER
    )
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()

    form = await _open_sources(configure, config_entry)

    assert form.get("errors") == {}
    assert configure.suggested_values(form) == _sources_input((north,))
    _assert_saved(await configure.submit(form, _sources_input((north,))))
    assert configure.stored_options(config_entry) == {"outdoor_sources": _listed(north)}


async def _save_lists(
    configure: Configure,
    entry: PredictiveRegulatorConfigEntry,
    outdoor: tuple[str, ...] = (),
    solar: tuple[str, ...] = (),
) -> None:
    """Change the lists of the home in a window of its own."""
    form = await _open_sources(configure, entry)
    _assert_saved(await configure.submit(form, _sources_input(outdoor, solar)))


async def test_list_of_the_home_stored_in_another_window_is_kept(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """Changing one list does not undo the other list stored in the meantime."""
    await configure.load(config_entry)
    north = await _add_sensor(hass, config_entry, "North")
    roof = await _add_sensor(hass, config_entry, "Roof", "irradiance")
    first = await _open_sources(configure, config_entry)
    await _save_lists(configure, config_entry, solar=(roof,))

    _assert_saved(await configure.submit(first, _sources_input((north,))))

    assert configure.stored_options(config_entry) == {
        "outdoor_sources": _listed(north),
        "solar_sources": _listed(roof),
    }


async def test_list_of_the_home_emptied_or_reordered_in_a_window_is_stored(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """Both are changes, so they win over what another window stored before."""
    await configure.load(config_entry)
    north = await _add_sensor(hass, config_entry, "North")
    south = await _add_sensor(hass, config_entry, "South")
    east = await _add_sensor(hass, config_entry, "East")
    roof = await _add_sensor(hass, config_entry, "Roof", "irradiance")
    wall = await _add_sensor(hass, config_entry, "Wall", "irradiance")
    await _save_lists(configure, config_entry, (north, south), (roof,))
    first = await _open_sources(configure, config_entry)
    await _save_lists(configure, config_entry, (north, south, east), (roof, wall))

    # The outdoor list is reordered and the solar one emptied.
    _assert_saved(await configure.submit(first, _sources_input((south, north))))

    assert configure.stored_options(config_entry) == {
        "outdoor_sources": _listed(south, north)
    }


async def test_untouched_list_of_the_home_is_checked_as_stored(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """A sensor removed after another window took it off the list refuses nothing."""
    await configure.load(config_entry)
    old = await _add_sensor(hass, config_entry, "Old")
    new = await _add_sensor(hass, config_entry, "New")
    roof = await _add_sensor(hass, config_entry, "Roof", "irradiance")
    await _save_lists(configure, config_entry, (old,))
    first = await _open_sources(configure, config_entry)
    await _save_lists(configure, config_entry, (new,))
    assert hass.config_entries.async_remove_subentry(config_entry, old)
    await hass.async_block_till_done()

    _assert_saved(await configure.submit(first, _sources_input((old,), (roof,))))

    assert configure.stored_options(config_entry) == {
        "outdoor_sources": _listed(new),
        "solar_sources": _listed(roof),
    }


async def test_refused_list_form_takes_the_list_stored_in_another_window(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The untouched list is shown and saved as it is stored now."""
    await configure.load(config_entry)
    air = await _add_sensor(hass, config_entry, "Air")
    roof = await _add_sensor(hass, config_entry, "Roof", "irradiance")
    room: dict[str, object] = {"zone_id": "removed", "device_ids": [air]}
    await _add_item(hass, config_entry, SUBENTRY_ROOM, "Living", room)
    first = await _open_sources(configure, config_entry)
    await _save_lists(configure, config_entry, solar=(roof,))

    refused = await configure.submit(first, _sources_input((air,)))

    assert refused.get("errors") == {"outdoor_sources": "sensor_in_room"}
    assert configure.suggested_values(refused) == _sources_input((air,), (roof,))
    _assert_saved(await configure.submit(refused, _sources_input(solar=(roof,))))
    assert configure.stored_options(config_entry) == {"solar_sources": _listed(roof)}


async def test_list_of_the_home_emptied_after_a_refusal_stays_empty(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The refused form showed the sensor of the other window: it was taken off."""
    await configure.load(config_entry)
    air = await _add_sensor(hass, config_entry, "Air")
    roof = await _add_sensor(hass, config_entry, "Roof", "irradiance")
    room: dict[str, object] = {"zone_id": "removed", "device_ids": [air]}
    await _add_item(hass, config_entry, SUBENTRY_ROOM, "Living", room)
    first = await _open_sources(configure, config_entry)
    await _save_lists(configure, config_entry, solar=(roof,))
    # The other list is refused, the solar one was not touched.
    refused = await configure.submit(first, _sources_input((air,)))
    assert refused.get("errors") == {"outdoor_sources": "sensor_in_room"}
    assert configure.suggested_values(refused) == _sources_input((air,), (roof,))

    _assert_saved(await configure.submit(refused, _sources_input()))

    assert configure.stored_options(config_entry) == {}


async def test_list_of_the_home_changed_before_a_refusal_is_stored_over_a_later_window(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """Of two changes of one list the last one stored wins, after a refusal too."""
    await configure.load(config_entry)
    air = await _add_sensor(hass, config_entry, "Air")
    roof = await _add_sensor(hass, config_entry, "Roof", "irradiance")
    wall = await _add_sensor(hass, config_entry, "Wall", "irradiance")
    shed = await _add_sensor(hass, config_entry, "Shed", "irradiance")
    room: dict[str, object] = {"zone_id": "removed", "device_ids": [air]}
    await _add_item(hass, config_entry, SUBENTRY_ROOM, "Living", room)
    await _save_lists(configure, config_entry, solar=(roof,))
    first = await _open_sources(configure, config_entry)
    refused = await configure.submit(first, _sources_input((air,), (wall,)))
    assert refused.get("errors") == {"outdoor_sources": "sensor_in_room"}
    await _save_lists(configure, config_entry, solar=(shed,))

    _assert_saved(await configure.submit(refused, _sources_input(solar=(wall,))))

    assert configure.stored_options(config_entry) == {"solar_sources": _listed(wall)}


async def test_entry_unloaded_at_the_open_list_form_stores_no_list(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
) -> None:
    """Nothing is saved, and the message says so; the menu entry ends likewise."""
    entry = config_entry_with_options
    await configure.load(entry)
    north = await _add_sensor(hass, entry, "North")
    form = await _open_sources(configure, entry)
    menu = await configure.start(entry.entry_id)
    assert await hass.config_entries.async_unload(entry.entry_id)

    result = await configure.submit(form, _sources_input((north,)))

    _assert_aborted_as_not_loaded(result)
    _assert_aborted_as_not_loaded(await configure.choose(menu, "sources"))
    assert configure.stored_options(entry) == _settings(21.0)
