"""Distribution layout, version consistency and the type checking setup."""

import ast
import importlib.metadata
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import cast

import pytest
from annotatedyaml import parse_yaml
from awesomeversion import AwesomeVersion, AwesomeVersionStrategy
from homeassistant import const as ha_const

from custom_components.predictive_regulator import is_supported_ha_version
from custom_components.predictive_regulator.const import (
    ABORT_ALREADY_CONFIGURED,
    ABORT_NO_CIRCUITS,
    ABORT_NO_ZONES,
    ABORT_NOT_ENOUGH_ZONES,
    ABORT_UNKNOWN_KIND,
    ABORT_ZONE_REMOVED,
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_FLOOR_SOURCES,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    CONF_OUTDOOR_SOURCES,
    CONF_SETPOINT,
    CONF_SOLAR_SOURCES,
    CONF_WATER_SOURCES,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    DOMAIN,
    ERROR_DUPLICATE_NAME,
    ERROR_ENTRY_NOT_LOADED,
    ERROR_NAME_REQUIRED,
    ERROR_OPEN_STATE_REQUIRED,
    ERROR_SENSOR_ON_SOURCE_LIST,
    ISSUE_LOW_BATTERY,
    ISSUE_REMOVED_SUFFIX,
    ISSUE_SEVERAL_DEVICES,
    ISSUE_SILENT_SENSOR,
    ISSUE_UNSUPPORTED_HA_VERSION,
    MIN_HA_VERSION,
    OPTIONS_ERRORS,
    PARAMETER_ISSUES,
    SENSOR_ISSUES,
    SERVICE_ERRORS,
    SERVICE_SET_SETPOINT,
    SETPOINT_LIMITS,
    SETTING_STEP,
    SETUP_ERRORS,
    SOURCE_LIST_ERRORS,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_TYPES,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.installation import DEVICE_ENTITIES
from custom_components.predictive_regulator.models import (
    DeviceKind,
    ExclusionReason,
    OpenState,
)
from custom_components.predictive_regulator.parameters import (
    PARAMETERS,
    ParameterGroup,
    ParameterUnit,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
INTEGRATION_DIR = REPO_ROOT / "custom_components" / DOMAIN
REPO_URL = "https://github.com/artkoz8/ha_predictive_regulator"
HA_IMAGE = "ghcr.io/home-assistant/raspberrypi4-64-homeassistant"
HASSFEST_IMAGE = "ghcr.io/home-assistant/hassfest"
HA_TEST_IMAGE = "termostat/ha-test"
# Modules whose own errors mypy may skip: HA and its test package, not this repo.
THIRD_PARTY_MYPY_MODULES = frozenset({"homeassistant.*", "pytest_homeassistant.*"})
MYPY_ANY_FLAGS = (
    "strict",
    "disallow_any_explicit",
    "disallow_any_expr",
    "disallow_any_unimported",
    "disallow_any_decorated",
)


def _load_json(path: Path) -> dict[str, object]:
    data = cast("dict[str, object]", json.loads(path.read_text(encoding="utf-8")))
    assert isinstance(data, dict)
    return data


def _load_pyproject() -> dict[str, object]:
    path = REPO_ROOT / "pyproject.toml"
    return cast("dict[str, object]", tomllib.loads(path.read_text(encoding="utf-8")))


def _table(parent: dict[str, object], key: str) -> dict[str, object]:
    assert key in parent
    value = parent[key]
    assert isinstance(value, dict)
    return cast("dict[str, object]", value)


# --- Versions (rule N6) ---------------------------------------------------------


def test_test_package_matches_ha_of_image() -> None:
    """pytest-homeassistant is built for exactly the HA installed in the image."""
    assert importlib.metadata.version("pytest-homeassistant") == ha_const.__version__


def test_pyproject_pins_test_package_to_ha_of_image() -> None:
    """Every test-group pin is exact and equals the version installed in the image."""
    groups = _table(_load_pyproject(), "dependency-groups")
    assert "test" in groups
    assert groups["test"] == [
        f"pytest-homeassistant=={ha_const.__version__}",
        f"ruff=={importlib.metadata.version('ruff')}",
        f"mypy=={importlib.metadata.version('mypy')}",
    ]


def _compose_services() -> dict[str, object]:
    text = (REPO_ROOT / "docker-compose.yaml").read_text(encoding="utf-8")
    compose = cast("dict[str, object]", parse_yaml(text))
    assert isinstance(compose, dict)
    return _table(compose, "services")


@pytest.mark.parametrize(
    ("service", "repository"),
    [
        ("ha-test", HA_TEST_IMAGE),
        ("hassfest", HASSFEST_IMAGE),
        ("ha-dev", HA_IMAGE),
    ],
)
def test_compose_image_tag_matches_ha_of_image(service: str, repository: str) -> None:
    """Every compose service of the integration uses the HA version of the tests."""
    image = _table(_compose_services(), service)["image"]
    assert image == f"{repository}:{ha_const.__version__}"


def test_compose_test_image_is_built_on_ha_of_image() -> None:
    """The ha-test image is built from the HA image of the same version."""
    build = _table(_table(_compose_services(), "ha-test"), "build")
    dockerfile = build["dockerfile_inline"]
    assert isinstance(dockerfile, str)
    assert dockerfile.splitlines()[0] == f"FROM {HA_IMAGE}:{ha_const.__version__}"


def test_hacs_minimum_equals_code_minimum() -> None:
    """hacs.json and the check in code require the same minimum HA version."""
    hacs = _load_json(REPO_ROOT / "hacs.json")
    assert list(hacs) == ["name", "homeassistant"]
    assert hacs["name"] == "Predictive Regulator"
    assert hacs["homeassistant"] == MIN_HA_VERSION
    assert MIN_HA_VERSION == "2026.12.0"


def test_ha_of_image_meets_minimum() -> None:
    """The HA the tests run on is new enough for the integration."""
    assert is_supported_ha_version(ha_const.__version__, MIN_HA_VERSION) is True


# --- Distribution layout (rule N7) ----------------------------------------------


def test_manifest() -> None:
    """Keys in the order hassfest requires, no requirements, a valid version."""
    manifest = _load_json(INTEGRATION_DIR / "manifest.json")
    assert list(manifest) == [
        "domain",
        "name",
        "codeowners",
        "config_flow",
        "dependencies",
        "documentation",
        "integration_type",
        "iot_class",
        "issue_tracker",
        "requirements",
        "single_config_entry",
        "version",
    ]
    assert manifest["domain"] == DOMAIN
    assert manifest["name"] == "Predictive Regulator"
    assert manifest["codeowners"] == []
    assert manifest["config_flow"] is True
    assert manifest["dependencies"] == []
    assert manifest["documentation"] == REPO_URL
    assert manifest["integration_type"] == "service"
    assert manifest["iot_class"] == "calculated"
    assert manifest["issue_tracker"] == f"{REPO_URL}/issues"
    assert manifest["requirements"] == []
    assert manifest["single_config_entry"] is True
    raw_version = manifest["version"]
    assert raw_version == "0.1.0"
    assert isinstance(raw_version, str)
    version = AwesomeVersion(raw_version)
    assert version.valid is True
    assert version.strategy is AwesomeVersionStrategy.SEMVER


def test_translations_have_required_keys() -> None:
    """Texts for the flows, the single-entry abort and the version issue exist."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    config = _table(translations, "config")
    step = _table(_table(config, "step"), "user")
    assert "title" in step
    assert "description" in step
    abort = _table(config, "abort")
    assert "single_instance_allowed" in abort
    issue = _table(_table(translations, "issues"), ISSUE_UNSUPPORTED_HA_VERSION)
    assert "title" in issue
    assert "description" in issue
    description = issue["description"]
    assert isinstance(description, str)
    assert "{required_version}" in description
    assert "{current_version}" in description

    _assert_options_texts(translations)
    _assert_subentry_texts(translations)
    _assert_item_issue_texts(translations)

    # The action: a name and a description, also of its field, and every error.
    action = _table(_table(translations, "services"), SERVICE_SET_SETPOINT)
    field = _table(_table(action, "fields"), CONF_SETPOINT)
    for texts in (action, field):
        assert isinstance(texts["name"], str)
        assert texts["name"]
        assert isinstance(texts["description"], str)
        assert texts["description"]
    exceptions = _table(translations, "exceptions")
    assert set(exceptions) == set(SERVICE_ERRORS) | set(SETUP_ERRORS)
    for key in (*SERVICE_ERRORS, *SETUP_ERRORS):
        message = _table(exceptions, key)["message"]
        assert isinstance(message, str)
        assert message


def _assert_texts(table: dict[str, object], keys: set[str]) -> None:
    """The table holds a non-empty text for exactly these keys."""
    assert set(table) == keys
    assert all(isinstance(text, str) and text for text in table.values())


def _assert_options_texts(translations: dict[str, object]) -> None:
    """Every menu, every field of every parameter, every error and abort has a text."""
    options = _table(translations, "options")
    steps = _table(options, "step")
    groups = [f"home_{group.value}" for group in ParameterGroup]
    # A group whose parameters are all of the home only has no form in a zone.
    of_zones = {item.group for item in PARAMETERS.values() if not item.home_only}
    zone_groups = [f"zone_{group.value}" for group in of_zones]
    assert ParameterGroup.INPUT_SOURCES not in of_zones
    assert set(steps) == {
        "init",
        "setpoint",
        "home",
        "zone",
        "zone_groups",
        "sources",
        *groups,
        *zone_groups,
    }
    for step_id in steps:
        assert _table(steps, step_id)["title"]
    _assert_texts(
        _table(_table(steps, "init"), "menu_options"),
        {"setpoint", "home", "zone", "sources"},
    )
    sources = _table(steps, "sources")
    _assert_texts(_table(sources, "data"), {CONF_OUTDOOR_SOURCES, CONF_SOLAR_SOURCES})
    _assert_texts(
        _table(sources, "data_description"),
        {CONF_OUTDOOR_SOURCES, CONF_SOLAR_SOURCES},
    )
    _assert_texts(_table(_table(steps, "home"), "menu_options"), set(groups))
    _assert_texts(
        _table(_table(steps, "zone_groups"), "menu_options"), set(zone_groups)
    )
    _assert_texts(_table(_table(steps, "zone"), "data"), {CONF_ZONE_ID})
    setpoint = _table(steps, "setpoint")
    _assert_texts(_table(setpoint, "data"), {CONF_SETPOINT})
    _assert_texts(_table(setpoint, "data_description"), {CONF_SETPOINT})

    # A parameter added to the catalog fails here until it has its texts.
    for group in ParameterGroup:
        for place in ("home", "zone") if group in of_zones else ("home",):
            fields: set[str] = set()
            for key, definition in PARAMETERS.items():
                if definition.group is not group:
                    continue
                if place == "zone" and definition.home_only:
                    continue
                fields.add(key)
                if definition.learning is not None:
                    fields |= {f"{key}_range_lower", f"{key}_range_upper"}
            step = _table(steps, f"{place}_{group.value}")
            _assert_texts(_table(step, "data"), fields)
            _assert_texts(_table(step, "data_description"), fields)

    _assert_texts(_table(options, "error"), set(OPTIONS_ERRORS))
    _assert_texts(
        _table(options, "abort"),
        {ERROR_ENTRY_NOT_LOADED, ABORT_NO_ZONES, ABORT_ZONE_REMOVED},
    )


@pytest.mark.parametrize("key", list(PARAMETERS))
def test_text_below_a_field_names_the_limits_and_the_step_of_the_catalog(
    key: str,
) -> None:
    """The errors send the administrator there."""
    definition = PARAMETERS[key]
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    steps = _table(_table(translations, "options"), "step")
    texts = _table(_table(steps, f"home_{definition.group.value}"), "data_description")
    text = texts[key]
    assert isinstance(text, str)
    unit = {
        ParameterUnit.CELSIUS_PER_POINT: " °C per point",
        # Named by the sentence before, and a share has none.
        ParameterUnit.PER_HOUR: "",
        ParameterUnit.FRACTION: "",
    }.get(definition.unit, f" {definition.unit.value}")

    allowed = definition.allowed
    assert text.endswith(
        f" From {allowed.lower:g} to {allowed.upper:g}{unit}, "
        f"in steps of {definition.step:g}."
    )


def _placeholders(text: object) -> set[str]:
    """Return the names a text asks the flow for."""
    assert isinstance(text, str)
    return {part.split("}")[0] for part in text.split("{")[1:]}


@pytest.mark.parametrize(
    "key", [key for key, item in PARAMETERS.items() if not item.home_only]
)
def test_text_below_a_field_of_a_zone_names_the_value_of_the_home(key: str) -> None:
    """An empty field shows nothing else; the limits stay named as in the home."""
    definition = PARAMETERS[key]
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    steps = _table(_table(translations, "options"), "step")
    home = _table(steps, f"home_{definition.group.value}")
    zone = _table(steps, f"zone_{definition.group.value}")
    fields = [key]
    if definition.learning is not None:
        fields += [f"{key}_range_lower", f"{key}_range_upper"]

    assert _placeholders(zone["description"]) == {"zone_name"}
    for field in fields:
        text = _table(zone, "data_description")[field]
        assert _placeholders(text) == {f"{field}_home"}
        assert isinstance(text, str)
        assert _table(zone, "data")[field] == _table(home, "data")[field]
        home_text = _table(home, "data_description")[field]
        assert isinstance(home_text, str)
        # The same sentences as in the home, with the value of the home between.
        before, value, after = text.partition(" Value of the home: ")
        assert value
        assert home_text.startswith(before)
        assert home_text.endswith(after[after.index(". ") + 1 :])


@pytest.mark.parametrize("key", OPTIONS_ERRORS)
def test_error_text_names_only_what_the_flow_gives(key: str) -> None:
    """The panel shows no text for an error that names a placeholder it did not get."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    text = _table(_table(translations, "options"), "error")[key]
    assert isinstance(text, str)
    named = _placeholders(text)
    plain = (
        "not_on_step",
        "invalid_stored_value",
        "invalid_stored_zone_value",
        "refused_too",
        "not_a_number",
        "out_of_bounds",
        "incomplete_range",
        *SOURCE_LIST_ERRORS,
    )

    if key == "setpoint_not_below_safety_limit":
        assert named == {"limit"}
    elif key == "setpoint_not_below_zone_safety_limit":
        assert named == {"limit", "zone"}
    elif key in plain:
        assert named == set()
    else:
        expected = {f"{key}_limit"}
        if key.startswith("moved_"):
            expected.add(f"{key}_moved")
        if key.endswith("_zone"):
            expected.add(f"{key}_zone")
        assert named == expected


def test_only_the_menu_of_a_zone_has_a_description_and_it_names_the_zone() -> None:
    """The flow gives that menu the name of the zone and the other ones nothing."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    steps = _table(_table(translations, "options"), "step")

    assert _placeholders(_table(steps, "zone_groups")["description"]) == {"zone_name"}
    for step_id in ("init", "home"):
        assert "description" not in _table(steps, step_id)


def test_only_the_issue_of_the_home_says_that_the_value_is_not_tuned() -> None:
    """A value a zone takes from the home moves when the home learns."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    issues = _table(translations, "issues")
    sentence = "The regulator does not tune it until the value lies in the range."

    assert sentence in str(_table(issues, "out_of_range")["description"])
    assert sentence not in str(_table(issues, "out_of_range_zone")["description"])


@pytest.mark.parametrize("end", ["lower", "upper", "lowest", "highest"])
@pytest.mark.parametrize(
    ("suffix", "place"),
    [("", "of the home"), ("_zone", 'of the zone "{zone}"')],
    ids=["home", "zone"],
)
def test_issue_of_a_bound_tells_the_value_without_claiming_a_move(
    end: str, suffix: str, place: str
) -> None:
    """The regulator can report a value it has left where it was."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    issue = _table(_table(translations, "issues"), f"reached_{end}{suffix}")
    start = f'"{{parameter}}" {place}, tuned by the regulator, is {{value}}'

    assert str(issue["description"]).startswith(start)


def test_issue_of_a_replaced_file_tells_what_happened_to_the_values() -> None:
    """The home can have a value of its own again, such as a moved offset."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    issue = _table(_table(translations, "issues"), "rebuilt_registry")

    assert "went back to its default value" in str(issue["description"])


SOURCE_LISTS = (
    CONF_FLOOR_SOURCES,
    CONF_WATER_SOURCES,
    CONF_OUTDOOR_SOURCES,
    CONF_SOLAR_SOURCES,
)


@pytest.mark.parametrize("suffix", ["", ISSUE_REMOVED_SUFFIX], ids=["named", "removed"])
@pytest.mark.parametrize("source_list", SOURCE_LISTS)
def test_issue_of_a_source_list_does_not_claim_that_a_source_is_left(
    source_list: str, suffix: str
) -> None:
    """The list can be left with none: its only sensor is out, or it is damaged."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    issue = _table(_table(translations, "issues"), f"{source_list}{suffix}")

    sentence = "The regulator uses only the sources that are left, if any."
    assert sentence in str(issue["description"])


@pytest.mark.parametrize("source_list", SOURCE_LISTS)
def test_issue_of_a_skipped_sensor_advises_a_step_that_helps(source_list: str) -> None:
    """Saving the list as it is changes nothing for a sensor with a disabled entity."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    issue = _table(_table(translations, "issues"), source_list)

    sentence = (
        "Fix the repair issue of each sensor that has one of its own, or take the "
        "sensor off the list."
    )
    assert sentence in str(issue["description"])


@pytest.mark.parametrize(
    ("key", "fields"),
    [(ISSUE_SILENT_SENSOR, {"name", "limit"}), (ISSUE_LOW_BATTERY, {"name"})],
)
def test_issue_of_a_sensor_names_it_and_the_limit_but_no_battery_level(
    key: str, fields: set[str]
) -> None:
    """After a restart there can be no level to show."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    issue = _table(_table(translations, "issues"), key)

    text = f"{issue['title']} {issue['description']}"
    used = cast("list[str]", re.findall(r"\{(\w+)\}", text))
    assert set(used) == fields


def test_issue_of_a_silent_sensor_claims_no_time_of_the_silence() -> None:
    """A longer limit would make a claimed time untrue while the issue goes on."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    issue = _table(_table(translations, "issues"), ISSUE_SILENT_SENSOR)
    description = str(issue["description"])

    assert "gives no valid reading" in description
    assert "The silence limit is now {limit}." in description
    assert "for longer than" not in description


def test_refusal_of_a_listed_sensor_in_a_room_says_why() -> None:
    """A room with such a sensor cannot be saved, not even renamed."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    room = _table(_table(translations, "config_subentries"), SUBENTRY_ROOM)
    text = str(_table(room, "error")[ERROR_SENSOR_ON_SOURCE_LIST])

    assert "is on a list of sources" in text
    assert "A sensor has one role: take it off that list first" in text


def test_texts_of_an_entity_that_does_not_fit_name_the_class_of_every_sensor() -> None:
    """The administrator learns which entity to choose, such as one in W/m²."""
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    key = ExclusionReason.ENTITY_MISMATCH.value
    device = _table(_table(translations, "config_subentries"), SUBENTRY_DEVICE)
    error = str(_table(device, "error")[key])
    issue = str(_table(_table(translations, "issues"), key)["description"])

    classes = [
        requirement.device_class
        for requirement in DEVICE_ENTITIES.values()
        if requirement.device_class is not None
    ]
    assert len(classes) == len(DeviceKind) - 1
    for device_class in classes:
        assert device_class in error.partition("device class")[2]
        assert f"device class {device_class}" in issue


def _assert_item_issue_texts(translations: dict[str, object]) -> None:
    """Every exclusion reason has an issue, also where an item has no name.

    A source list has its own issue, whatever the reasons of its entries.
    """
    issues = _table(translations, "issues")
    list_only = {
        ExclusionReason.SENSOR_IN_ROOM,
        ExclusionReason.SENSOR_OF_OTHER_QUANTITY,
    }
    expected = {reason.value for reason in ExclusionReason if reason not in list_only}
    expected |= set(SOURCE_LISTS)
    expected |= {f"{key}{ISSUE_REMOVED_SUFFIX}" for key in SOURCE_LISTS}
    expected |= {
        f"{reason.value}{ISSUE_REMOVED_SUFFIX}"
        for reason in (ExclusionReason.MISSING_ZONE, ExclusionReason.MISSING_DEVICE)
    }
    expected |= {ISSUE_SEVERAL_DEVICES, ISSUE_UNSUPPORTED_HA_VERSION}
    expected |= set(PARAMETER_ISSUES)
    expected |= set(SENSOR_ISSUES)
    assert set(issues) == expected
    for key in issues:
        _assert_texts(_table(issues, key), {"title", "description"})


def _assert_subentry_texts(translations: dict[str, object]) -> None:
    """Every item type has names, step titles, field labels, errors and aborts."""
    name_errors = {ERROR_NAME_REQUIRED, ERROR_DUPLICATE_NAME}
    device_fields = {CONF_NAME, CONF_ENTITY_ID, CONF_OPEN_STATE}
    circuit_fields = {CONF_NAME, CONF_WATER_SOURCES}
    zone_fields = {CONF_NAME, CONF_CIRCUIT_ID, CONF_FLOOR_SOURCES}
    list_errors = set(SOURCE_LIST_ERRORS)
    # Per type: the fields of each step, the form errors and the abort reasons.
    expected: dict[str, tuple[dict[str, set[str]], set[str], set[str]]] = {
        SUBENTRY_CIRCUIT: (
            {"user": circuit_fields, "reconfigure": circuit_fields},
            name_errors | list_errors,
            set(),
        ),
        SUBENTRY_ZONE: (
            {"user": zone_fields, "reconfigure": zone_fields},
            name_errors | list_errors | {ExclusionReason.MISSING_CIRCUIT.value},
            {ABORT_NO_CIRCUITS},
        ),
        SUBENTRY_DEVICE: (
            {
                "user": {CONF_KIND},
                "entity": device_fields,
                "reconfigure": device_fields,
            },
            name_errors
            | {
                ERROR_OPEN_STATE_REQUIRED,
                ExclusionReason.MISSING_ENTITY.value,
                ExclusionReason.ENTITY_DISABLED.value,
                ExclusionReason.ENTITY_MISMATCH.value,
                ExclusionReason.DUPLICATE_ENTITY.value,
            },
            {ABORT_UNKNOWN_KIND},
        ),
        SUBENTRY_ROOM: (
            {
                "user": {CONF_NAME, CONF_ZONE_ID, CONF_DEVICE_IDS},
                "reconfigure": {CONF_NAME, CONF_ZONE_ID, CONF_DEVICE_IDS},
            },
            name_errors
            | {
                ExclusionReason.MISSING_ZONE.value,
                ExclusionReason.MISSING_DEVICE.value,
                ExclusionReason.SWITCH_IN_OTHER_ZONE.value,
                ExclusionReason.SENSOR_IN_OTHER_ROOM.value,
                ExclusionReason.SOLAR_SENSOR_IN_ROOM.value,
                ERROR_SENSOR_ON_SOURCE_LIST,
            },
            {ABORT_NO_ZONES},
        ),
        SUBENTRY_COUPLING: (
            {
                "user": {CONF_ZONE_A, CONF_ZONE_B},
                "reconfigure": {CONF_ZONE_A, CONF_ZONE_B},
            },
            {
                ExclusionReason.MISSING_ZONE.value,
                ExclusionReason.SAME_ZONE.value,
                ExclusionReason.DUPLICATE_COUPLING.value,
            },
            {ABORT_NOT_ENOUGH_ZONES, ABORT_ALREADY_CONFIGURED},
        ),
    }
    assert set(expected) == set(SUBENTRY_TYPES)

    subentries = _table(translations, "config_subentries")
    assert set(subentries) == set(SUBENTRY_TYPES)
    for subentry_type, (steps, errors, aborts) in expected.items():
        texts = _table(subentries, subentry_type)
        assert isinstance(texts["entry_type"], str)
        assert texts["entry_type"]
        _assert_texts(_table(texts, "initiate_flow"), {"user", "reconfigure"})
        step_texts = _table(texts, "step")
        assert set(step_texts) == set(steps)
        for step_id, fields in steps.items():
            step = _table(step_texts, step_id)
            assert step["title"]
            _assert_texts(_table(step, "data"), fields)
        _assert_texts(_table(texts, "error"), errors)
        _assert_texts(_table(texts, "abort"), aborts | {"reconfigure_successful"})

    selectors = _table(translations, "selector")
    for key, values in (
        ("device_kind", {kind.value for kind in DeviceKind}),
        ("open_state", {state.value for state in OpenState}),
    ):
        _assert_texts(_table(_table(selectors, key), "options"), values)


@pytest.mark.parametrize("step_id", ["entity", "reconfigure"])
def test_entity_field_of_a_device_says_to_choose_a_sensor_that_measures(
    step_id: str,
) -> None:
    """A value Home Assistant computes would be taken as a measurement.

    The step is shared with the valve switch, so the text says it is about a sensor.
    """
    translations = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    steps = _table(
        _table(_table(translations, "config_subentries"), SUBENTRY_DEVICE), "step"
    )
    text = str(_table(_table(steps, step_id), "data_description")[CONF_ENTITY_ID])

    assert text.startswith("For a sensor: choose an entity that measures.")
    for computed in ("average", "template", "weather service"):
        assert computed in text
    assert "treated as a measurement" in text
    assert "safety lockout" in text


@pytest.mark.parametrize(
    ("path", "field"),
    [
        (("config_subentries", SUBENTRY_ZONE, "step", "user"), CONF_FLOOR_SOURCES),
        (
            ("config_subentries", SUBENTRY_ZONE, "step", "reconfigure"),
            CONF_FLOOR_SOURCES,
        ),
        (("config_subentries", SUBENTRY_CIRCUIT, "step", "user"), CONF_WATER_SOURCES),
        (
            ("config_subentries", SUBENTRY_CIRCUIT, "step", "reconfigure"),
            CONF_WATER_SOURCES,
        ),
        (("options", "step", "sources"), CONF_OUTDOOR_SOURCES),
        (("options", "step", "sources"), CONF_SOLAR_SOURCES),
    ],
)
def test_list_field_says_the_order_and_how_to_change_it(
    path: tuple[str, ...], field: str
) -> None:
    """The panel has no dragging, so the text says how to reorder."""
    table = _load_json(INTEGRATION_DIR / "translations" / "en.json")
    for key in path:
        table = _table(table, key)
    text = str(_table(table, "data_description")[field])

    assert "the most important first" in text
    assert "take a sensor off the list and choose it again" in text


def test_action_form_offers_the_setpoint_range() -> None:
    """The number field of the action in the UI has the range and step of the code."""
    text = (INTEGRATION_DIR / "services.yaml").read_text(encoding="utf-8")
    services = cast("dict[str, object]", parse_yaml(text))
    assert list(services) == [SERVICE_SET_SETPOINT]
    fields = _table(_table(services, SERVICE_SET_SETPOINT), "fields")
    assert list(fields) == [CONF_SETPOINT]
    field = _table(fields, CONF_SETPOINT)
    assert field["required"] is True
    number = _table(_table(field, "selector"), "number")
    assert number["min"] == SETPOINT_LIMITS.minimum
    assert number["max"] == SETPOINT_LIMITS.maximum
    assert number["step"] == SETTING_STEP


def test_brand_icon_is_256_png() -> None:
    """The brand icon is a 256x256 PNG."""
    header = (INTEGRATION_DIR / "brand" / "icon.png").read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    assert header[12:16] == b"IHDR"
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    assert (width, height) == (256, 256)


# --- Source rules (rules N5, N9) ------------------------------------------------


def _python_files() -> list[Path]:
    files = sorted(
        [
            *(REPO_ROOT / "custom_components").rglob("*.py"),
            *(REPO_ROOT / "tests").rglob("*.py"),
        ]
    )
    assert INTEGRATION_DIR / "__init__.py" in files
    assert Path(__file__).resolve() in files
    return files


def test_integration_does_not_use_hass_data() -> None:
    """State lives in entry.runtime_data, never in hass.data."""
    sources = sorted(INTEGRATION_DIR.rglob("*.py"))
    assert INTEGRATION_DIR / "__init__.py" in sources
    needle = "hass" + ".data"
    assert [p.name for p in sources if needle in p.read_text(encoding="utf-8")] == []


def test_cast_is_used_only_in_boundary_module() -> None:
    """Values carrying Any from HA are narrowed in schema.py and nowhere else."""
    sources = sorted(INTEGRATION_DIR.rglob("*.py"))
    assert INTEGRATION_DIR / "schema.py" in sources
    pattern = re.compile(r"\bcast\b")
    users = [p.name for p in sources if pattern.search(p.read_text(encoding="utf-8"))]
    assert users == ["schema.py"]


def _imported_modules(module: str) -> set[str]:
    """Return what a module of the integration imports; local ones start with a dot."""
    path = INTEGRATION_DIR / f"{module}.py"
    imported: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                assert node.module is not None
                imported.add(node.module)
            elif node.module is None:
                # from . import name
                imported |= {f".{alias.name}" for alias in node.names}
            else:
                imported.add(f".{node.module}")
    return imported


@pytest.mark.parametrize("module", ["parameters", "registry", "inputs"])
def test_registry_rules_do_not_import_ha(module: str) -> None:
    """The catalog, the registry rules and the input rules run without hass.

    Also through what they import. Read from the sources: importing the package
    itself would import HA.
    """
    seen: set[str] = set()
    pending = [module]
    foreign: set[str] = set()
    while pending:
        current = pending.pop()
        seen.add(current)
        for name in _imported_modules(current):
            if name.startswith("."):
                if name[1:] not in seen:
                    pending.append(name[1:])
            else:
                foreign.add(name.split(".")[0])

    assert "const" in seen
    assert "__init__" not in seen
    assert "schema" not in seen
    assert foreign & {"homeassistant", "custom_components"} == set()


def test_integration_uses_no_deprecated_names_of_ha() -> None:
    """Home Assistant logs a warning when a module imports a name it will remove.

    It warns once per place in a process, so the modules are imported in a new one.
    """
    modules = sorted(
        "custom_components." + DOMAIN + ("" if p.stem == "__init__" else f".{p.stem}")
        for p in INTEGRATION_DIR.glob("*.py")
    )
    assert f"custom_components.{DOMAIN}.schema" in modules
    code = f"import logging; logging.basicConfig(); import {', '.join(modules)}"

    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "deprecated" not in result.stderr


@pytest.mark.parametrize("flag", MYPY_ANY_FLAGS)
def test_mypy_forbids_dynamic_types(flag: str) -> None:
    """mypy runs in strict mode with every Any check switched on."""
    mypy = _table(_table(_load_pyproject(), "tool"), "mypy")
    assert flag in mypy
    assert mypy[flag] is True


def _mypy_overrides() -> list[dict[str, object]]:
    mypy = _table(_table(_load_pyproject(), "tool"), "mypy")
    assert "overrides" in mypy
    raw = mypy["overrides"]
    assert isinstance(raw, list)
    overrides: list[dict[str, object]] = []
    for entry in cast("list[object]", raw):
        assert isinstance(entry, dict)
        overrides.append(cast("dict[str, object]", entry))
    return overrides


def _override_modules(override: dict[str, object]) -> frozenset[str]:
    assert "module" in override
    module = override["module"]
    raw = [module] if isinstance(module, str) else module
    assert isinstance(raw, list)
    modules = cast("list[object]", raw)
    names = [name for name in modules if isinstance(name, str)]
    assert len(names) == len(modules)
    return frozenset(names)


def _override_relaxations(override: dict[str, object]) -> list[str]:
    """Settings of an override that weaken the type checks of its modules."""
    relaxed = [flag for flag in MYPY_ANY_FLAGS if override.get(flag) is False]
    relaxed += [k for k in ("ignore_errors", "disable_error_code") if k in override]
    return relaxed


def test_mypy_overrides_keep_any_checks_for_own_code() -> None:
    """Overrides outside HA and its test package switch no check off."""
    offenders = {
        ", ".join(sorted(modules)): relaxed
        for override in _mypy_overrides()
        if not (modules := _override_modules(override)) <= THIRD_PARTY_MYPY_MODULES
        and (relaxed := _override_relaxations(override))
    }
    assert offenders == {}


def test_mypy_overrides_relax_only_third_party() -> None:
    """Checks are relaxed for exactly HA and its test package, nothing else."""
    relaxed_modules: set[str] = set()
    for override in _mypy_overrides():
        if _override_relaxations(override):
            relaxed_modules |= _override_modules(override)
    assert relaxed_modules == THIRD_PARTY_MYPY_MODULES


@pytest.mark.parametrize("rule", ["ANN", "PGH"])
def test_ruff_forbids_any_and_bare_ignores(rule: str) -> None:
    """ruff checks annotations (ANN401: no Any) and codes on type ignores (PGH)."""
    lint = _table(_table(_table(_load_pyproject(), "tool"), "ruff"), "lint")
    assert "select" in lint
    select = lint["select"]
    assert isinstance(select, list)
    assert rule in select


def test_type_ignores_are_documented_any_exceptions() -> None:
    """Every type ignore is an Any exception from the HA API, with its reason."""
    marker = "# type" + ": ignore"
    allowed = re.compile(re.escape(marker) + r"\[misc\]  # Any from HA API: \S.*$")
    offenders: list[str] = []
    for path in _python_files():
        for number, line in enumerate(path.read_text("utf-8").splitlines(), 1):
            if marker in line and not allowed.search(line):
                offenders.append(f"{path.relative_to(REPO_ROOT)}:{number}")
    assert offenders == []


# --- Pre-commit hook (rule N8) --------------------------------------------------

PRE_COMMIT_HOOK = REPO_ROOT / ".githooks" / "pre-commit"


def _hook_path_filter() -> re.Pattern[str]:
    """Return the pattern the hook uses to decide whether a commit is checked."""
    parts = PRE_COMMIT_HOOK.read_text("utf-8").split("grep -Eq '")
    assert len(parts) == 2
    pattern, closing_quote, _ = parts[1].partition("'")
    assert closing_quote == "'"
    return re.compile(pattern)


@pytest.mark.parametrize(
    ("path", "checked"),
    [
        ("custom_components/predictive_regulator/__init__.py", True),
        ("custom_components/predictive_regulator/manifest.json", True),
        ("tests/test_init.py", True),
        ("pyproject.toml", True),
        ("pyproject.toml.bak", False),
        ("docs/pyproject.toml", False),
        ("context/foundation/roadmap.md", False),
        ("docker-compose.yaml", False),
        ("tools/thermal_analysis/run.py", False),
    ],
)
def test_hook_filter_selects_integration_paths(path: str, checked: bool) -> None:
    """Only changes to the integration, its tests or pyproject.toml run the checks."""
    assert (_hook_path_filter().search(path) is not None) is checked


def test_hook_lists_staged_paths_without_rename_detection() -> None:
    """A file moved out of a checked directory still shows its old path."""
    lines = [
        line
        for line in PRE_COMMIT_HOOK.read_text("utf-8").splitlines()
        if "git diff" in line
    ]
    assert len(lines) == 1
    options = lines[0].split()
    for option in ("--cached", "--name-only", "--no-renames", "--diff-filter=ACMRD"):
        assert option in options
