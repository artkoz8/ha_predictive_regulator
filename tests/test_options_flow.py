"""Options flow of the regulator settings, through hass.config_entries.options."""

from typing import TYPE_CHECKING, Protocol, TypedDict, cast

import pytest
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import issue_registry as ir

from custom_components.predictive_regulator.const import (
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_SETPOINT,
    DOMAIN,
)
from custom_components.predictive_regulator.models import RegulatorSettings

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping

    import probatio
    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry


class FlowOutcome(TypedDict, total=False):
    """Fields of a flow result the tests read, typed without Any."""

    type: FlowResultType
    flow_id: str
    step_id: str
    data_schema: probatio.Schema
    errors: dict[str, str] | None
    data: Mapping[str, object]


class SchemaMarker(Protocol):
    """The fields of a probatio marker the tests read, typed without Any."""

    schema: object
    description: object


class SchemaErrors(Protocol):
    """The field of InvalidData the tests read, typed without Any."""

    schema_errors: dict[str, object]


# InvalidData.__init__ takes Any, so the class object itself is an Any expression.
INVALID_DATA = cast("type[Exception]", InvalidData)

DEFAULT_FORM: dict[str, object] = {
    CONF_SETPOINT: 23.5,
    CONF_OFFSET_LOWER: -1.0,
    CONF_OFFSET_UPPER: 1.0,
}


# A cast of the un-awaited call keeps the Any of HA's result type out of the test:
# mypy does not report the operand of a cast.
async def _open_form(hass: HomeAssistant, entry_id: str) -> FlowOutcome:
    form = await cast(
        "Coroutine[object, object, FlowOutcome]",
        hass.config_entries.options.async_init(entry_id),
    )
    assert "type" in form
    assert form["type"] is FlowResultType.FORM
    assert "step_id" in form
    assert form["step_id"] == "init"
    return form


async def _submit(
    hass: HomeAssistant, form: FlowOutcome, user_input: dict[str, object]
) -> FlowOutcome:
    assert "flow_id" in form
    return await cast(
        "Coroutine[object, object, FlowOutcome]",
        hass.config_entries.options.async_configure(form["flow_id"], user_input),
    )


def _suggested_values(form: FlowOutcome) -> dict[str, object]:
    """Return the value the form shows in each field, by field name."""
    assert "data_schema" in form
    fields = cast("Mapping[object, object]", form["data_schema"].schema)
    values: dict[str, object] = {}
    # Every key of a form schema is a probatio marker; its schema is the field name.
    for marker in cast("list[SchemaMarker]", list(fields)):
        name = marker.schema
        assert isinstance(name, str)
        description = cast("Mapping[str, object] | None", marker.description)
        assert description is not None
        assert "suggested_value" in description
        values[name] = description["suggested_value"]
    return values


def _stored_options(entry: PredictiveRegulatorConfigEntry) -> Mapping[str, object]:
    return cast("Mapping[str, object]", entry.options)


def _settings(setpoint: float, lower: float, upper: float) -> dict[str, object]:
    return {CONF_SETPOINT: setpoint, CONF_OFFSET_LOWER: lower, CONF_OFFSET_UPPER: upper}


