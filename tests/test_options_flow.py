"""The main setpoint in "Configure", through hass.config_entries.options."""

from typing import TYPE_CHECKING, Protocol, cast

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import issue_registry as ir

from custom_components.predictive_regulator.const import CONF_SETPOINT, DOMAIN
from custom_components.predictive_regulator.models import RegulatorSettings

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from tests.conftest import Configure, FlowOutcome


class SchemaErrors(Protocol):
    """The field of InvalidData the tests read, typed without Any."""

    schema_errors: dict[str, object]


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


async def test_configure_offers_the_setpoint_and_the_parameters_of_the_home(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The first step is a menu."""
    await configure.load(config_entry)

    menu = await configure.start(config_entry.entry_id)

    assert "type" in menu
    assert menu["type"] is FlowResultType.MENU
    assert "menu_options" in menu
    assert menu["menu_options"] == ["setpoint", "home"]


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
