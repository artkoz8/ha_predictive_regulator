"""Building the installation model without Home Assistant: regulator settings."""

import json
from typing import cast

import pytest

from custom_components.predictive_regulator.const import (
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_SETPOINT,
)
from custom_components.predictive_regulator.installation import (
    RegistryEntity,
    SubentryRecord,
    build_model,
    is_on_step,
)
from custom_components.predictive_regulator.models import (
    SETTINGS_ITEM_ID,
    Exclusion,
    ExclusionReason,
    InstallationModel,
    ItemKind,
    RegulatorSettings,
)

DEFAULTS = RegulatorSettings(setpoint=23.5, offset_lower=-1.0, offset_upper=1.0)
INVALID_SETTINGS = Exclusion(
    item_id=SETTINGS_ITEM_ID,
    kind=ItemKind.SETTINGS,
    reason=ExclusionReason.INVALID_SETTINGS,
)


def _build(options: dict[str, object]) -> InstallationModel:
    subentries: list[SubentryRecord] = []
    registry_view: dict[str, RegistryEntity] = {}
    return build_model(subentries, options, registry_view)


def _options(setpoint: object, lower: object, upper: object) -> dict[str, object]:
    return {CONF_SETPOINT: setpoint, CONF_OFFSET_LOWER: lower, CONF_OFFSET_UPPER: upper}


def test_entry_without_options_gets_defaults() -> None:
    """An entry stored before the settings existed takes 23.5, -1.0 and +1.0."""
    assert _build({}) == InstallationModel(settings=DEFAULTS)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({CONF_SETPOINT: 21.0}, RegulatorSettings(21.0, -1.0, 1.0)),
        ({CONF_OFFSET_LOWER: -0.5}, RegulatorSettings(23.5, -0.5, 1.0)),
        ({CONF_OFFSET_UPPER: 1.5}, RegulatorSettings(23.5, -1.0, 1.5)),
    ],
)
def test_missing_key_takes_its_own_default(
    options: dict[str, object], expected: RegulatorSettings
) -> None:
    """Each missing key takes its default; the stored one is kept, nothing excluded."""
    assert _build(options) == InstallationModel(settings=expected)


@pytest.mark.parametrize(
    ("setpoint", "lower", "upper", "expected"),
    [
        # Bounds of the setpoint range are inside it.
        (18.0, -1.0, 1.0, RegulatorSettings(18.0, -1.0, 1.0)),
        (26.0, -1.0, 1.0, RegulatorSettings(26.0, -1.0, 1.0)),
        # 23.3 % 0.1 is not 0, so a remainder check would refuse it.
        (23.3, -1.0, 1.0, RegulatorSettings(23.3, -1.0, 1.0)),
        # 18.1 + 0.1 == 18.200000000000003: times 10 it is not a whole number, so an
        # exact check would refuse it. It is stored rounded to the step.
        (18.1 + 0.1, -1.0, 1.0, RegulatorSettings(18.2, -1.0, 1.0)),
        # Both bounds 0 switch the comfort correction off.
        (23.5, 0.0, 0.0, RegulatorSettings(23.5, 0.0, 0.0)),
        # 0.1 + 0.2 == 0.30000000000000004.
        (23.5, -1.0, 0.1 + 0.2, RegulatorSettings(23.5, -1.0, 0.3)),
        # Asymmetric bounds stay as stored, not as one absolute value.
        (23.5, -0.5, 1.5, RegulatorSettings(23.5, -0.5, 1.5)),
        (23.5, -1.5, 1.5, RegulatorSettings(23.5, -1.5, 1.5)),
        # A whole number, as a hand-edited file may hold, is a valid temperature.
        (20, -1, 1, RegulatorSettings(20.0, -1.0, 1.0)),
    ],
)
def test_valid_settings_are_read(
    setpoint: float, lower: float, upper: float, expected: RegulatorSettings
) -> None:
    """Values in range and on the 0.1 step make the settings, with no exclusion."""
    model = _build(_options(setpoint, lower, upper))

    assert model == InstallationModel(settings=expected)


@pytest.mark.parametrize(
    ("setpoint", "lower", "upper"),
    [
        # Out of range, just past each bound.
        (17.9, -1.0, 1.0),
        (26.1, -1.0, 1.0),
        (23.5, -1.6, 1.0),
        (23.5, 0.1, 1.0),
        (23.5, -1.0, -0.1),
        (23.5, -1.0, 1.6),
        # Off the 0.1 step.
        (23.25, -1.0, 1.0),
        (23.5, -0.55, 1.0),
        (23.5, -1.0, 0.05),
        # Wrong type: a bool is an int in Python, text is not a number.
        (True, -1.0, 1.0),
        (23.5, False, 1.0),
        ("23.5", -1.0, 1.0),
        (None, -1.0, 1.0),
        ([23.5], -1.0, 1.0),
        ({"value": 23.5}, -1.0, 1.0),
        # Damaged numbers.
        (float("nan"), -1.0, 1.0),
        (float("inf"), -1.0, 1.0),
        (23.5, float("-inf"), 1.0),
        # A whole number too large for a float.
        (10**400, -1.0, 1.0),
    ],
)
def test_invalid_stored_value_gives_defaults_and_exclusion(
    setpoint: object, lower: object, upper: object
) -> None:
    """Any invalid value replaces all settings by the defaults, without raising."""
    model = _build(_options(setpoint, lower, upper))

    assert model == InstallationModel(settings=DEFAULTS, exclusions=(INVALID_SETTINGS,))


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        # Finite, but the number of steps in it is not.
        1e308,
        pytest.param(10**400, id="whole number too large for a float"),
    ],
)
def test_value_without_a_number_of_steps_is_off_the_step(value: float) -> None:
    """The step check answers for any number instead of raising."""
    assert is_on_step(value) is False


def test_one_invalid_value_drops_the_valid_ones_too() -> None:
    """The settings are left out as a whole: no valid value is kept beside defaults."""
    model = _build(_options(21.0, -0.5, 1.6))

    assert model.settings == DEFAULTS
    assert model.exclusions == (INVALID_SETTINGS,)


def test_options_read_back_from_json_build_the_same_model() -> None:
    """Options stored as JSON by Home Assistant give the same settings read back."""
    text = json.dumps(_options(18.1 + 0.1, -0.5, 1.5))
    stored = cast("dict[str, object]", json.loads(text))

    assert _build(stored) == InstallationModel(
        settings=RegulatorSettings(18.2, -0.5, 1.5)
    )