async def test_form_shows_defaults_for_entry_without_options(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """An entry without options shows 23.5, -1.0 and +1.0, with no errors."""
    form = await _open_form(hass, config_entry.entry_id)

    assert _suggested_values(form) == DEFAULT_FORM
    assert form.get("errors") == {}


async def test_form_shows_stored_settings(
    hass: HomeAssistant, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """An entry with options shows the stored values, not the defaults."""
    form = await _open_form(hass, config_entry_with_options.entry_id)

    assert _suggested_values(form) == _settings(21.0, -0.5, 1.5)


@pytest.mark.parametrize(
    ("stored", "shown", "invalid"),
    [
        # Only the invalid value gives way to its default; also a valid 0.0 stays.
        ((21.0, -0.5, 9.0), (21.0, -0.5, 1.0), (CONF_OFFSET_UPPER,)),
        ((21.0, 0.0, 9.0), (21.0, 0.0, 1.0), (CONF_OFFSET_UPPER,)),
        ((99.0, -0.5, 1.5), (23.5, -0.5, 1.5), (CONF_SETPOINT,)),
        (
            (99.0, 0.5, -1.0),
            (23.5, -1.0, 1.0),
            (CONF_SETPOINT, CONF_OFFSET_LOWER, CONF_OFFSET_UPPER),
        ),
        ((float("nan"), -0.5, 1.5), (23.5, -0.5, 1.5), (CONF_SETPOINT,)),
        (("21.0", -0.5, 1.5), (23.5, -0.5, 1.5), (CONF_SETPOINT,)),
        ((True, -0.5, 1.5), (23.5, -0.5, 1.5), (CONF_SETPOINT,)),
        # true lies within the range of this bound, but it is no number.
        ((21.0, -0.5, True), (21.0, -0.5, 1.0), (CONF_OFFSET_UPPER,)),
        # Off the step by a floating point error only: valid, and shown rounded.
        ((18.1 + 0.1, -0.5, 1.5), (18.2, -0.5, 1.5), ()),
        ((18.1 + 0.1, -0.5, 9.0), (18.2, -0.5, 1.0), (CONF_OFFSET_UPPER,)),
    ],
)
async def test_form_keeps_valid_stored_values_and_marks_the_invalid_ones(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    stored: tuple[object, object, object],
    shown: tuple[float, float, float],
    invalid: tuple[str, ...],
) -> None:
    """The form shows every valid value, and a default with an error for the rest."""
    setpoint, lower, upper = stored
    options: dict[str, object] = {
        CONF_SETPOINT: setpoint,
        CONF_OFFSET_LOWER: lower,
        CONF_OFFSET_UPPER: upper,
    }
    entry = add_entry(options)

    form = await _open_form(hass, entry.entry_id)

    assert _suggested_values(form) == _settings(*shown)
    assert form.get("errors") == dict.fromkeys(invalid, "invalid_stored_value")


@pytest.mark.parametrize(
    ("stored", "shown", "errors"),
    [
        ({CONF_SETPOINT: 21.0}, (21.0, -1.0, 1.0), {}),
        (
            {CONF_OFFSET_UPPER: 9.0},
            (23.5, -1.0, 1.0),
            {CONF_OFFSET_UPPER: "invalid_stored_value"},
        ),
    ],
)
async def test_missing_setting_shows_its_default_without_an_error(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    stored: dict[str, object],
    shown: tuple[float, float, float],
    errors: dict[str, str],
) -> None:
    """A setting that was never stored is not a damaged one."""
    entry = add_entry(stored)

    form = await _open_form(hass, entry.entry_id)

    assert _suggested_values(form) == _settings(*shown)
    assert form.get("errors") == errors


async def test_submitting_the_form_repairs_damaged_settings(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
) -> None:
    """The stored error is of the opening only: the shown values are accepted."""
    entry = add_entry(_settings(21.0, -0.5, 9.0))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "item_settings") is not None
    form = await _open_form(hass, entry.entry_id)

    refused = await _submit(hass, form, _settings(21.05, -0.5, 1.0))

    assert refused.get("errors") == {CONF_SETPOINT: "not_on_step"}

    result = await _submit(hass, refused, _suggested_values(form))
    await hass.async_block_till_done()

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert _stored_options(entry) == _settings(21.0, -0.5, 1.0)
    assert entry.runtime_data.model.settings == RegulatorSettings(21.0, -0.5, 1.0)
    assert issues.async_get_issue(DOMAIN, "item_settings") is None


@pytest.mark.parametrize(
    ("entered", "stored"),
    [
        ((21.0, -0.5, 1.5), (21.0, -0.5, 1.5)),
        # Bounds of every range.
        ((18.0, -1.5, 0.0), (18.0, -1.5, 0.0)),
        ((26.0, 0.0, 1.5), (26.0, 0.0, 1.5)),
        # 23.3 % 0.1 is not 0.
        ((23.3, -1.0, 1.0), (23.3, -1.0, 1.0)),
        # Floating point sums just off the step are accepted and stored rounded.
        ((18.1 + 0.1, -1.0, 0.1 + 0.2), (18.2, -1.0, 0.3)),
    ],
)
async def test_valid_settings_are_stored(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    entered: tuple[float, float, float],
    stored: tuple[float, float, float],
) -> None:
    """Valid values end the flow and become the options of the entry."""
    form = await _open_form(hass, config_entry.entry_id)

    result = await _submit(hass, form, _settings(*entered))
    await hass.async_block_till_done()

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert _stored_options(config_entry) == _settings(*stored)


async def test_true_in_a_bound_is_stored_as_the_number_one(
    hass: HomeAssistant, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """The selector turns true into 1.0, which the upper bound allows."""
    form = await _open_form(hass, config_entry_with_options.entry_id)

    result = await _submit(hass, form, _settings(21.0, -0.5, True))
    await hass.async_block_till_done()

    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    stored = _stored_options(config_entry_with_options)
    assert stored == _settings(21.0, -0.5, 1.0)
    # True == 1.0, so only the type tells a stored number from a stored bool.
    assert isinstance(stored[CONF_OFFSET_UPPER], float)


@pytest.mark.parametrize(
    ("entered", "schema_errors"),
    [
        ((17.9, -1.0, 1.0), {CONF_SETPOINT: "Value 17.9 is too small"}),
        ((26.1, -1.0, 1.0), {CONF_SETPOINT: "Value 26.1 is too large"}),
        ((23.5, -1.6, 1.0), {CONF_OFFSET_LOWER: "Value -1.6 is too small"}),
        ((23.5, 0.2, 1.0), {CONF_OFFSET_LOWER: "Value 0.2 is too large"}),
        ((23.5, -1.0, -0.1), {CONF_OFFSET_UPPER: "Value -0.1 is too small"}),
        ((23.5, -1.0, 1.6), {CONF_OFFSET_UPPER: "Value 1.6 is too large"}),
        # The selector turns true into 1.0, which is no setpoint.
        ((True, -1.0, 1.0), {CONF_SETPOINT: "Value 1.0 is too small"}),
    ],
)
async def test_out_of_range_value_is_refused_before_the_step(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    entered: tuple[float, float, float],
    schema_errors: dict[str, object],
) -> None:
    """The selector refuses the value with the field name; the options stay."""
    form = await _open_form(hass, config_entry_with_options.entry_id)

    with pytest.raises(INVALID_DATA) as raised:
        await _submit(hass, form, _settings(*entered))
    await hass.async_block_till_done()

    assert cast("SchemaErrors", raised.value).schema_errors == schema_errors
    assert _stored_options(config_entry_with_options) == _settings(21.0, -0.5, 1.5)


@pytest.mark.parametrize(
    ("entered", "errors"),
    [
        ((23.25, -1.0, 1.0), {CONF_SETPOINT: "not_on_step"}),
        ((23.5, -0.55, 1.0), {CONF_OFFSET_LOWER: "not_on_step"}),
        ((23.5, -1.0, 0.05), {CONF_OFFSET_UPPER: "not_on_step"}),
        (
            (23.25, -0.55, 0.05),
            {
                CONF_SETPOINT: "not_on_step",
                CONF_OFFSET_LOWER: "not_on_step",
                CONF_OFFSET_UPPER: "not_on_step",
            },
        ),
    ],
)
async def test_value_off_the_step_shows_field_error(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    entered: tuple[float, float, float],
    errors: dict[str, str],
) -> None:
    """A value off the 0.1 step keeps the form open with an error on its field."""
    form = await _open_form(hass, config_entry_with_options.entry_id)

    result = await _submit(hass, form, _settings(*entered))
    await hass.async_block_till_done()

    assert "type" in result
    assert result["type"] is FlowResultType.FORM
    assert "errors" in result
    assert result["errors"] == errors
    # The form keeps what was entered, so the user corrects one field only.
    assert _suggested_values(result) == _settings(*entered)
    assert _stored_options(config_entry_with_options) == _settings(21.0, -0.5, 1.5)


async def test_nan_is_refused_with_field_error(
    hass: HomeAssistant, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """NaN passes the range check of the selector, but it is never stored."""
    form = await _open_form(hass, config_entry_with_options.entry_id)

    result = await _submit(hass, form, _settings(float("nan"), -1.0, 1.0))
    await hass.async_block_till_done()

    assert "type" in result
    assert result["type"] is FlowResultType.FORM
    assert "errors" in result
    assert result["errors"] == {CONF_SETPOINT: "not_on_step"}
    assert _stored_options(config_entry_with_options) == _settings(21.0, -0.5, 1.5)
