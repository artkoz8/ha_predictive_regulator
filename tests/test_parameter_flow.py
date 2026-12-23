"""The parameters of the home in "Configure", through hass.config_entries.options."""

import asyncio
from typing import TYPE_CHECKING, Protocol, cast

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType, InvalidData

from custom_components.predictive_regulator.const import (
    CONF_SETPOINT,
    OPTIONS_ERRORS,
)
from custom_components.predictive_regulator.parameter_store import ParameterRegistry
from custom_components.predictive_regulator.parameters import (
    PARAMETERS,
    Bounds,
    ParameterUnit,
)
from custom_components.predictive_regulator.registry import (
    RangeEdit,
    Source,
    ValueEdit,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers import selector

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from tests.conftest import Configure, FlowOutcome, SchemaMarker


class SchemaErrors(Protocol):
    """The field of InvalidData the tests read, typed without Any."""

    schema_errors: dict[str, object]


# InvalidData.__init__ takes Any, so the class object itself is an Any expression.
INVALID_DATA = cast("type[Exception]", InvalidData)

KEY = "predictive_regulator.parameters"


def _tuned(key: str, value: float, lower: float, upper: float) -> dict[str, float]:
    """Return the three fields of a learned or hybrid parameter."""
    return {key: value, f"{key}_range_lower": lower, f"{key}_range_upper": upper}


# What each form of the home shows for an entry with no own parameters.
DEFAULT_FORMS: dict[str, dict[str, float]] = {
    "comfort": {
        "tolerance": 0.5,
        "offset_lower": -1.0,
        "offset_upper": 1.0,
        **_tuned("humidity_weight", 0.03, 0.0, 0.06),
        "humidity_reference": 45.0,
        **_tuned("floor_weight", 0.15, 0.0, 0.5),
    },
    "base": {
        **_tuned("base_hysteresis", 0.15, 0.05, 0.4),
        **_tuned("base_lead", 20.0, 0.0, 90.0),
        "cycle_interval": 5.0,
    },
    "valve": {
        "safety_limit": 26.5,
        "min_open_time": 20.0,
        "min_close_time": 20.0,
        "valve_changes_per_hour": 2.0,
        "valve_delay": 5.0,
        "min_pulse": 20.0,
    },
    "mass_protection": {
        **_tuned("mass_protection_interval", 3.0, 1.5, 6.0),
        **_tuned("mass_protection_duration", 20.0, 20.0, 30.0),
    },
    "model": {
        **_tuned("heating_time", 20.0, 15.0, 30.0),
        **_tuned("cooling_time", 60.0, 30.0, 90.0),
        **_tuned("prediction_horizon", 75.0, 60.0, 90.0),
        **_tuned("veto_threshold", 0.0, 0.0, 0.5),
    },
}


async def _open_group(
    configure: Configure, entry: PredictiveRegulatorConfigEntry, group: str
) -> FlowOutcome:
    """Load the entry and open the form of a group of the home."""
    await configure.load(entry)
    form = await configure.open_step(entry.entry_id, "home", f"home_{group}")
    assert "type" in form
    assert form["type"] is FlowResultType.FORM
    assert "step_id" in form
    assert form["step_id"] == f"home_{group}"
    return form


async def _submit_changes(
    configure: Configure, form: FlowOutcome, changes: dict[str, float]
) -> FlowOutcome:
    """Submit what the form shows with some fields changed, as the panel does."""
    return await configure.submit(form, configure.suggested_values(form) | changes)


def _assert_saved(result: FlowOutcome) -> None:
    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")


def _assert_refused(
    result: FlowOutcome, errors: dict[str, str], placeholders: dict[str, str]
) -> None:
    assert "type" in result
    assert result["type"] is FlowResultType.FORM
    assert result.get("errors") == errors
    assert result.get("description_placeholders") == placeholders
    # The panel shows no text for an error that has none.
    assert set(errors.values()) <= set(OPTIONS_ERRORS)


def _assert_aborted_as_not_loaded(result: FlowOutcome) -> None:
    assert "type" in result
    assert result["type"] is FlowResultType.ABORT
    assert "reason" in result
    assert result["reason"] == "entry_not_loaded"


def _stored_file(hass_storage: dict[str, object]) -> dict[str, object]:
    """Return the data of the registry file in the mocked storage."""
    envelope = cast("dict[str, object]", hass_storage[KEY])
    return cast("dict[str, object]", envelope["data"])


async def _damage_and_reload(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    key: str,
    zone_id: str | None = None,
) -> None:
    """Make a stored value unreadable and let the entry read the file again."""
    data = _stored_file(hass_storage)
    if zone_id is None:
        positions = cast("dict[str, dict[str, object]]", data["home"])
    else:
        zones = cast("dict[str, dict[str, dict[str, object]]]", data["zones"])
        positions = zones[zone_id]
    positions[key]["value"] = "damaged"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


# --- The menus and the forms ---------------------------------------------------------


async def test_parameters_of_the_home_are_offered_in_five_groups(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The second menu lists the groups."""
    await configure.load(config_entry)

    menu = await configure.open_step(config_entry.entry_id, "home")

    assert "type" in menu
    assert menu["type"] is FlowResultType.MENU
    assert "menu_options" in menu
    assert menu["menu_options"] == [f"home_{group}" for group in DEFAULT_FORMS]


def test_every_parameter_is_in_exactly_one_group() -> None:
    """No parameter is left without a field."""
    values = [
        field
        for fields in DEFAULT_FORMS.values()
        for field in fields
        if "_range_" not in field
    ]

    assert sorted(values) == sorted(PARAMETERS)


@pytest.mark.parametrize("group", list(DEFAULT_FORMS))
async def test_form_shows_the_value_in_force_and_the_range_of_a_tuned_one(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry, group: str
) -> None:
    """With no own parameters every field shows the default, with no error."""
    form = await _open_group(configure, config_entry, group)

    assert configure.suggested_values(form) == DEFAULT_FORMS[group]
    assert form.get("errors") == {}


@pytest.mark.parametrize("group", list(DEFAULT_FORMS))
async def test_field_moves_by_the_step_and_names_the_unit_of_its_parameter(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry, group: str
) -> None:
    """The ends of a range are entered the same way as the value."""
    form = await _open_group(configure, config_entry, group)

    assert "data_schema" in form
    fields = cast(
        "Mapping[SchemaMarker, selector.NumberSelector]", form["data_schema"].schema
    )
    assert len(fields) == len(DEFAULT_FORMS[group])
    for marker, field in fields.items():
        assert isinstance(marker.schema, str)
        definition = PARAMETERS[marker.schema.split("_range_")[0]]
        # A share has no unit to show.
        share = definition.unit is ParameterUnit.FRACTION
        assert field.config == {
            "min": definition.allowed.lower,
            "max": definition.allowed.upper,
            "step": definition.step,
            "mode": "box",
            **({} if share else {"unit_of_measurement": definition.unit.value}),
        }, marker.schema


@pytest.mark.parametrize(
    ("group", "changes"),
    [
        (
            "comfort",
            {
                "tolerance": 0.7,
                "offset_lower": -0.5,
                "offset_upper": 1.5,
                "humidity_weight": 0.04,
                "humidity_weight_range_upper": 0.08,
                "humidity_reference": 50.0,
                "floor_weight": 0.25,
            },
        ),
        (
            "base",
            {
                "base_hysteresis": 0.2,
                "base_lead": 0.0,
                "base_lead_range_upper": 120.0,
                "cycle_interval": 10.0,
            },
        ),
        (
            "valve",
            {
                "safety_limit": 25.0,
                "min_open_time": 15.0,
                "min_close_time": 30.0,
                "valve_changes_per_hour": 4.0,
                "valve_delay": 0.0,
                "min_pulse": 15.0,
            },
        ),
        (
            "mass_protection",
            {
                "mass_protection_interval": 4.5,
                "mass_protection_interval_range_lower": 2.0,
                "mass_protection_duration": 25.0,
                "mass_protection_duration_range_upper": 40.0,
            },
        ),
        (
            "model",
            {
                "heating_time": 25.0,
                "heating_time_range_lower": 10.0,
                "cooling_time": 45.0,
                "prediction_horizon": 80.0,
                "veto_threshold": 0.3,
            },
        ),
    ],
)
async def test_each_group_saves_its_parameters_without_reloading_the_entry(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    setups: list[str],
    group: str,
    changes: dict[str, float],
) -> None:
    """The changes are one version of the registry and survive a reload."""
    entry = config_entry_with_options
    form = await _open_group(configure, entry, group)
    runtime = entry.runtime_data

    result = await _submit_changes(configure, form, changes)

    _assert_saved(result)
    assert entry.runtime_data is runtime
    assert len(setups) == 1
    assert configure.stored_options(entry) == {CONF_SETPOINT: 21.0}
    assert runtime.parameters.state.version == 1
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    reopened = await _open_group(configure, entry, group)
    assert configure.suggested_values(reopened) == DEFAULT_FORMS[group] | changes


async def test_saved_parameter_is_read_from_the_registry_at_once(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Value and range come from the administrator."""
    form = await _open_group(configure, config_entry, "model")

    result = await _submit_changes(
        configure, form, {"heating_time": 25.0, "cooling_time_range_upper": 120.0}
    )

    _assert_saved(result)
    state = config_entry.runtime_data.parameters.state
    assert state.value("heating_time") == 25.0
    assert state.value_source("heating_time") is Source.ADMINISTRATOR
    assert state.value_range("cooling_time") == Bounds(30.0, 120.0)


# --- Only the deviations are stored (rule N1) ----------------------------------------


@pytest.mark.parametrize("group", list(DEFAULT_FORMS))
async def test_submitting_the_defaults_stores_nothing(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry, group: str
) -> None:
    """The home keeps following the defaults of the integration."""
    form = await _open_group(configure, config_entry, group)

    result = await _submit_changes(configure, form, {})

    _assert_saved(result)
    state = config_entry.runtime_data.parameters.state
    assert state.version == 0
    assert state.home == {}


async def test_value_and_range_set_back_to_the_default_are_no_longer_stored(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The home then has no own position."""
    changed = {"heating_time": 25.0, "heating_time_range_upper": 40.0}
    form = await _open_group(configure, config_entry, "model")
    _assert_saved(await _submit_changes(configure, form, changed))
    form = await _open_group(configure, config_entry, "model")

    result = await _submit_changes(
        configure, form, {"heating_time": 20.0, "heating_time_range_upper": 30.0}
    )

    _assert_saved(result)
    state = config_entry.runtime_data.parameters.state
    assert state.home == {}
    assert state.version == 2


async def test_zero_is_a_value_of_its_own(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A lead of 0 switches it off; it is not a missing value."""
    form = await _open_group(configure, config_entry, "base")

    _assert_saved(await _submit_changes(configure, form, {"base_lead": 0.0}))

    state = config_entry.runtime_data.parameters.state
    assert state.home["base_lead"].value == 0.0
    assert state.value("base_lead") == 0.0


async def test_learned_value_equal_to_the_default_stays_learned(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A form submitted as shown does not take the value away from the learning."""
    await configure.load(config_entry)
    await configure.write(config_entry, ValueEdit("heating_time", 22.0))
    registry = config_entry.runtime_data.parameters
    assert (
        await registry.async_change_learned(
            "heating_time", 20.0, zone_id=None, setpoint=23.5, zone_ids=()
        )
        is None
    )
    form = await _open_group(configure, config_entry, "model")

    _assert_saved(await _submit_changes(configure, form, {}))

    assert registry.state.value_source("heating_time") is Source.LEARNED


async def test_narrowed_range_moves_a_learned_value_to_its_end(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The value nobody typed in stays learned."""
    await configure.load(config_entry)
    registry = config_entry.runtime_data.parameters
    assert (
        await registry.async_change_learned(
            "heating_time", 24.0, zone_id=None, setpoint=23.5, zone_ids=()
        )
        is None
    )
    form = await _open_group(configure, config_entry, "model")

    _assert_saved(
        await _submit_changes(configure, form, {"heating_time_range_upper": 21.0})
    )

    assert registry.state.value("heating_time") == 21.0
    assert registry.state.value_source("heating_time") is Source.LEARNED


# --- Changes made while the form was open --------------------------------------------


async def test_value_changed_while_the_form_was_open_is_not_undone(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Only the fields the administrator changed are written."""
    form = await _open_group(configure, config_entry, "comfort")
    await configure.write(config_entry, ValueEdit("tolerance", 0.8))

    _assert_saved(await _submit_changes(configure, form, {"floor_weight": 0.25}))

    state = config_entry.runtime_data.parameters.state
    assert state.value("tolerance") == 0.8
    assert state.value("floor_weight") == 0.25


async def test_value_changed_while_the_form_was_open_survives_a_refusal(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The corrected submit does not undo it either."""
    form = await _open_group(configure, config_entry, "comfort")
    await configure.write(config_entry, ValueEdit("tolerance", 0.8))
    refused = await _submit_changes(configure, form, {"floor_weight": 0.51})
    _assert_refused(refused, {"floor_weight": "not_on_step"}, {})

    _assert_saved(await _submit_changes(configure, refused, {"floor_weight": 0.25}))

    state = config_entry.runtime_data.parameters.state
    assert state.value("tolerance") == 0.8
    assert state.value("floor_weight") == 0.25


@pytest.mark.parametrize(
    ("meanwhile", "changed", "expected"),
    [
        ((10.0, 30.0), {"heating_time_range_upper": 40.0}, Bounds(10.0, 40.0)),
        ((15.0, 40.0), {"heating_time_range_lower": 10.0}, Bounds(10.0, 40.0)),
    ],
)
async def test_end_of_a_range_left_alone_keeps_the_current_one(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    meanwhile: tuple[float, float],
    changed: dict[str, float],
    expected: Bounds,
) -> None:
    """Also the other end of a changed range is not put back to what was shown."""
    form = await _open_group(configure, config_entry, "model")
    await configure.write(config_entry, RangeEdit("heating_time", *meanwhile))

    _assert_saved(await _submit_changes(configure, form, changed))

    state = config_entry.runtime_data.parameters.state
    assert state.value_range("heating_time") == expected


async def test_form_open_across_a_reload_writes_to_the_new_registry(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The registry of the moment of the submit takes the change."""
    form = await _open_group(configure, config_entry, "comfort")
    old = config_entry.runtime_data.parameters
    assert await hass.config_entries.async_reload(config_entry.entry_id)

    _assert_saved(await _submit_changes(configure, form, {"tolerance": 0.7}))

    assert config_entry.runtime_data.parameters is not old
    assert config_entry.runtime_data.parameters.state.value("tolerance") == 0.7


async def test_setpoint_stored_while_the_form_was_open_is_kept(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    setups: list[str],
) -> None:
    """The flow ends with the options as they are, so it undoes and reloads nothing."""
    entry = config_entry_with_options
    form = await _open_group(configure, entry, "comfort")
    options: dict[str, object] = {CONF_SETPOINT: 22.0}
    assert hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()

    _assert_saved(await _submit_changes(configure, form, {"tolerance": 0.7}))

    assert configure.stored_options(entry) == {CONF_SETPOINT: 22.0}
    assert len(setups) == 2


async def test_setpoint_stored_during_the_save_is_kept(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The options are read after the parameters are written."""
    entry = config_entry_with_options
    form = await _open_group(configure, entry, "comfort")
    save = ParameterRegistry.async_save

    async def _save_and_store_setpoint(registry: ParameterRegistry) -> None:
        await save(registry)
        options: dict[str, object] = {CONF_SETPOINT: 22.0}
        hass.config_entries.async_update_entry(entry, options=options)

    monkeypatch.setattr(ParameterRegistry, "async_save", _save_and_store_setpoint)

    _assert_saved(await _submit_changes(configure, form, {"tolerance": 0.7}))

    assert configure.stored_options(entry) == {CONF_SETPOINT: 22.0}


async def test_true_in_a_field_is_stored_as_the_number_one(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """The selector turns true into 1.0, so the registry never holds a bool."""
    await configure.load(config_entry)
    await configure.write(config_entry, ValueEdit("offset_upper", 1.5))
    form = await _open_group(configure, config_entry, "comfort")

    _assert_saved(await _submit_changes(configure, form, {"offset_upper": True}))

    state = config_entry.runtime_data.parameters.state
    # True == 1.0, so only the type tells a stored number from a stored bool.
    assert state.value("offset_upper") == 1.0
    assert not isinstance(state.value("offset_upper"), bool)


async def test_refused_form_shows_what_was_changed_in_the_meantime(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The error is about the current numbers, so the form shows them."""
    form = await _open_group(configure, config_entry, "model")
    await configure.write(
        config_entry,
        ValueEdit("heating_time", 15.0),
        RangeEdit("heating_time", 10.0, 18.0),
    )

    refused = await _submit_changes(configure, form, {"heating_time_range_lower": 19.0})

    _assert_refused(
        refused,
        {"heating_time_range_upper": "reversed_range"},
        {"reversed_range_limit": "19"},
    )
    assert configure.suggested_values(refused) == {
        **DEFAULT_FORMS["model"],
        **_tuned("heating_time", 15.0, 19.0, 18.0),
    }

    # 30 is what the form showed at first; it counts as entered now.
    _assert_saved(
        await _submit_changes(
            configure, refused, {"heating_time": 20.0, "heating_time_range_upper": 30.0}
        )
    )

    state = config_entry.runtime_data.parameters.state
    assert state.value_range("heating_time") == Bounds(19.0, 30.0)
    assert state.value("heating_time") == 20.0


async def test_refused_form_keeps_marks_entries_and_changes_of_others_together(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """A damaged value, two errors with two numbers and a change made meanwhile."""
    await configure.load(config_entry)
    await configure.write(config_entry, ValueEdit("veto_threshold", 0.2))
    await _damage_and_reload(hass, config_entry, hass_storage, "veto_threshold")
    form = await _open_group(configure, config_entry, "model")
    marks = {
        "veto_threshold": "invalid_stored_value",
        "veto_threshold_range_lower": "invalid_stored_value",
        "veto_threshold_range_upper": "invalid_stored_value",
    }
    assert form.get("errors") == marks
    await configure.write(config_entry, ValueEdit("prediction_horizon", 80.0))

    first = await _submit_changes(
        configure, form, {"heating_time": 31.0, "cooling_time": 91.0}
    )

    _assert_refused(
        first,
        {
            **marks,
            "heating_time": "value_out_of_range",
            "cooling_time": "refused_too",
        },
        {"value_out_of_range_limit": "30"},
    )
    entered = {**DEFAULT_FORMS["model"], "cooling_time": 91.0}
    assert configure.suggested_values(first) == {
        **entered,
        "heating_time": 31.0,
        "prediction_horizon": 80.0,
    }

    second = await _submit_changes(configure, first, {"heating_time": 25.0})

    _assert_refused(
        second,
        {**marks, "cooling_time": "value_out_of_range"},
        {"value_out_of_range_limit": "90"},
    )
    assert configure.suggested_values(second) == {
        **entered,
        "heating_time": 25.0,
        "prediction_horizon": 80.0,
    }

    _assert_saved(await _submit_changes(configure, second, {"cooling_time": 45.0}))

    registry = config_entry.runtime_data.parameters
    assert registry.skipped == ()
    assert registry.state.value("prediction_horizon") == 80.0
    assert registry.state.value("heating_time") == 25.0
    assert registry.state.value("cooling_time") == 45.0


async def test_error_of_a_damaged_field_replaces_its_mark(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """The administrator has entered a value there, so its own error matters more."""
    await configure.load(config_entry)
    await configure.write(config_entry, ValueEdit("safety_limit", 25.0))
    await _damage_and_reload(hass, config_entry, hass_storage, "safety_limit")
    form = await _open_group(configure, config_entry, "valve")

    result = await _submit_changes(configure, form, {"safety_limit": 23.0})

    _assert_refused(
        result,
        {"safety_limit": "safety_not_above_setpoint"},
        {"safety_not_above_setpoint_limit": "23.5"},
    )


# --- Numbers and ranges (rules N2, N10) ----------------------------------------------


@pytest.mark.parametrize(
    ("group", "changes", "errors", "placeholders"),
    [
        ("base", {"base_hysteresis": 0.07}, {"base_hysteresis": "not_on_step"}, {}),
        (
            "base",
            {"base_hysteresis_range_upper": 0.42},
            {"base_hysteresis_range_upper": "not_on_step"},
            {},
        ),
        ("comfort", {"humidity_weight": 0.035}, {"humidity_weight": "not_on_step"}, {}),
        (
            "mass_protection",
            {"mass_protection_interval": 1.7},
            {"mass_protection_interval": "not_on_step"},
            {},
        ),
        ("comfort", {"tolerance": float("nan")}, {"tolerance": "not_a_number"}, {}),
        (
            "model",
            {"heating_time_range_lower": float("nan")},
            {"heating_time_range_lower": "not_a_number"},
            {},
        ),
        (
            "model",
            {"heating_time": 31.0},
            {"heating_time": "value_out_of_range"},
            {"value_out_of_range_limit": "30"},
        ),
        (
            "model",
            {"heating_time_range_lower": 25.0},
            {"heating_time_range_lower": "range_excludes_value"},
            {"range_excludes_value_limit": "20"},
        ),
        # The number to name is 0, which is a value like any other.
        (
            "model",
            {"veto_threshold_range_lower": 0.1},
            {"veto_threshold_range_lower": "range_excludes_value"},
            {"range_excludes_value_limit": "0"},
        ),
        (
            "model",
            {"heating_time_range_lower": 30.0, "heating_time_range_upper": 25.0},
            {"heating_time_range_upper": "reversed_range"},
            {"reversed_range_limit": "30"},
        ),
        # Two reasons at once: each field has its own error.
        (
            "model",
            {"heating_time": 25.5, "cooling_time_range_upper": float("nan")},
            {
                "heating_time": "not_on_step",
                "cooling_time_range_upper": "not_a_number",
            },
            {},
        ),
        # Two errors of one kind that name the same number.
        (
            "model",
            {"cooling_time": 91.0, "prediction_horizon": 91.0},
            {
                "cooling_time": "value_out_of_range",
                "prediction_horizon": "value_out_of_range",
            },
            {"value_out_of_range_limit": "90"},
        ),
    ],
)
async def test_refused_field_shows_why_and_nothing_is_saved(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    group: str,
    changes: dict[str, float],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """The form stays open with what was entered."""
    form = await _open_group(configure, config_entry, group)

    result = await _submit_changes(configure, form, changes)

    _assert_refused(result, errors, placeholders)
    shown = configure.suggested_values(result)
    assert list(shown) == list(DEFAULT_FORMS[group])
    # NaN is not equal to itself, so compare the texts.
    assert {key: str(shown[key]) for key in changes} == {
        key: str(value) for key, value in changes.items()
    }
    assert config_entry.runtime_data.parameters.state.version == 0


async def test_second_error_that_names_another_number_is_marked_without_it(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The texts of a form share their numbers, so the second reason comes later."""
    form = await _open_group(configure, config_entry, "model")

    first = await _submit_changes(
        configure, form, {"heating_time": 31.0, "cooling_time": 91.0}
    )

    _assert_refused(
        first,
        {"heating_time": "value_out_of_range", "cooling_time": "refused_too"},
        {"value_out_of_range_limit": "30"},
    )

    second = await _submit_changes(configure, first, {"heating_time": 25.0})

    _assert_refused(
        second,
        {"cooling_time": "value_out_of_range"},
        {"value_out_of_range_limit": "90"},
    )


async def test_floating_point_noise_is_no_error(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """0.1 + 0.2 is stored as 0.3."""
    form = await _open_group(configure, config_entry, "model")

    _assert_saved(await _submit_changes(configure, form, {"veto_threshold": 0.1 + 0.2}))

    state = config_entry.runtime_data.parameters.state
    assert state.value("veto_threshold") == 0.3


@pytest.mark.parametrize(
    ("group", "changes"),
    [
        (
            "model",
            {
                "heating_time": 120.0,
                "heating_time_range_lower": 5.0,
                "heating_time_range_upper": 120.0,
            },
        ),
        (
            "mass_protection",
            {
                "mass_protection_interval": 1.5,
                "mass_protection_interval_range_lower": 0.5,
                "mass_protection_interval_range_upper": 24.0,
            },
        ),
    ],
)
async def test_range_up_to_the_outermost_limits_is_saved(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    group: str,
    changes: dict[str, float],
) -> None:
    """The administrator widens the range as far as the integration allows."""
    form = await _open_group(configure, config_entry, group)

    _assert_saved(await _submit_changes(configure, form, changes))

    assert config_entry.runtime_data.parameters.state.version == 1


@pytest.mark.parametrize(
    ("group", "field", "entered", "message"),
    [
        ("model", "heating_time_range_lower", 4.0, "Value 4.0 is too small"),
        ("model", "heating_time_range_upper", 121.0, "Value 121.0 is too large"),
        ("model", "heating_time", 121.0, "Value 121.0 is too large"),
        ("comfort", "offset_lower", -1.6, "Value -1.6 is too small"),
        ("comfort", "offset_upper", -0.1, "Value -0.1 is too small"),
        ("valve", "safety_limit", 30.1, "Value 30.1 is too large"),
    ],
)
async def test_value_one_step_beyond_the_limits_is_refused(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    group: str,
    field: str,
    entered: float,
    message: str,
) -> None:
    """The selector of the field holds the outermost limits of the parameter."""
    form = await _open_group(configure, config_entry, group)

    with pytest.raises(INVALID_DATA) as raised:
        await _submit_changes(configure, form, {field: entered})

    assert cast("SchemaErrors", raised.value).schema_errors == {field: message}
    assert config_entry.runtime_data.parameters.state.version == 0


@pytest.mark.parametrize("group", list(DEFAULT_FORMS))
async def test_form_without_one_of_its_fields_is_refused(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry, group: str
) -> None:
    """Without its value or its whole range a parameter would go back to the default."""
    form = await _open_group(configure, config_entry, group)

    for field in DEFAULT_FORMS[group]:
        values = configure.suggested_values(form)
        del values[field]
        with pytest.raises(INVALID_DATA) as raised:
            await configure.submit(form, values)
        assert cast("SchemaErrors", raised.value).schema_errors == {
            field: "required key not provided"
        }


@pytest.mark.parametrize("title", ["", "  "])
async def test_zone_without_a_name_is_called_so_in_an_error(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry, title: str
) -> None:
    """Home Assistant lets a zone be renamed to nothing."""
    await configure.load(config_entry)
    zone_id = await configure.add_zone(config_entry, title)
    await configure.write(
        config_entry, RangeEdit("heating_time", 15.0, 22.0), zone_id=zone_id
    )
    form = await _open_group(configure, config_entry, "model")

    result = await _submit_changes(configure, form, {"heating_time": 25.0})

    _assert_refused(
        result,
        {"heating_time": "value_out_of_range_zone"},
        {
            "value_out_of_range_zone_limit": "22",
            "value_out_of_range_zone_zone": "no name",
        },
    )


@pytest.mark.parametrize(
    ("zone_edit", "changes", "errors", "placeholders"),
    [
        pytest.param(
            RangeEdit("heating_time", 15.0, 22.0),
            {"heating_time": 25.0},
            {"heating_time": "value_out_of_range_zone"},
            {
                "value_out_of_range_zone_limit": "22",
                "value_out_of_range_zone_zone": "Bathroom",
            },
            id="home value outside the range of a zone",
        ),
        pytest.param(
            ValueEdit("heating_time", 28.0),
            {"heating_time_range_upper": 25.0},
            {"heating_time_range_upper": "range_excludes_value_zone"},
            {
                "range_excludes_value_zone_limit": "28",
                "range_excludes_value_zone_zone": "Bathroom",
            },
            id="home range without the value of a zone",
        ),
    ],
)
async def test_change_of_the_home_that_breaks_a_zone_is_refused_with_its_name(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    zone_edit: ValueEdit | RangeEdit,
    changes: dict[str, float],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """Also a zone the model leaves out, which reads the other half from the home."""
    await configure.load(config_entry)
    zone_id = await configure.add_zone(config_entry, "Bathroom")
    await configure.write(config_entry, zone_edit, zone_id=zone_id)
    version = config_entry.runtime_data.parameters.state.version
    form = await _open_group(configure, config_entry, "model")

    result = await _submit_changes(configure, form, changes)

    _assert_refused(result, errors, placeholders)
    assert config_entry.runtime_data.parameters.state.version == version


async def test_zones_left_out_of_range_by_damaged_data_block_nothing_else(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """A rule broken before does not stop another parameter of the group."""
    await configure.load(config_entry)
    zone_ids = [
        await configure.add_zone(config_entry, title)
        for title in ("Bathroom", "Office")
    ]
    await configure.write(config_entry, ValueEdit("prediction_horizon", 85.0))
    for zone_id in zone_ids:
        await configure.write(
            config_entry,
            RangeEdit("prediction_horizon", 80.0, 90.0),
            zone_id=zone_id,
        )
    await _damage_and_reload(hass, config_entry, hass_storage, "prediction_horizon")
    form = await _open_group(configure, config_entry, "model")

    _assert_saved(await _submit_changes(configure, form, {"cooling_time": 45.0}))

    assert config_entry.runtime_data.parameters.state.value("cooling_time") == 45.0


# --- Values that contradict each other (rule N8) -------------------------------------


@pytest.mark.parametrize(
    ("options", "limit", "setpoint"),
    [
        # Without a stored setpoint it is 23.5.
        ({}, 23.0, "23.5"),
        ({}, 23.5, "23.5"),
        ({CONF_SETPOINT: 21.0}, 21.0, "21"),
        # A damaged setpoint leaves the default in use.
        ({CONF_SETPOINT: "warm"}, 23.0, "23.5"),
    ],
)
async def test_safety_limit_not_above_the_setpoint_is_refused(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    options: dict[str, object],
    limit: float,
    setpoint: str,
) -> None:
    """The text names the setpoint in use."""
    entry = add_entry(options)
    form = await _open_group(configure, entry, "valve")

    result = await _submit_changes(configure, form, {"safety_limit": limit})

    _assert_refused(
        result,
        {"safety_limit": "safety_not_above_setpoint"},
        {"safety_not_above_setpoint_limit": setpoint},
    )
    assert entry.runtime_data.parameters.state.version == 0


@pytest.mark.parametrize(
    ("options", "limit"),
    [({}, 23.6), ({CONF_SETPOINT: 21.0}, 21.1)],
)
async def test_safety_limit_one_step_above_the_setpoint_is_saved(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    options: dict[str, object],
    limit: float,
) -> None:
    """The setpoint in use counts, not the default one."""
    entry = add_entry(options)
    form = await _open_group(configure, entry, "valve")

    _assert_saved(await _submit_changes(configure, form, {"safety_limit": limit}))

    assert entry.runtime_data.parameters.state.value("safety_limit") == limit


async def test_safety_limit_is_checked_against_the_setpoint_of_the_submit(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """A setpoint raised while the form was open counts."""
    form = await _open_group(configure, config_entry, "valve")
    options: dict[str, object] = {CONF_SETPOINT: 25.0}
    assert hass.config_entries.async_update_entry(config_entry, options=options)
    await hass.async_block_till_done()

    result = await _submit_changes(configure, form, {"safety_limit": 24.0})

    _assert_refused(
        result,
        {"safety_limit": "safety_not_above_setpoint"},
        {"safety_not_above_setpoint_limit": "25"},
    )


@pytest.mark.parametrize(
    ("stored", "group", "changes", "errors", "placeholders"),
    [
        pytest.param(
            [],
            "valve",
            {"min_pulse": 60.0},
            {"min_pulse": "mass_shorter_than_pulse"},
            {"mass_shorter_than_pulse_limit": "20"},
            id="pulse longer than the protection",
        ),
        pytest.param(
            [ValueEdit("mass_protection_duration", 30.0), ValueEdit("min_pulse", 25.0)],
            "mass_protection",
            {"mass_protection_duration": 24.0},
            {"mass_protection_duration": "mass_shorter_than_pulse"},
            {"mass_shorter_than_pulse_limit": "25"},
            id="protection shorter than the pulse",
        ),
        pytest.param(
            [ValueEdit("tolerance", 0.1)],
            "model",
            {"veto_threshold": 0.5},
            {"veto_threshold": "veto_above_tolerance"},
            {"veto_above_tolerance_limit": "0.1"},
            id="veto above the tolerance",
        ),
        pytest.param(
            [ValueEdit("veto_threshold", 0.3)],
            "comfort",
            {"tolerance": 0.2},
            {"tolerance": "veto_above_tolerance"},
            {"veto_above_tolerance_limit": "0.3"},
            id="tolerance below the veto",
        ),
    ],
)
async def test_contradicting_pair_is_refused_at_the_changed_field(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    stored: list[ValueEdit],
    group: str,
    changes: dict[str, float],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """The text names the other value of the pair."""
    await configure.load(config_entry)
    if stored:
        await configure.write(config_entry, *stored)
    version = config_entry.runtime_data.parameters.state.version
    form = await _open_group(configure, config_entry, group)

    result = await _submit_changes(configure, form, changes)

    _assert_refused(result, errors, placeholders)
    assert config_entry.runtime_data.parameters.state.version == version


@pytest.mark.parametrize(
    ("zone_edit", "group", "changes", "errors", "placeholders"),
    [
        pytest.param(
            ValueEdit("veto_threshold", 0.4),
            "comfort",
            {"tolerance": 0.3},
            {"tolerance": "veto_above_tolerance_zone"},
            {
                "veto_above_tolerance_zone_limit": "0.4",
                "veto_above_tolerance_zone_zone": "Bathroom",
            },
            id="tolerance below the veto of a zone",
        ),
        pytest.param(
            ValueEdit("min_pulse", 20.0),
            "mass_protection",
            {
                "mass_protection_duration": 19.0,
                "mass_protection_duration_range_lower": 10.0,
            },
            {"mass_protection_duration": "mass_shorter_than_pulse"},
            {"mass_shorter_than_pulse_limit": "20"},
            id="the home breaks the pair too",
        ),
    ],
)
async def test_change_of_the_home_that_breaks_a_pair_in_a_zone_is_refused(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    zone_edit: ValueEdit,
    group: str,
    changes: dict[str, float],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """A zone is named when only it has the conflict."""
    await configure.load(config_entry)
    zone_id = await configure.add_zone(config_entry, "Bathroom")
    await configure.write(config_entry, zone_edit, zone_id=zone_id)
    form = await _open_group(configure, config_entry, group)

    result = await _submit_changes(configure, form, changes)

    _assert_refused(result, errors, placeholders)


async def test_contradiction_from_before_blocks_no_other_parameter(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The safety limit below the setpoint stays; the valve delay is still saved."""
    await configure.load(config_entry)
    # Past the forms: a limit of 23.0 under the setpoint of 23.5 in use.
    await configure.set_safety_limit(config_entry, 23.0)
    form = await _open_group(configure, config_entry, "valve")

    _assert_saved(await _submit_changes(configure, form, {"valve_delay": 7.0}))

    assert config_entry.runtime_data.parameters.state.value("valve_delay") == 7.0


async def _break_the_mass_protection_pair(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
    hass_storage: dict[str, object],
) -> None:
    """Leave a pulse of 25 min over a protection of 20 min, as damaged data does."""
    await configure.load(entry)
    await configure.write(entry, ValueEdit("mass_protection_duration", 30.0))
    await configure.write(entry, ValueEdit("min_pulse", 25.0))
    await _damage_and_reload(hass, entry, hass_storage, "mass_protection_duration")


@pytest.mark.parametrize(
    ("group", "changes"),
    [
        pytest.param("comfort", {"tolerance": 0.7}, id="another parameter"),
        pytest.param(
            "mass_protection",
            {"mass_protection_duration_range_upper": 40.0},
            id="the range alone",
        ),
        pytest.param(
            "mass_protection",
            {"mass_protection_duration": 25.0},
            id="one write that ends the contradiction",
        ),
    ],
)
async def test_broken_pair_from_before_lets_these_writes_through(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    configure: Configure,
    group: str,
    changes: dict[str, float],
) -> None:
    """None of them makes the contradiction of the values."""
    await _break_the_mass_protection_pair(hass, config_entry, configure, hass_storage)
    form = await _open_group(configure, config_entry, group)

    _assert_saved(await _submit_changes(configure, form, changes))


async def test_broken_pair_from_before_does_not_refuse_the_setpoint(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    configure: Configure,
) -> None:
    """Only a safety limit refuses a setpoint."""
    await _break_the_mass_protection_pair(hass, config_entry, configure, hass_storage)
    form = await configure.open_step(config_entry.entry_id, "setpoint")

    _assert_saved(await configure.submit(form, {CONF_SETPOINT: 22.0}))

    assert configure.stored_options(config_entry) == {CONF_SETPOINT: 22.0}


async def test_value_that_leaves_a_broken_pair_broken_is_refused(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    configure: Configure,
) -> None:
    """A changed value of the pair has to end the contradiction."""
    await _break_the_mass_protection_pair(hass, config_entry, configure, hass_storage)
    form = await _open_group(configure, config_entry, "mass_protection")

    result = await _submit_changes(
        configure,
        form,
        {
            "mass_protection_duration": 24.0,
            "mass_protection_duration_range_upper": 40.0,
        },
    )

    # The ends of the range still wait for the approval of the damaged parameter.
    _assert_refused(
        result,
        {
            "mass_protection_duration": "mass_shorter_than_pulse",
            "mass_protection_duration_range_lower": "invalid_stored_value",
            "mass_protection_duration_range_upper": "invalid_stored_value",
        },
        {"mass_shorter_than_pulse_limit": "25"},
    )


async def test_range_that_moves_a_learned_value_into_a_contradiction_is_refused(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """The learned 24 min would become 22 min, under the pulse of 23 min."""
    await configure.load(config_entry)
    registry = config_entry.runtime_data.parameters
    assert (
        await registry.async_change_learned(
            "mass_protection_duration", 24.0, zone_id=None, setpoint=23.5, zone_ids=()
        )
        is None
    )
    await configure.write(config_entry, ValueEdit("min_pulse", 23.0))
    form = await _open_group(configure, config_entry, "mass_protection")

    result = await _submit_changes(
        configure, form, {"mass_protection_duration_range_upper": 22.0}
    )

    _assert_refused(
        result,
        {"mass_protection_duration_range_upper": "moved_mass_shorter_than_pulse"},
        {
            "moved_mass_shorter_than_pulse_limit": "23",
            "moved_mass_shorter_than_pulse_moved": "22",
        },
    )
    assert registry.state.value("mass_protection_duration") == 24.0


@pytest.mark.parametrize(
    ("changes", "field", "limit", "moved"),
    [
        pytest.param(
            {"prediction_horizon_range_lower": 82.0},
            "prediction_horizon_range_lower",
            "80",
            "82",
            id="lower end",
        ),
        pytest.param(
            {"prediction_horizon_range_upper": 68.0},
            "prediction_horizon_range_upper",
            "70",
            "68",
            id="upper end",
        ),
    ],
)
async def test_range_that_moves_a_learned_value_out_of_a_zone_names_where_it_goes(
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
    changes: dict[str, float],
    field: str,
    limit: str,
    moved: str,
) -> None:
    """The learned 76 lies in the range of the zone; only the changed end is wrong."""
    await configure.load(config_entry)
    zone_id = await configure.add_zone(config_entry, "Bathroom")
    await configure.write(
        config_entry, RangeEdit("prediction_horizon", 70.0, 80.0), zone_id=zone_id
    )
    registry = config_entry.runtime_data.parameters
    assert (
        await registry.async_change_learned(
            "prediction_horizon", 76.0, zone_id=None, setpoint=23.5, zone_ids=(zone_id,)
        )
        is None
    )
    form = await _open_group(configure, config_entry, "model")

    result = await _submit_changes(configure, form, changes)

    _assert_refused(
        result,
        {field: "moved_value_out_of_range_zone"},
        {
            "moved_value_out_of_range_zone_limit": limit,
            "moved_value_out_of_range_zone_moved": moved,
            "moved_value_out_of_range_zone_zone": "Bathroom",
        },
    )
    assert configure.suggested_values(result)["prediction_horizon"] == 76.0
    assert registry.state.value("prediction_horizon") == 76.0


# --- Damaged stored values (rule N9) -------------------------------------------------


async def test_damaged_value_is_marked_until_its_group_is_submitted(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """Also a submit with nothing changed approves what the form shows."""
    await configure.load(config_entry)
    await configure.write(config_entry, ValueEdit("heating_time", 25.0))
    await _damage_and_reload(hass, config_entry, hass_storage, "heating_time")
    registry = config_entry.runtime_data.parameters
    version = registry.state.version
    form = await _open_group(configure, config_entry, "model")
    assert configure.suggested_values(form) == DEFAULT_FORMS["model"]
    assert form.get("errors") == {
        "heating_time": "invalid_stored_value",
        "heating_time_range_lower": "invalid_stored_value",
        "heating_time_range_upper": "invalid_stored_value",
    }

    _assert_saved(await _submit_changes(configure, form, {}))

    assert registry.skipped == ()
    assert registry.state.version == version
    reopened = await _open_group(configure, config_entry, "model")
    assert reopened.get("errors") == {}
    assert _stored_file(hass_storage)["skipped"] == []


@pytest.mark.parametrize(
    ("group", "changes"),
    [
        pytest.param("comfort", {}, id="another group"),
        pytest.param("model", {"cooling_time": 91.0}, id="refused submit"),
    ],
)
async def test_damaged_value_stays_on_the_list_without_its_approval(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    group: str,
    changes: dict[str, float],
) -> None:
    """Only a saved form of its group takes it off the list."""
    await configure.load(config_entry)
    await configure.write(config_entry, ValueEdit("heating_time", 25.0))
    await _damage_and_reload(hass, config_entry, hass_storage, "heating_time")
    form = await _open_group(configure, config_entry, group)

    await _submit_changes(configure, form, changes)

    skipped = config_entry.runtime_data.parameters.skipped
    assert [(item.key, item.zone_id) for item in skipped] == [("heating_time", None)]


async def test_damaged_value_of_a_zone_is_not_marked_in_the_home(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """The form of the home neither shows nor approves it."""
    await configure.load(config_entry)
    zone_id = await configure.add_zone(config_entry, "Bathroom")
    await configure.write(
        config_entry, ValueEdit("heating_time", 25.0), zone_id=zone_id
    )
    await _damage_and_reload(
        hass, config_entry, hass_storage, "heating_time", zone_id=zone_id
    )
    form = await _open_group(configure, config_entry, "model")
    assert form.get("errors") == {}

    _assert_saved(await _submit_changes(configure, form, {}))

    skipped = config_entry.runtime_data.parameters.skipped
    assert [item.zone_id for item in skipped] == [zone_id]


async def test_submitting_a_group_of_the_home_ends_the_report_of_a_replaced_file(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """The administrator has then seen the values in force."""
    await configure.load(config_entry)
    _stored_file(hass_storage)["rebuilt_from"] = "parameters.corrupt"
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    registry = config_entry.runtime_data.parameters
    assert registry.rebuilt_from == "parameters.corrupt"
    form = await _open_group(configure, config_entry, "base")

    _assert_saved(await _submit_changes(configure, form, {}))

    assert registry.rebuilt_from is None


# --- An entry that is not loaded (rule N11) ------------------------------------------


async def test_entry_unloaded_at_the_first_menu_opens_no_second_one(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The entry is checked again at each step."""
    await configure.load(config_entry)
    menu = await configure.start(config_entry.entry_id)
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    _assert_aborted_as_not_loaded(await configure.choose(menu, "home"))


async def test_entry_unloaded_at_the_menu_of_groups_opens_no_form(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """A group of an unloaded entry has no values to show."""
    await configure.load(config_entry)
    menu = await configure.open_step(config_entry.entry_id, "home")
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    _assert_aborted_as_not_loaded(await configure.choose(menu, "home_comfort"))


async def test_entry_unloaded_at_the_open_form_stores_no_parameter(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """Nothing is saved, and the message says so."""
    form = await _open_group(configure, config_entry, "comfort")
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    result = await _submit_changes(configure, form, {"tolerance": 0.7})

    _assert_aborted_as_not_loaded(result)
    assert _stored_file(hass_storage)["home"] == {}


async def test_entry_being_unloaded_takes_no_parameter(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The registry is still there, but nothing reads it again."""
    form = await _open_group(configure, config_entry, "comfort")
    registry = config_entry.runtime_data.parameters
    finish = asyncio.Event()

    async def _held(_: ParameterRegistry) -> None:
        await finish.wait()

    monkeypatch.setattr(ParameterRegistry, "async_wait_for_writes", _held)
    unload = hass.async_create_task(
        hass.config_entries.async_unload(config_entry.entry_id)
    )
    await asyncio.sleep(0)
    assert config_entry.state is ConfigEntryState.UNLOAD_IN_PROGRESS
    assert "flow_id" in form
    changed: dict[str, object] = configure.suggested_values(form) | {"tolerance": 0.7}

    # Not Configure.submit: it waits for every task, also for the held unload.
    result = await cast(
        "Coroutine[object, object, FlowOutcome]",
        hass.config_entries.options.async_configure(form["flow_id"], changed),
    )

    _assert_aborted_as_not_loaded(result)
    assert registry.state.version == 0
    finish.set()
    assert await unload


# --- The form of a zone ---------------------------------------------------------------

# The fields of each form of a zone: those of the home without the cycle interval.
ZONE_FIELDS: dict[str, list[str]] = {
    group: [field for field in fields if field != "cycle_interval"]
    for group, fields in DEFAULT_FORMS.items()
}


def _zone_texts(group: str, zone: str, **home: str) -> dict[str, str]:
    """Return what the form of a zone names with the defaults in the home.

    home holds the values of the home that are not the default ones.
    """
    values = {
        f"{field}_home": f"{DEFAULT_FORMS[group][field]:g}"
        for field in ZONE_FIELDS[group]
    }
    changed = {f"{field}_home": value for field, value in home.items()}
    return {"zone_name": zone} | values | changed


async def _add_zone(
    configure: Configure,
    entry: PredictiveRegulatorConfigEntry,
    title: str = "Bathroom",
) -> str:
    """Load the entry, add a zone and return its id."""
    await configure.load(entry)
    return await configure.add_zone(entry, title)


async def _choose_zone(
    configure: Configure, entry: PredictiveRegulatorConfigEntry, zone_id: str
) -> FlowOutcome:
    """Open the list of zones and pick one."""
    listed = await configure.open_step(entry.entry_id, "zone")
    return await configure.submit(listed, {"zone_id": zone_id})


async def _open_zone(
    configure: Configure,
    entry: PredictiveRegulatorConfigEntry,
    zone_id: str,
    group: str,
) -> FlowOutcome:
    """Open the form of a group of a zone."""
    menu = await _choose_zone(configure, entry, zone_id)
    form = await configure.choose(menu, f"zone_{group}")
    assert "type" in form
    assert form["type"] is FlowResultType.FORM
    assert "step_id" in form
    assert form["step_id"] == f"zone_{group}"
    return form


async def _submit_fields(
    configure: Configure, form: FlowOutcome, changes: Mapping[str, float | None]
) -> FlowOutcome:
    """Submit as the panel does with some fields changed; None clears a field.

    The panel sends no key for an empty field.
    """
    values = {**configure.suggested_values(form), **changes}
    sent = {field: value for field, value in values.items() if value is not None}
    return await configure.submit(form, sent)


def _zone_values(
    entry: PredictiveRegulatorConfigEntry, zone_id: str
) -> dict[str, tuple[float | None, Bounds | None]]:
    """Return the own values and ranges of a zone."""
    positions = entry.runtime_data.parameters.state.zones.get(zone_id, {})
    return {key: (item.value, item.value_range) for key, item in positions.items()}


def _marks(*fields: str) -> dict[str, str]:
    return dict.fromkeys(fields, "invalid_stored_value")


async def _damage_zone_and_reload(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    zone_id: str,
) -> None:
    """Make the whole stored data of a zone unreadable and read the file again."""
    zones = cast("dict[str, object]", _stored_file(hass_storage)["zones"])
    zones[zone_id] = "damaged"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


def _assert_aborted(result: FlowOutcome, reason: str) -> None:
    assert "type" in result
    assert result["type"] is FlowResultType.ABORT
    assert "reason" in result
    assert result["reason"] == reason


# --- The list of zones and its menu ---------------------------------------------------


async def test_every_zone_is_offered_also_one_without_a_circuit(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A zone the model leaves out keeps its parameters; a nameless one is named."""
    bathroom = await _add_zone(configure, config_entry)
    nameless = await configure.add_zone(config_entry, " ")

    form = await configure.open_step(config_entry.entry_id, "zone")

    assert "data_schema" in form
    fields = cast(
        "Mapping[SchemaMarker, selector.SelectSelector]", form["data_schema"].schema
    )
    assert [(marker.schema, field.config) for marker, field in fields.items()] == [
        (
            "zone_id",
            {
                "options": [
                    {"value": bathroom, "label": "Bathroom"},
                    {"value": nameless, "label": "no name"},
                ],
                "multiple": False,
                "mode": "dropdown",
                "custom_value": False,
                "sort": False,
            },
        )
    ]


async def test_without_a_zone_the_flow_ends_with_a_message(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A list without options could not be submitted."""
    await configure.load(config_entry)

    _assert_aborted(
        await configure.open_step(config_entry.entry_id, "zone"), "no_zones"
    )


async def test_parameters_of_a_zone_are_offered_in_five_groups(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The groups of the home, after the zone is chosen."""
    zone_id = await _add_zone(configure, config_entry)

    menu = await _choose_zone(configure, config_entry, zone_id)

    assert "type" in menu
    assert menu["type"] is FlowResultType.MENU
    assert "menu_options" in menu
    assert menu["menu_options"] == [f"zone_{group}" for group in DEFAULT_FORMS]


# --- What the form of a zone shows (rule N1) ------------------------------------------


@pytest.mark.parametrize("group", list(DEFAULT_FORMS))
async def test_form_of_a_new_zone_is_empty_and_names_the_values_of_the_home(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry, group: str
) -> None:
    """Also the cycle interval has no field: the regulator has one cycle."""
    zone_id = await _add_zone(configure, config_entry)

    form = await _open_zone(configure, config_entry, zone_id, group)

    assert "data_schema" in form
    fields = cast("Mapping[SchemaMarker, object]", form["data_schema"].schema)
    assert [marker.schema for marker in fields] == ZONE_FIELDS[group]
    assert configure.suggested_values(form) == {}
    assert form.get("errors") == {}
    assert form.get("description_placeholders") == _zone_texts(group, "Bathroom")


async def test_form_of_a_zone_names_the_values_of_the_home_in_force(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A changed value and a changed range of the home, not the defaults."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry,
        ValueEdit("heating_time", 22.0),
        RangeEdit("cooling_time", 30.0, 120.0),
    )

    form = await _open_zone(configure, config_entry, zone_id, "model")

    assert form.get("description_placeholders") == _zone_texts(
        "model", "Bathroom", heating_time="22", cooling_time_range_upper="120"
    )


async def test_form_of_a_zone_shows_only_what_the_zone_has_of_its_own(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A value without a range, a range without a value; nothing of another zone."""
    bathroom = await _add_zone(configure, config_entry)
    office = await configure.add_zone(config_entry, "Office")
    await configure.write(
        config_entry,
        ValueEdit("heating_time", 25.0),
        RangeEdit("cooling_time", 30.0, 100.0),
        zone_id=bathroom,
    )

    form = await _open_zone(configure, config_entry, bathroom, "model")
    other = await _open_zone(configure, config_entry, office, "model")

    assert configure.suggested_values(form) == {
        "heating_time": 25.0,
        "cooling_time_range_lower": 30.0,
        "cooling_time_range_upper": 100.0,
    }
    assert configure.suggested_values(other) == {}


@pytest.mark.parametrize("group", list(DEFAULT_FORMS))
async def test_form_of_a_zone_submitted_unchanged_keeps_following_the_home(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry, group: str
) -> None:
    """Nothing of the home is copied into the zone, so a later change reaches it."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, group)

    _assert_saved(await _submit_fields(configure, form, {}))

    state = config_entry.runtime_data.parameters.state
    assert state.zones == {}
    assert state.version == 0
    await configure.write(config_entry, ValueEdit("tolerance", 0.7))
    state = config_entry.runtime_data.parameters.state
    assert state.value("tolerance", zone_id) == 0.7


async def test_zone_with_own_values_submitted_unchanged_writes_nothing(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """No new version for what is stored already."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry,
        ValueEdit("heating_time", 25.0),
        RangeEdit("cooling_time", 30.0, 100.0),
        zone_id=zone_id,
    )
    version = config_entry.runtime_data.parameters.state.version
    form = await _open_zone(configure, config_entry, zone_id, "model")

    _assert_saved(await _submit_fields(configure, form, {}))

    assert config_entry.runtime_data.parameters.state.version == version


@pytest.mark.parametrize(
    ("home", "entered"),
    [
        # The default, while the home has another value.
        pytest.param(0.7, 0.5, id="equal to the default"),
        pytest.param(0.7, 0.7, id="equal to the home"),
    ],
)
async def test_zone_keeps_every_value_it_was_given(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    home: float,
    entered: float,
) -> None:
    """A later change of the home does not reach it."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(config_entry, ValueEdit("tolerance", home))
    form = await _open_zone(configure, config_entry, zone_id, "comfort")

    _assert_saved(await _submit_fields(configure, form, {"tolerance": entered}))

    await configure.write(config_entry, ValueEdit("tolerance", 0.9))
    assert _zone_values(config_entry, zone_id) == {"tolerance": (entered, None)}
    state = config_entry.runtime_data.parameters.state
    assert state.value("tolerance", zone_id) == entered


async def test_deviation_of_one_zone_leaves_the_home_and_the_other_zone_alone(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Each zone has its own parameters."""
    bathroom = await _add_zone(configure, config_entry)
    office = await configure.add_zone(config_entry, "Office")
    form = await _open_zone(configure, config_entry, office, "base")

    _assert_saved(await _submit_fields(configure, form, {"base_hysteresis": 0.2}))

    state = config_entry.runtime_data.parameters.state
    assert state.home == {}
    assert _zone_values(config_entry, bathroom) == {}
    assert state.value("base_hysteresis", office) == 0.2
    assert state.value("base_hysteresis", bathroom) == 0.15


async def test_zero_in_a_zone_is_a_value_and_an_empty_field_is_none(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A lead of 0 switches it off for the zone; clearing it brings the home back."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, "base")

    _assert_saved(await _submit_fields(configure, form, {"base_lead": 0.0}))

    state = config_entry.runtime_data.parameters.state
    assert state.value("base_lead", zone_id) == 0.0
    reopened = await _open_zone(configure, config_entry, zone_id, "base")
    assert configure.suggested_values(reopened) == {"base_lead": 0.0}

    _assert_saved(await _submit_fields(configure, reopened, {"base_lead": None}))

    state = config_entry.runtime_data.parameters.state
    assert state.zones == {}
    assert state.value("base_lead", zone_id) == 20.0


async def test_clearing_the_fields_removes_the_value_and_the_range_on_their_own(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The value goes first and the range stays, then the range goes too."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry,
        ValueEdit("heating_time", 25.0),
        RangeEdit("heating_time", 10.0, 40.0),
        zone_id=zone_id,
    )
    form = await _open_zone(configure, config_entry, zone_id, "model")

    _assert_saved(await _submit_fields(configure, form, {"heating_time": None}))

    assert _zone_values(config_entry, zone_id) == {
        "heating_time": (None, Bounds(10.0, 40.0))
    }
    form = await _open_zone(configure, config_entry, zone_id, "model")
    _assert_saved(
        await _submit_fields(
            configure,
            form,
            {"heating_time_range_lower": None, "heating_time_range_upper": None},
        )
    )
    assert _zone_values(config_entry, zone_id) == {}


@pytest.mark.parametrize(
    ("group", "changes"),
    [
        (
            "comfort",
            {
                "tolerance": 0.7,
                "offset_lower": -0.5,
                "offset_upper": 1.5,
                "humidity_weight": 0.04,
                "humidity_reference": 50.0,
                "floor_weight": 0.25,
                "floor_weight_range_lower": 0.1,
                "floor_weight_range_upper": 0.6,
            },
        ),
        ("base", {"base_hysteresis": 0.2, "base_lead": 30.0}),
        (
            "valve",
            {
                "safety_limit": 25.0,
                "min_open_time": 15.0,
                "min_close_time": 30.0,
                "valve_changes_per_hour": 4.0,
                "valve_delay": 0.0,
                "min_pulse": 15.0,
            },
        ),
        (
            "mass_protection",
            {"mass_protection_interval": 4.5, "mass_protection_duration": 25.0},
        ),
        (
            "model",
            {"heating_time": 25.0, "cooling_time": 45.0, "veto_threshold": 0.3},
        ),
    ],
)
async def test_each_group_of_a_zone_saves_without_reloading_the_entry(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    setups: list[str],
    group: str,
    changes: dict[str, float],
) -> None:
    """The changes are one version of the registry and survive a reload."""
    entry = config_entry_with_options
    zone_id = await _add_zone(configure, entry)
    form = await _open_zone(configure, entry, zone_id, group)
    runtime = entry.runtime_data
    started = len(setups)

    _assert_saved(await _submit_fields(configure, form, changes))

    assert entry.runtime_data is runtime
    assert len(setups) == started
    assert configure.stored_options(entry) == {CONF_SETPOINT: 21.0}
    assert runtime.parameters.state.version == 1
    assert runtime.parameters.state.home == {}
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    reopened = await _open_zone(configure, entry, zone_id, group)
    assert configure.suggested_values(reopened) == changes


# --- Numbers and ranges of a zone (rules N2, N10) -------------------------------------


@pytest.mark.parametrize(
    ("group", "changes", "errors", "placeholders"),
    [
        ("base", {"base_hysteresis": 0.07}, {"base_hysteresis": "not_on_step"}, {}),
        ("comfort", {"tolerance": float("nan")}, {"tolerance": "not_a_number"}, {}),
        (
            "model",
            {"heating_time_range_lower": 30.0, "heating_time_range_upper": 25.0},
            {"heating_time_range_upper": "reversed_range"},
            {"reversed_range_limit": "30"},
        ),
        # A range of a zone is a pair: one end is not enough.
        (
            "model",
            {"heating_time_range_lower": 16.0},
            {"heating_time_range_upper": "incomplete_range"},
            {},
        ),
        (
            "model",
            {"heating_time_range_upper": 25.0},
            {"heating_time_range_lower": "incomplete_range"},
            {},
        ),
        # The value of the home is 20 and its range from 15 to 30.
        (
            "model",
            {"heating_time": 31.0},
            {"heating_time": "value_out_of_range_zone"},
            {
                "value_out_of_range_zone_limit": "30",
                "value_out_of_range_zone_zone": "Bathroom",
            },
        ),
        # The value of the home is 75.
        (
            "model",
            {
                "prediction_horizon_range_lower": 80.0,
                "prediction_horizon_range_upper": 90.0,
            },
            {"prediction_horizon_range_lower": "range_excludes_value_zone"},
            {
                "range_excludes_value_zone_limit": "75",
                "range_excludes_value_zone_zone": "Bathroom",
            },
        ),
        # Two mistakes at once: each field has its own error.
        (
            "model",
            {"heating_time": 25.5, "cooling_time_range_lower": 30.0},
            {
                "heating_time": "not_on_step",
                "cooling_time_range_upper": "incomplete_range",
            },
            {},
        ),
        # Two errors of one kind with two numbers: the second reason comes later.
        (
            "model",
            {"heating_time": 31.0, "cooling_time": 91.0},
            {"heating_time": "value_out_of_range_zone", "cooling_time": "refused_too"},
            {
                "value_out_of_range_zone_limit": "30",
                "value_out_of_range_zone_zone": "Bathroom",
            },
        ),
    ],
)
async def test_refused_field_of_a_zone_shows_why_and_nothing_is_saved(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    group: str,
    changes: dict[str, float],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """The form stays open with what was entered and nothing else filled in."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, group)

    result = await _submit_fields(configure, form, changes)

    _assert_refused(result, errors, _zone_texts(group, "Bathroom") | placeholders)
    # NaN is not equal to itself, so compare the texts.
    shown = configure.suggested_values(result)
    assert {key: str(value) for key, value in shown.items()} == {
        key: str(value) for key, value in changes.items()
    }
    assert config_entry.runtime_data.parameters.state.version == 0


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        # The value of the home, 75, lies in the range of the zone.
        pytest.param(
            {
                "prediction_horizon_range_lower": 70.0,
                "prediction_horizon_range_upper": 80.0,
            },
            (None, Bounds(70.0, 80.0)),
            id="range alone",
        ),
        pytest.param(
            {
                "prediction_horizon": 85.0,
                "prediction_horizon_range_lower": 80.0,
                "prediction_horizon_range_upper": 90.0,
            },
            (85.0, Bounds(80.0, 90.0)),
            id="range with its value",
        ),
        # Wider than the range of the home, up to the outermost limits.
        pytest.param(
            {
                "prediction_horizon": 180.0,
                "prediction_horizon_range_lower": 30.0,
                "prediction_horizon_range_upper": 180.0,
            },
            (180.0, Bounds(30.0, 180.0)),
            id="outermost limits",
        ),
    ],
)
async def test_range_of_a_zone_is_saved(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    changes: dict[str, float],
    expected: tuple[float | None, Bounds],
) -> None:
    """A zone is tuned in a range of its own."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, "model")

    _assert_saved(await _submit_fields(configure, form, changes))

    assert _zone_values(config_entry, zone_id) == {"prediction_horizon": expected}


@pytest.mark.parametrize(
    ("field", "entered", "message"),
    [
        ("heating_time_range_lower", 4.0, "Value 4.0 is too small"),
        ("heating_time_range_upper", 121.0, "Value 121.0 is too large"),
        ("heating_time", 121.0, "Value 121.0 is too large"),
    ],
)
async def test_value_of_a_zone_one_step_beyond_the_limits_is_refused(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    field: str,
    entered: float,
    message: str,
) -> None:
    """The selector of the field holds the outermost limits of the parameter."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, "model")

    with pytest.raises(INVALID_DATA) as raised:
        await _submit_fields(configure, form, {field: entered})

    assert cast("SchemaErrors", raised.value).schema_errors == {field: message}
    assert config_entry.runtime_data.parameters.state.version == 0


@pytest.mark.parametrize(
    ("changes", "errors", "placeholders"),
    [
        # The value of the zone is 85, that of the home 75.
        pytest.param(
            {"prediction_horizon": None},
            {"prediction_horizon": "value_out_of_range_zone"},
            {
                "value_out_of_range_zone_limit": "80",
                "value_out_of_range_zone_zone": "Bathroom",
            },
            id="value cleared, the one of the home outside the range",
        ),
        pytest.param(
            {"prediction_horizon_range_lower": None},
            {"prediction_horizon_range_lower": "incomplete_range"},
            {},
            id="one end cleared",
        ),
        pytest.param(
            {"prediction_horizon_range_upper": 82.0},
            {"prediction_horizon_range_upper": "range_excludes_value_zone"},
            {
                "range_excludes_value_zone_limit": "85",
                "range_excludes_value_zone_zone": "Bathroom",
            },
            id="range without the value of the zone",
        ),
    ],
)
async def test_change_that_leaves_the_zone_outside_its_range_is_refused(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    changes: dict[str, float | None],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """A cleared field stays empty in the refused form."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry,
        ValueEdit("prediction_horizon", 85.0),
        RangeEdit("prediction_horizon", 80.0, 90.0),
        zone_id=zone_id,
    )
    version = config_entry.runtime_data.parameters.state.version
    form = await _open_zone(configure, config_entry, zone_id, "model")

    result = await _submit_fields(configure, form, changes)

    _assert_refused(result, errors, _zone_texts("model", "Bathroom") | placeholders)
    expected = {**configure.suggested_values(form), **changes}
    assert configure.suggested_values(result) == {
        field: value for field, value in expected.items() if value is not None
    }
    assert config_entry.runtime_data.parameters.state.version == version


async def test_narrowed_range_of_a_zone_moves_its_learned_value_to_the_end(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The value nobody typed in stays learned."""
    zone_id = await _add_zone(configure, config_entry)
    registry = config_entry.runtime_data.parameters
    assert (
        await registry.async_change_learned(
            "heating_time", 24.0, zone_id=zone_id, setpoint=23.5, zone_ids=(zone_id,)
        )
        is None
    )
    form = await _open_zone(configure, config_entry, zone_id, "model")

    _assert_saved(
        await _submit_fields(
            configure,
            form,
            {"heating_time_range_lower": 15.0, "heating_time_range_upper": 21.0},
        )
    )

    assert registry.state.value("heating_time", zone_id) == 21.0
    assert registry.state.value_source("heating_time", zone_id) is Source.LEARNED


async def test_zone_left_outside_its_range_by_damaged_data_can_be_repaired(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """Another parameter is saved, and one zone is repaired with the other broken."""
    bathroom = await _add_zone(configure, config_entry)
    office = await configure.add_zone(config_entry, "Office")
    await configure.write(config_entry, ValueEdit("prediction_horizon", 85.0))
    for zone_id in (bathroom, office):
        await configure.write(
            config_entry,
            RangeEdit("prediction_horizon", 80.0, 90.0),
            zone_id=zone_id,
        )
    await _damage_and_reload(hass, config_entry, hass_storage, "prediction_horizon")
    form = await _open_zone(configure, config_entry, bathroom, "model")

    _assert_saved(await _submit_fields(configure, form, {"cooling_time": 45.0}))
    form = await _open_zone(configure, config_entry, bathroom, "model")
    _assert_saved(
        await _submit_fields(configure, form, {"prediction_horizon_range_lower": 70.0})
    )

    state = config_entry.runtime_data.parameters.state
    assert state.value("cooling_time", bathroom) == 45.0
    assert state.value_range("prediction_horizon", bathroom) == Bounds(70.0, 90.0)
    assert state.value_range("prediction_horizon", office) == Bounds(80.0, 90.0)


@pytest.mark.parametrize(
    ("entered", "group", "changes", "errors", "placeholders"),
    [
        pytest.param(
            {"heating_time_range_lower": 15.0, "heating_time_range_upper": 22.0},
            "model",
            {"heating_time": 25.0},
            {"heating_time": "value_out_of_range_zone"},
            {
                "value_out_of_range_zone_limit": "22",
                "value_out_of_range_zone_zone": "Bathroom",
            },
            id="value of the home outside the range of the zone",
        ),
        pytest.param(
            {"veto_threshold": 0.4},
            "comfort",
            {"tolerance": 0.3},
            {"tolerance": "veto_above_tolerance_zone"},
            {
                "veto_above_tolerance_zone_limit": "0.4",
                "veto_above_tolerance_zone_zone": "Bathroom",
            },
            id="tolerance of the home below the veto of the zone",
        ),
    ],
)
async def test_change_of_the_home_is_refused_by_what_was_set_for_a_zone(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    entered: dict[str, float],
    group: str,
    changes: dict[str, float],
    errors: dict[str, str],
    placeholders: dict[str, str],
) -> None:
    """The message of the form of the home names the zone."""
    zone_id = await _add_zone(configure, config_entry)
    zone_form = await _open_zone(configure, config_entry, zone_id, "model")
    _assert_saved(await _submit_fields(configure, zone_form, entered))
    form = await _open_group(configure, config_entry, group)

    result = await _submit_changes(configure, form, changes)

    _assert_refused(result, errors, placeholders)


# --- Changes made while the form of a zone was open -----------------------------------


async def test_field_cleared_in_a_refused_form_is_removed_by_the_next_submit(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The refusal of another field does not fill it in again."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(config_entry, ValueEdit("tolerance", 0.7), zone_id=zone_id)
    form = await _open_zone(configure, config_entry, zone_id, "comfort")

    refused = await _submit_fields(
        configure, form, {"tolerance": None, "floor_weight": 0.51}
    )

    _assert_refused(
        refused, {"floor_weight": "not_on_step"}, _zone_texts("comfort", "Bathroom")
    )
    assert configure.suggested_values(refused) == {"floor_weight": 0.51}
    assert _zone_values(config_entry, zone_id) == {"tolerance": (0.7, None)}

    _assert_saved(await _submit_fields(configure, refused, {"floor_weight": 0.25}))

    assert _zone_values(config_entry, zone_id) == {"floor_weight": (0.25, None)}


async def test_refused_form_of_a_zone_shows_what_was_changed_in_the_meantime(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Values that appeared, changed or went away, and those of the home."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry,
        ValueEdit("tolerance", 0.7),
        ValueEdit("humidity_reference", 50.0),
        zone_id=zone_id,
    )
    form = await _open_zone(configure, config_entry, zone_id, "comfort")
    await configure.write(
        config_entry,
        ValueEdit("tolerance", 0.8),
        ValueEdit("offset_upper", 1.2),
        ValueEdit("humidity_reference", None),
        zone_id=zone_id,
    )
    await configure.write(config_entry, ValueEdit("offset_lower", -0.5))

    refused = await _submit_fields(configure, form, {"floor_weight": 0.51})

    _assert_refused(
        refused,
        {"floor_weight": "not_on_step"},
        _zone_texts("comfort", "Bathroom", offset_lower="-0.5"),
    )
    assert configure.suggested_values(refused) == {
        "tolerance": 0.8,
        "offset_upper": 1.2,
        "floor_weight": 0.51,
    }

    _assert_saved(await _submit_fields(configure, refused, {"floor_weight": 0.25}))

    assert _zone_values(config_entry, zone_id) == {
        "tolerance": (0.8, None),
        "offset_upper": (1.2, None),
        "floor_weight": (0.25, None),
    }


async def test_value_of_a_zone_changed_while_its_form_was_open_is_not_undone(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Only the fields the administrator changed are written."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(config_entry, ValueEdit("tolerance", 0.7), zone_id=zone_id)
    form = await _open_zone(configure, config_entry, zone_id, "comfort")
    await configure.write(
        config_entry,
        ValueEdit("tolerance", 0.8),
        ValueEdit("offset_upper", 1.2),
        zone_id=zone_id,
    )

    _assert_saved(await _submit_fields(configure, form, {"floor_weight": 0.25}))

    assert _zone_values(config_entry, zone_id) == {
        "tolerance": (0.8, None),
        "offset_upper": (1.2, None),
        "floor_weight": (0.25, None),
    }


async def test_end_of_a_range_of_a_zone_left_alone_keeps_the_current_one(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The other end of a changed range is not put back to what was shown."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry, RangeEdit("heating_time", 10.0, 30.0), zone_id=zone_id
    )
    form = await _open_zone(configure, config_entry, zone_id, "model")
    await configure.write(
        config_entry, RangeEdit("heating_time", 12.0, 30.0), zone_id=zone_id
    )

    _assert_saved(
        await _submit_fields(configure, form, {"heating_time_range_upper": 40.0})
    )

    assert _zone_values(config_entry, zone_id) == {
        "heating_time": (None, Bounds(12.0, 40.0))
    }


async def test_form_of_a_zone_open_across_a_reload_writes_to_the_new_registry(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The registry of the moment of the submit takes the change."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, "comfort")
    old = config_entry.runtime_data.parameters
    assert await hass.config_entries.async_reload(config_entry.entry_id)

    _assert_saved(await _submit_fields(configure, form, {"tolerance": 0.7}))

    assert config_entry.runtime_data.parameters is not old
    assert _zone_values(config_entry, zone_id) == {"tolerance": (0.7, None)}


# --- Values that contradict each other in a zone (rule N8) ----------------------------


@pytest.mark.parametrize(
    ("options", "limit", "setpoint"),
    [
        ({}, 23.0, "23.5"),
        ({}, 23.5, "23.5"),
        ({CONF_SETPOINT: 21.0}, 21.0, "21"),
    ],
)
async def test_safety_limit_of_a_zone_not_above_the_setpoint_is_refused(
    configure: Configure,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    options: dict[str, object],
    limit: float,
    setpoint: str,
) -> None:
    """The text names the zone and the setpoint in use."""
    entry = add_entry(options)
    zone_id = await _add_zone(configure, entry)
    form = await _open_zone(configure, entry, zone_id, "valve")

    result = await _submit_fields(configure, form, {"safety_limit": limit})

    _assert_refused(
        result,
        {"safety_limit": "safety_not_above_setpoint_zone"},
        _zone_texts("valve", "Bathroom")
        | {
            "safety_not_above_setpoint_zone_limit": setpoint,
            "safety_not_above_setpoint_zone_zone": "Bathroom",
        },
    )
    assert entry.runtime_data.parameters.state.version == 0


async def test_safety_limit_of_a_zone_one_step_above_the_setpoint_is_saved(
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
) -> None:
    """The setpoint in use counts, not the default one."""
    entry = config_entry_with_options
    zone_id = await _add_zone(configure, entry)
    form = await _open_zone(configure, entry, zone_id, "valve")

    _assert_saved(await _submit_fields(configure, form, {"safety_limit": 21.1}))

    assert _zone_values(entry, zone_id) == {"safety_limit": (21.1, None)}


@pytest.mark.parametrize(
    ("home", "own", "group", "changes", "field", "error", "limit", "named"),
    [
        pytest.param(
            [],
            [],
            "valve",
            {"min_pulse": 25.0},
            "min_pulse",
            "mass_shorter_than_pulse_zone",
            "20",
            {},
            id="pulse of the zone above the protection of the home",
        ),
        pytest.param(
            [ValueEdit("min_pulse", 25.0), ValueEdit("mass_protection_duration", 30.0)],
            [],
            "mass_protection",
            {"mass_protection_duration": 24.0},
            "mass_protection_duration",
            "mass_shorter_than_pulse_zone",
            "25",
            {"mass_protection_duration": "30"},
            id="protection of the zone below the pulse of the home",
        ),
        pytest.param(
            [ValueEdit("tolerance", 0.3)],
            [],
            "model",
            {"veto_threshold": 0.4},
            "veto_threshold",
            "veto_above_tolerance_zone",
            "0.3",
            {},
            id="veto of the zone above the tolerance of the home",
        ),
        pytest.param(
            [ValueEdit("tolerance", 0.3)],
            [ValueEdit("tolerance", 0.6), ValueEdit("veto_threshold", 0.5)],
            "comfort",
            {"tolerance": None},
            "tolerance",
            "veto_above_tolerance_zone",
            "0.5",
            {"tolerance": "0.3"},
            id="cleared tolerance below the veto of the zone",
        ),
    ],
)
async def test_contradicting_pair_in_a_zone_is_refused_at_the_changed_field(
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    home: list[ValueEdit],
    own: list[ValueEdit],
    group: str,
    changes: dict[str, float | None],
    field: str,
    error: str,
    limit: str,
    named: dict[str, str],
) -> None:
    """The pair is made of the values in force in the zone."""
    zone_id = await _add_zone(configure, config_entry)
    # The values of the zone first: the home then does not contradict them yet.
    if own:
        await configure.write(config_entry, *own, zone_id=zone_id)
    if home:
        await configure.write(config_entry, *home)
    version = config_entry.runtime_data.parameters.state.version
    form = await _open_zone(configure, config_entry, zone_id, group)

    result = await _submit_fields(configure, form, changes)

    _assert_refused(
        result,
        {field: error},
        _zone_texts(group, "Bathroom", **named)
        | {f"{error}_limit": limit, f"{error}_zone": "Bathroom"},
    )
    assert config_entry.runtime_data.parameters.state.version == version


@pytest.mark.parametrize(
    ("group", "changes"),
    [
        pytest.param("valve", {"valve_delay": 7.0}, id="another parameter"),
        pytest.param(
            "mass_protection",
            {
                "mass_protection_duration_range_lower": 20.0,
                "mass_protection_duration_range_upper": 40.0,
            },
            id="the range alone",
        ),
        pytest.param(
            "mass_protection",
            {"mass_protection_duration": 25.0},
            id="one write that ends the contradiction",
        ),
    ],
)
async def test_broken_pair_of_a_zone_from_before_lets_these_writes_through(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    group: str,
    changes: dict[str, float],
) -> None:
    """A pulse of 25 min of the zone over a protection of 20 min of the home."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry,
        ValueEdit("mass_protection_duration", 30.0),
        ValueEdit("min_pulse", 25.0),
        zone_id=zone_id,
    )
    await _damage_and_reload(
        hass, config_entry, hass_storage, "mass_protection_duration", zone_id
    )
    form = await _open_zone(configure, config_entry, zone_id, group)

    _assert_saved(await _submit_fields(configure, form, changes))


async def test_value_that_leaves_a_broken_pair_of_a_zone_broken_is_refused(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """A changed range does not let the value written with it through."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry,
        ValueEdit("mass_protection_duration", 30.0),
        ValueEdit("min_pulse", 25.0),
        zone_id=zone_id,
    )
    await _damage_and_reload(
        hass, config_entry, hass_storage, "mass_protection_duration", zone_id
    )
    form = await _open_zone(configure, config_entry, zone_id, "mass_protection")

    result = await _submit_fields(
        configure,
        form,
        {
            "mass_protection_duration": 24.0,
            "mass_protection_duration_range_lower": 20.0,
            "mass_protection_duration_range_upper": 40.0,
        },
    )

    # The ends of the range still wait for the approval of the damaged parameter.
    _assert_refused(
        result,
        {
            "mass_protection_duration": "mass_shorter_than_pulse_zone",
            "mass_protection_duration_range_lower": "invalid_stored_value",
            "mass_protection_duration_range_upper": "invalid_stored_value",
        },
        _zone_texts("mass_protection", "Bathroom")
        | {
            "mass_shorter_than_pulse_zone_limit": "25",
            "mass_shorter_than_pulse_zone_zone": "Bathroom",
        },
    )


async def test_range_of_a_zone_that_moves_its_learned_value_into_a_pair_is_refused(
    configure: Configure, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The learned 24 min would become 22 min, under the pulse of 23 min."""
    zone_id = await _add_zone(configure, config_entry)
    registry = config_entry.runtime_data.parameters
    assert (
        await registry.async_change_learned(
            "mass_protection_duration",
            24.0,
            zone_id=zone_id,
            setpoint=23.5,
            zone_ids=(zone_id,),
        )
        is None
    )
    await configure.write(config_entry, ValueEdit("min_pulse", 23.0), zone_id=zone_id)
    form = await _open_zone(configure, config_entry, zone_id, "mass_protection")

    result = await _submit_fields(
        configure,
        form,
        {
            "mass_protection_duration_range_lower": 20.0,
            "mass_protection_duration_range_upper": 22.0,
        },
    )

    _assert_refused(
        result,
        {
            "mass_protection_duration_range_upper": (
                "moved_mass_shorter_than_pulse_zone"
            )
        },
        _zone_texts("mass_protection", "Bathroom")
        | {
            "moved_mass_shorter_than_pulse_zone_limit": "23",
            "moved_mass_shorter_than_pulse_zone_moved": "22",
            "moved_mass_shorter_than_pulse_zone_zone": "Bathroom",
        },
    )
    assert registry.state.value("mass_protection_duration", zone_id) == 24.0


# --- Damaged stored values of a zone (rule N9) ----------------------------------------


async def test_damaged_value_of_a_zone_is_marked_at_its_empty_fields(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """The value of the home is good and stays; another zone has no mark."""
    bathroom = await _add_zone(configure, config_entry)
    office = await configure.add_zone(config_entry, "Office")
    await configure.write(config_entry, ValueEdit("heating_time", 22.0))
    await configure.write(
        config_entry, ValueEdit("heating_time", 25.0), zone_id=bathroom
    )
    await _damage_and_reload(
        hass, config_entry, hass_storage, "heating_time", zone_id=bathroom
    )

    form = await _open_zone(configure, config_entry, bathroom, "model")
    other = await _open_zone(configure, config_entry, office, "model")
    home = await _open_group(configure, config_entry, "model")

    assert configure.suggested_values(form) == {}
    assert form.get("errors") == _marks(
        "heating_time", "heating_time_range_lower", "heating_time_range_upper"
    )
    assert other.get("errors") == {}
    assert home.get("errors") == {}


async def test_mark_of_a_zone_stays_until_its_group_is_saved(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """Another group or a refused submit does not approve; an unchanged one does."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.write(
        config_entry, ValueEdit("heating_time", 25.0), zone_id=zone_id
    )
    await _damage_and_reload(
        hass, config_entry, hass_storage, "heating_time", zone_id=zone_id
    )
    registry = config_entry.runtime_data.parameters
    marks = _marks(
        "heating_time", "heating_time_range_lower", "heating_time_range_upper"
    )
    comfort = await _open_zone(configure, config_entry, zone_id, "comfort")
    _assert_saved(await _submit_fields(configure, comfort, {}))
    form = await _open_zone(configure, config_entry, zone_id, "model")

    refused = await _submit_fields(configure, form, {"cooling_time": 91.0})

    _assert_refused(
        refused,
        marks | {"cooling_time": "value_out_of_range_zone"},
        _zone_texts("model", "Bathroom")
        | {
            "value_out_of_range_zone_limit": "90",
            "value_out_of_range_zone_zone": "Bathroom",
        },
    )
    assert [(item.key, item.zone_id) for item in registry.skipped] == [
        ("heating_time", zone_id)
    ]

    _assert_saved(await _submit_fields(configure, refused, {"cooling_time": None}))

    assert registry.skipped == ()
    reopened = await _open_zone(configure, config_entry, zone_id, "model")
    assert reopened.get("errors") == {}


@pytest.mark.parametrize("group", list(DEFAULT_FORMS))
async def test_zone_damaged_as_a_whole_is_marked_until_any_group_is_saved(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
    group: str,
) -> None:
    """No parameter is named, so every field of the zone has the mark."""
    bathroom = await _add_zone(configure, config_entry)
    office = await configure.add_zone(config_entry, "Office")
    for zone_id in (bathroom, office):
        await configure.write(
            config_entry, ValueEdit("tolerance", 0.7), zone_id=zone_id
        )
    await _damage_zone_and_reload(hass, config_entry, hass_storage, bathroom)
    registry = config_entry.runtime_data.parameters
    home = await _open_group(configure, config_entry, group)
    other = await _open_zone(configure, config_entry, office, group)

    form = await _open_zone(configure, config_entry, bathroom, group)

    assert form.get("errors") == _marks(*ZONE_FIELDS[group])
    assert configure.suggested_values(form) == {}
    assert home.get("errors") == {}
    assert other.get("errors") == {}

    _assert_saved(await _submit_fields(configure, form, {}))

    assert registry.skipped == ()
    for any_group in DEFAULT_FORMS:
        reopened = await _open_zone(configure, config_entry, bathroom, any_group)
        assert reopened.get("errors") == {}, any_group
    assert registry.state.value("tolerance", office) == 0.7


# --- A removed zone (rule N6) ---------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        # The registry itself takes such a submit for any zone.
        pytest.param({}, id="nothing changed"),
        pytest.param({"tolerance": 0.7}, id="a changed value"),
    ],
)
async def test_zone_removed_at_the_open_form_stores_nothing(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    changes: dict[str, float],
) -> None:
    """The flow says the zone is gone instead of reporting a save."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.add_zone(config_entry, "Office")
    form = await _open_zone(configure, config_entry, zone_id, "comfort")
    assert hass.config_entries.async_remove_subentry(config_entry, zone_id)
    await hass.async_block_till_done()

    _assert_aborted(await _submit_fields(configure, form, changes), "zone_removed")

    state = config_entry.runtime_data.parameters.state
    assert state.zones == {}
    assert state.version == 0


async def test_zone_removed_after_the_list_was_shown_has_no_menu(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The list still offers it."""
    zone_id = await _add_zone(configure, config_entry)
    await configure.add_zone(config_entry, "Office")
    listed = await configure.open_step(config_entry.entry_id, "zone")
    assert hass.config_entries.async_remove_subentry(config_entry, zone_id)
    await hass.async_block_till_done()

    _assert_aborted(
        await configure.submit(listed, {"zone_id": zone_id}), "zone_removed"
    )


async def test_zone_removed_at_its_menu_has_no_form(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The zone is checked at every step."""
    zone_id = await _add_zone(configure, config_entry)
    menu = await _choose_zone(configure, config_entry, zone_id)
    assert hass.config_entries.async_remove_subentry(config_entry, zone_id)
    await hass.async_block_till_done()

    _assert_aborted(await configure.choose(menu, "zone_comfort"), "zone_removed")


async def test_new_zone_of_the_name_of_a_removed_one_starts_empty(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The values belonged to the removed zone, not to its name."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, "comfort")
    _assert_saved(await _submit_fields(configure, form, {"offset_upper": 1.2}))
    assert hass.config_entries.async_remove_subentry(config_entry, zone_id)
    await hass.async_block_till_done()
    new_id = await configure.add_zone(config_entry, "Bathroom")

    reopened = await _open_zone(configure, config_entry, new_id, "comfort")

    assert configure.suggested_values(reopened) == {}
    assert config_entry.runtime_data.parameters.state.zones == {}


# --- An entry that is not loaded, in the forms of a zone (rule N11) -------------------


async def test_entry_unloaded_at_the_first_menu_lists_no_zones(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The entry is checked again at each step."""
    await _add_zone(configure, config_entry)
    menu = await configure.start(config_entry.entry_id)
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    _assert_aborted_as_not_loaded(await configure.choose(menu, "zone"))


async def test_entry_unloaded_at_the_list_of_zones_opens_no_menu(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """The chosen zone has no registry to read."""
    zone_id = await _add_zone(configure, config_entry)
    listed = await configure.open_step(config_entry.entry_id, "zone")
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    _assert_aborted_as_not_loaded(await configure.submit(listed, {"zone_id": zone_id}))


async def test_entry_unloaded_at_the_menu_of_a_zone_opens_no_form(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
) -> None:
    """A group of an unloaded entry has no values to show."""
    zone_id = await _add_zone(configure, config_entry)
    menu = await _choose_zone(configure, config_entry, zone_id)
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    _assert_aborted_as_not_loaded(await configure.choose(menu, "zone_comfort"))


async def test_entry_unloaded_at_the_open_form_of_a_zone_stores_nothing(
    hass: HomeAssistant,
    configure: Configure,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """Nothing is saved, and the message says so."""
    zone_id = await _add_zone(configure, config_entry)
    form = await _open_zone(configure, config_entry, zone_id, "comfort")
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    result = await _submit_fields(configure, form, {"tolerance": 0.7})

    _assert_aborted_as_not_loaded(result)
    assert _stored_file(hass_storage)["zones"] == {}
