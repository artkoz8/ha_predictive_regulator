"""Repair issues of the items the model leaves out (rule N2), through Home Assistant.

The configuration changes the way it does in HA: subentries are added, changed and
removed, the entity registry changes and the entry is reloaded.
"""

import json
import re
from datetime import timedelta
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, TypedDict, cast

import pytest
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntryState,
    ConfigSubentry,
    SubentryFlowContext,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.predictive_regulator.const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_NAME,
    CONF_OPEN_STATE,
    CONF_SETPOINT,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    DOMAIN,
    ISSUE_UNSUPPORTED_HA_VERSION,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.parameters import PARAMETERS

if TYPE_CHECKING:
    from collections.abc import Coroutine

    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant
    from homeassistant.data_entry_flow import FlowResultType

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from tests.conftest import AddEntry

TRANSLATIONS = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / DOMAIN
    / "translations"
    / "en.json"
)

# The interval of the cycle of an entry with no own parameters.
CYCLE = timedelta(minutes=PARAMETERS["cycle_interval"].default)

# The key and the placeholders of the issue of an item, by the id of the issue.
type Issues = dict[str, tuple[str, dict[str, str]]]


class FlowOutcome(TypedDict, total=False):
    """Fields of a flow result the tests read, typed without Any."""

    type: FlowResultType
    flow_id: str
    reason: str
    errors: dict[str, str] | None


def _item(
    subentry_id: str, subentry_type: str, title: str, data: dict[str, object]
) -> ConfigSubentry:
    # A typed variable: built in the call, the proxy would be inferred with Any.
    stored: MappingProxyType[str, object] = MappingProxyType(data)
    return ConfigSubentry(
        data=stored,
        subentry_id=subentry_id,
        subentry_type=subentry_type,
        title=title,
        unique_id=None,
    )


def _circuit(subentry_id: str, title: str) -> ConfigSubentry:
    return _item(subentry_id, SUBENTRY_CIRCUIT, title, {})


def _zone(subentry_id: str, title: str, circuit_id: str) -> ConfigSubentry:
    return _item(subentry_id, SUBENTRY_ZONE, title, {CONF_CIRCUIT_ID: circuit_id})


def _switch(subentry_id: str, title: str, entity_id: str) -> ConfigSubentry:
    data: dict[str, object] = {
        CONF_KIND: "valve_switch",
        CONF_ENTITY_ID: entity_id,
        CONF_OPEN_STATE: "off",
    }
    return _item(subentry_id, SUBENTRY_DEVICE, title, data)


def _sensor(subentry_id: str, title: str, kind: str, entity_id: str) -> ConfigSubentry:
    data: dict[str, object] = {CONF_KIND: kind, CONF_ENTITY_ID: entity_id}
    return _item(subentry_id, SUBENTRY_DEVICE, title, data)


def _room(
    subentry_id: str, title: str, zone_id: str, *device_ids: str
) -> ConfigSubentry:
    data: dict[str, object] = {CONF_ZONE_ID: zone_id, CONF_DEVICE_IDS: [*device_ids]}
    return _item(subentry_id, SUBENTRY_ROOM, title, data)


def _coupling(subentry_id: str, title: str, zone_a: str, zone_b: str) -> ConfigSubentry:
    data: dict[str, object] = {CONF_ZONE_A: zone_a, CONF_ZONE_B: zone_b}
    return _item(subentry_id, SUBENTRY_COUPLING, title, data)


def _register(
    hass: HomeAssistant, entity_id: str, device_class: str | None = None
) -> None:
    domain, object_id = entity_id.split(".")
    registered = er.async_get(hass).async_get_or_create(
        domain,
        "test",
        object_id,
        suggested_object_id=object_id,
        original_device_class=device_class,
    )
    assert registered.entity_id == entity_id


def _installation(hass: HomeAssistant) -> list[ConfigSubentry]:
    """Register the entities and return a consistent installation that uses them.

    Two circuits, three zones, two rooms of the zone "Day" that share a switch, one
    room of "Night" and the couplings Day-Night and Night-Hall.
    """
    _register(hass, "switch.valve")
    _register(hass, "switch.night")
    _register(hass, "sensor.air", "temperature")
    _register(hass, "sensor.damp", "humidity")
    return [
        _circuit("c1", "Ground floor"),
        _circuit("c2", "Upper floor"),
        _zone("z1", "Day", "c1"),
        _zone("z2", "Night", "c2"),
        _zone("z3", "Hall", "c2"),
        _switch("w1", "Valve", "switch.valve"),
        _switch("w2", "Night valve", "switch.night"),
        _sensor("t1", "Air", "temperature_sensor", "sensor.air"),
        _sensor("h1", "Damp", "humidity_sensor", "sensor.damp"),
        _room("r1", "Living", "z1", "w1", "t1"),
        _room("r2", "Kitchen", "z1", "w1", "h1"),
        _room("r3", "Bedroom", "z2", "w2"),
        _coupling("p1", "Day - Night", "z1", "z2"),
        _coupling("p2", "Night - Hall", "z2", "z3"),
    ]


async def _setup(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    items: list[ConfigSubentry],
) -> None:
    for item in items:
        assert hass.config_entries.async_add_subentry(entry, item)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _add(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, item: ConfigSubentry
) -> None:
    assert hass.config_entries.async_add_subentry(entry, item)
    await hass.async_block_till_done()


async def _remove(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, *subentry_ids: str
) -> None:
    for subentry_id in subentry_ids:
        assert hass.config_entries.async_remove_subentry(entry, subentry_id)
    await hass.async_block_till_done()


async def _reload(hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry) -> None:
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


def _issue_texts() -> dict[str, dict[str, str]]:
    translations = cast(
        "dict[str, object]", json.loads(TRANSLATIONS.read_text(encoding="utf-8"))
    )
    return cast("dict[str, dict[str, str]]", translations["issues"])


def _assert_text_is_complete(key: str, placeholders: dict[str, str]) -> None:
    """The text of the key gets a value, which says something, for every field."""
    texts = _issue_texts()
    assert key in texts
    for part in ("title", "description"):
        fields = cast("list[str]", re.findall(r"\{(\w+)\}", texts[key][part]))
        for field in fields:
            assert field in placeholders, f"{key}.{part} misses {field}"
            assert placeholders[field].strip(), f"{key}.{part} has an empty {field}"


def _issues(hass: HomeAssistant) -> Issues:
    """Return the issues of the domain other than the one about the HA version."""
    found: Issues = {}
    for (domain, issue_id), issue in ir.async_get(hass).issues.items():
        if domain != DOMAIN or issue_id == ISSUE_UNSUPPORTED_HA_VERSION:
            continue
        assert issue.active is True
        assert issue.is_fixable is False
        assert issue.is_persistent is False
        assert issue.severity is ir.IssueSeverity.WARNING
        key = issue.translation_key
        placeholders = issue.translation_placeholders
        assert key is not None
        assert placeholders is not None
        _assert_text_is_complete(key, placeholders)
        found[issue_id] = (key, placeholders)
    return found


def _named(name: str, kind: str, **values: str) -> dict[str, str]:
    """Return the placeholders of the issue of an item with one reference."""
    return {"name": name, "kind": kind, "count": "1", **values}


# --- A consistent configuration ---------------------------------------------------


async def test_consistent_installation_has_no_issue_and_no_entity(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Every item is in the model, nothing is reported and nothing is created."""
    await _setup(hass, config_entry, _installation(hass))
    freezer.tick(CYCLE + timedelta(seconds=1))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()

    model = config_entry.runtime_data.model
    assert model.exclusions == ()
    assert (len(model.circuits), len(model.zones), len(model.devices)) == (2, 3, 4)
    assert (len(model.rooms), len(model.couplings)) == (3, 2)
    assert config_entry.runtime_data.cycle_count == 1
    assert [key for key in ir.async_get(hass).issues if key[0] == DOMAIN] == []
    registry = er.async_get(hass)
    assert er.async_entries_for_config_entry(registry, config_entry.entry_id) == []
    assert [
        item.entity_id for item in registry.entities.values() if item.platform == DOMAIN
    ] == []
    assert hass.states.async_entity_ids() == []


# --- Removed items ----------------------------------------------------------------


async def test_removed_circuit_is_reported_for_everything_that_stood_on_it(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The zone, its rooms and its coupling go; the other circuit is untouched."""
    await _setup(hass, config_entry, _installation(hass))

    await _remove(hass, config_entry, "c1")

    assert _issues(hass) == {
        "item_z1": ("missing_circuit", _named("Day", "zone")),
        "item_r1": ("missing_zone", _named("Living", "room", missing="Day")),
        "item_r2": ("missing_zone", _named("Kitchen", "room", missing="Day")),
        "item_p1": ("missing_zone", _named("Day - Night", "coupling", missing="Day")),
    }
    model = config_entry.runtime_data.model
    assert [zone.subentry_id for zone in model.zones] == ["z2", "z3"]
    assert [room.subentry_id for room in model.rooms] == ["r3"]
    assert [pair.subentry_id for pair in model.couplings] == ["p2"]


async def test_removed_zone_is_reported_without_a_name(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A removed zone has no name left; the issues name the items that used it."""
    await _setup(hass, config_entry, _installation(hass))

    await _remove(hass, config_entry, "z1")

    assert _issues(hass) == {
        "item_r1": ("missing_zone_removed", _named("Living", "room")),
        "item_r2": ("missing_zone_removed", _named("Kitchen", "room")),
        "item_p1": ("missing_zone_removed", _named("Day - Night", "coupling")),
    }


async def test_coupling_of_a_removed_and_a_left_out_zone_is_reported_as_removed(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The removed zone is what the coupling itself has to be changed for."""
    await _setup(hass, config_entry, _installation(hass))

    await _remove(hass, config_entry, "c1", "z2")

    assert _issues(hass)["item_p1"] == (
        "missing_zone_removed",
        {"name": "Day - Night", "kind": "coupling", "count": "2", "missing": "Day"},
    )


async def test_removed_device_is_reported_for_each_room_that_used_it(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Both rooms stay without it; their zone knows that it lost a switch."""
    await _setup(hass, config_entry, _installation(hass))

    await _remove(hass, config_entry, "w1")

    assert _issues(hass) == {
        "item_r1": ("missing_device_removed", _named("Living", "room")),
        "item_r2": ("missing_device_removed", _named("Kitchen", "room")),
    }
    model = config_entry.runtime_data.model
    assert [room.device_ids for room in model.rooms] == [("t1",), ("h1",), ("w2",)]
    day = model.zones[0]
    assert day.controlled is False
    assert day.excluded_device_ids == ("w1",)
    assert model.zones[1].excluded_device_ids == ()


async def test_every_removed_device_of_a_room_is_counted(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Two removed devices are two, in the one issue of the room."""
    await _setup(hass, config_entry, _installation(hass))

    await _remove(hass, config_entry, "w1", "t1")

    assert _issues(hass)["item_r1"] == (
        "missing_device_removed",
        {"name": "Living", "kind": "room", "count": "2"},
    )


# --- Entities of the registry -----------------------------------------------------


async def test_removed_entity_is_reported_until_it_is_back(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The device names the entity, the room names the device; a reload clears."""
    await _setup(hass, config_entry, _installation(hass))

    er.async_get(hass).async_remove("sensor.air")
    await _reload(hass, config_entry)

    assert _issues(hass) == {
        "item_t1": ("missing_entity", _named("Air", "device", missing="sensor.air")),
        "item_r1": ("missing_device", _named("Living", "room", missing="Air")),
    }

    _register(hass, "sensor.air", "temperature")
    await _reload(hass, config_entry)

    assert _issues(hass) == {}
    assert config_entry.runtime_data.model.exclusions == ()


async def test_changed_entity_id_is_reported_with_the_old_one(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The stored entity_id is the one the administrator has to be told."""
    await _setup(hass, config_entry, _installation(hass))

    er.async_get(hass).async_update_entity(
        "switch.valve", new_entity_id="switch.renamed"
    )
    await _reload(hass, config_entry)

    old_id = _named("Valve", "device", missing="switch.valve")
    assert _issues(hass) == {
        "item_w1": ("missing_entity", old_id),
        "item_r1": ("missing_device", _named("Living", "room", missing="Valve")),
        "item_r2": ("missing_device", _named("Kitchen", "room", missing="Valve")),
    }


async def test_disabled_entity_is_reported_until_it_is_enabled(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A disabled entity has its own text; enabling it clears after a reload."""
    await _setup(hass, config_entry, _installation(hass))
    registry = er.async_get(hass)

    registry.async_update_entity(
        "sensor.damp", disabled_by=er.RegistryEntryDisabler.USER
    )
    await _reload(hass, config_entry)

    assert _issues(hass)["item_h1"] == (
        "entity_disabled",
        _named("Damp", "device", missing="sensor.damp"),
    )

    registry.async_update_entity("sensor.damp", disabled_by=None)
    await _reload(hass, config_entry)

    assert _issues(hass) == {}


async def test_entity_that_no_longer_fits_is_reported(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A device class changed by the user takes the entity out of its kind."""
    await _setup(hass, config_entry, _installation(hass))

    er.async_get(hass).async_update_entity("sensor.air", device_class="humidity")
    await _reload(hass, config_entry)

    assert _issues(hass)["item_t1"] == (
        "entity_mismatch",
        _named("Air", "device", missing="sensor.air"),
    )


async def test_room_that_lost_devices_for_different_reasons_is_told_of_all(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """One issue covers a removed device and one that is left out."""
    await _setup(hass, config_entry, _installation(hass))

    er.async_get(hass).async_remove("sensor.air")
    await _remove(hass, config_entry, "w1")

    assert _issues(hass)["item_r1"] == (
        "several_devices",
        {"name": "Living", "kind": "room", "count": "2", "missing": "Air"},
    )


# --- Items stored without the forms -----------------------------------------------


@pytest.mark.parametrize(
    ("item", "issue_id", "expected"),
    [
        (
            _switch("x", "Copy", "switch.valve"),
            "item_x",
            (
                "duplicate_entity",
                _named("Copy", "device", missing="switch.valve", holder="Valve"),
            ),
        ),
        (
            _room("x", "Study", "z2", "w1"),
            "item_x",
            (
                "switch_in_other_zone",
                _named("Study", "room", missing="Valve", holder="Living, Kitchen"),
            ),
        ),
        (
            _room("x", "Study", "z1", "t1"),
            "item_x",
            (
                "sensor_in_other_room",
                _named("Study", "room", missing="Air", holder="Living"),
            ),
        ),
        (
            _room("x", "Study", "z2", "w1", "t1"),
            "item_x",
            (
                "several_devices",
                {
                    "name": "Study",
                    "kind": "room",
                    "count": "2",
                    "missing": "Valve (Living, Kitchen), Air (Living)",
                    "holder": "Living, Kitchen",
                },
            ),
        ),
        (
            _coupling("x", "Day - Day", "z1", "z1"),
            "item_x",
            ("same_zone", _named("Day - Day", "coupling", missing="Day")),
        ),
        # The setup titles the duplicate by its zones, so both have the same title.
        (
            _coupling("x", "Night - Day", "z2", "z1"),
            "item_x",
            (
                "duplicate_coupling",
                _named("Day - Night", "coupling", holder="Day - Night"),
            ),
        ),
        (
            _item("x", SUBENTRY_ZONE, "Broken", {}),
            "item_x",
            ("invalid_data", {"name": "Broken", "kind": "zone"}),
        ),
    ],
)
async def test_conflict_or_damage_is_reported_with_what_it_is_about(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    item: ConfigSubentry,
    issue_id: str,
    expected: tuple[str, dict[str, str]],
) -> None:
    """Only the added item is reported, with the item it collides with."""
    await _setup(hass, config_entry, _installation(hass))

    await _add(hass, config_entry, item)

    assert _issues(hass) == {issue_id: expected}


async def test_item_without_a_name_leaves_no_gap_in_the_texts(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The rename dialog of HA accepts an empty name, which the forms refuse."""
    await _setup(hass, config_entry, _installation(hass))
    for subentry_id, title in (("z1", ""), ("r1", " ")):
        hass.config_entries.async_update_subentry(
            config_entry, config_entry.subentries[subentry_id], title=title
        )

    await _add(hass, config_entry, _room("x", "Study", "z2", "w1"))
    issues = _issues(hass)
    assert issues["item_x"][1]["holder"] == "no name, Kitchen"

    await _remove(hass, config_entry, "x", "c1")
    issues = _issues(hass)
    assert issues["item_z1"][1]["name"] == "no name"
    assert issues["item_r1"][1]["name"] == "no name"
    assert issues["item_r2"][1]["missing"] == "no name"


async def test_invalid_settings_are_reported_until_they_are_stored_again(
    hass: HomeAssistant, add_entry: AddEntry
) -> None:
    """The settings have an issue of their own, which names no item."""
    entry = add_entry({CONF_SETPOINT: 99.0})
    await _setup(hass, entry, [])

    assert _issues(hass) == {"item_settings": ("invalid_settings", {})}

    options: dict[str, object] = {CONF_SETPOINT: 21.0}
    assert hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()

    assert _issues(hass) == {}


# --- Titles of couplings (rule N11) -----------------------------------------------


@pytest.mark.parametrize(
    ("coupling", "title"),
    [
        # Stored in the other order than the pair: the title follows the pair.
        (_coupling("x", "Old - Name", "z3", "z1"), "Day - Hall"),
        (_coupling("x", "Old - Name", "z2", "z1"), "Day - Night"),
        # No coupling of two stored zones: the title stays.
        (_coupling("x", "Mine", "z1", "z1"), "Mine"),
        (_coupling("x", "Mine", "z1", "gone"), "Mine"),
        (_item("x", SUBENTRY_COUPLING, "Mine", {}), "Mine"),
        (
            _item(
                "x",
                SUBENTRY_COUPLING,
                "Mine",
                {CONF_ZONE_A: ["z1"], CONF_ZONE_B: "z2"},
            ),
            "Mine",
        ),
    ],
)
async def test_first_start_titles_a_coupling_of_two_stored_zones(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    setups: list[str],
    coupling: ConfigSubentry,
    title: str,
) -> None:
    """A title stored out of date is corrected within the one setup of the entry."""
    await _setup(hass, config_entry, [*_installation(hass), coupling])

    assert config_entry.state is ConfigEntryState.LOADED
    assert len(setups) == 1
    assert config_entry.subentries["x"].title == title


async def test_start_with_current_titles_writes_nothing(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A reload leaves the entry as it is."""
    await _setup(hass, config_entry, _installation(hass))
    modified_at = config_entry.modified_at

    await _reload(hass, config_entry)

    assert config_entry.modified_at == modified_at


async def test_renaming_a_zone_renames_the_coupling_in_its_issue(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    setups: list[str],
) -> None:
    """Also a zone without a circuit, which the model leaves out, gives its name."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "c1")
    setups.clear()

    zone = config_entry.subentries["z1"]
    assert hass.config_entries.async_update_subentry(config_entry, zone, title="Attic")
    await hass.async_block_till_done()

    assert len(setups) == 1
    assert config_entry.subentries["p1"].title == "Attic - Night"
    assert _issues(hass)["item_p1"] == (
        "missing_zone",
        _named("Attic - Night", "coupling", missing="Attic"),
    )


async def test_coupling_of_a_removed_zone_keeps_its_title(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The last known names tell which coupling it was."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "z1")

    zone = config_entry.subentries["z2"]
    assert hass.config_entries.async_update_subentry(config_entry, zone, title="Loft")
    await hass.async_block_till_done()

    assert config_entry.subentries["p1"].title == "Day - Night"
    assert config_entry.subentries["p2"].title == "Loft - Hall"
    assert _issues(hass)["item_p1"][1]["name"] == "Day - Night"


async def test_title_given_to_a_coupling_by_hand_is_replaced(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    setups: list[str],
) -> None:
    """A coupling has no name of its own."""
    await _setup(hass, config_entry, _installation(hass))
    setups.clear()

    pair = config_entry.subentries["p1"]
    assert hass.config_entries.async_update_subentry(config_entry, pair, title="Mine")
    await hass.async_block_till_done()

    assert len(setups) == 1
    assert config_entry.subentries["p1"].title == "Day - Night"


async def test_zone_with_an_empty_name_gives_an_empty_part_of_the_title(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The rename dialog of HA accepts an empty name; the title is stripped."""
    await _setup(hass, config_entry, _installation(hass))

    zone = config_entry.subentries["z2"]
    assert hass.config_entries.async_update_subentry(config_entry, zone, title="")
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.subentries["p1"].title == "Day -"
    assert config_entry.subentries["p2"].title == "- Hall"


# --- The way back -----------------------------------------------------------------


async def test_partial_repair_keeps_the_other_issues(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Each issue goes with its own cause."""
    await _setup(hass, config_entry, _installation(hass))
    er.async_get(hass).async_remove("sensor.damp")
    await _remove(hass, config_entry, "w1")
    assert sorted(_issues(hass)) == ["item_h1", "item_r1", "item_r2"]

    _register(hass, "sensor.damp", "humidity")
    await _reload(hass, config_entry)

    assert _issues(hass) == {
        "item_r1": ("missing_device_removed", _named("Living", "room")),
        "item_r2": ("missing_device_removed", _named("Kitchen", "room")),
    }


@pytest.mark.parametrize(
    ("removed", "user_input"),
    [
        # The room of a removed zone moves to another one.
        ("z1", {CONF_NAME: "Living", CONF_ZONE_ID: "z3", CONF_DEVICE_IDS: ["t1"]}),
        # The change form offers only the devices that are left.
        ("w1", {CONF_NAME: "Living", CONF_ZONE_ID: "z1", CONF_DEVICE_IDS: ["t1"]}),
    ],
)
async def test_saving_the_room_as_the_text_says_clears_its_issue(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    removed: str,
    user_input: dict[str, object],
) -> None:
    """Reconfigure with the offered values repairs the room."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, removed)
    assert "item_r1" in _issues(hass)

    flows = hass.config_entries.subentries
    context = SubentryFlowContext(source=SOURCE_RECONFIGURE, subentry_id="r1")
    form = await cast(
        "Coroutine[object, object, FlowOutcome]",
        flows.async_init((config_entry.entry_id, SUBENTRY_ROOM), context=context),
    )
    assert "flow_id" in form
    result = await cast(
        "Coroutine[object, object, FlowOutcome]",
        flows.async_configure(form["flow_id"], user_input),
    )
    await hass.async_block_till_done()

    assert "reason" in result
    assert result["reason"] == "reconfigure_successful"
    assert "item_r1" not in _issues(hass)
    assert "item_r2" in _issues(hass)


@pytest.mark.parametrize(
    ("damaged", "user_input"),
    [
        (
            _item("z1", SUBENTRY_ZONE, "Day", {}),
            {CONF_NAME: "Day", CONF_CIRCUIT_ID: "c1"},
        ),
        # The state that means open is missing.
        (
            _item(
                "w1",
                SUBENTRY_DEVICE,
                "Valve",
                {CONF_KIND: "valve_switch", CONF_ENTITY_ID: "switch.valve"},
            ),
            {
                CONF_NAME: "Valve",
                CONF_ENTITY_ID: "switch.valve",
                CONF_OPEN_STATE: "off",
            },
        ),
    ],
)
async def test_damaged_item_is_repaired_without_deleting_it(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    damaged: ConfigSubentry,
    user_input: dict[str, object],
) -> None:
    """Reconfigure, which the text asks for, keeps the references to the item."""
    items = [
        damaged if item.subentry_id == damaged.subentry_id else item
        for item in _installation(hass)
    ]
    await _setup(hass, config_entry, items)
    key, _ = _issues(hass)[f"item_{damaged.subentry_id}"]
    assert key == "invalid_data"
    assert "Select Reconfigure on it" in _issue_texts()[key]["description"]

    flows = hass.config_entries.subentries
    context = SubentryFlowContext(
        source=SOURCE_RECONFIGURE, subentry_id=damaged.subentry_id
    )
    form = await cast(
        "Coroutine[object, object, FlowOutcome]",
        flows.async_init(
            (config_entry.entry_id, damaged.subentry_type), context=context
        ),
    )
    assert "flow_id" in form
    await cast(
        "Coroutine[object, object, FlowOutcome]",
        flows.async_configure(form["flow_id"], user_input),
    )
    await hass.async_block_till_done()

    assert _issues(hass) == {}


async def test_removing_the_reported_item_removes_its_issue(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The items that stood on it are then reported as standing on nothing."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "c1")
    assert "item_z1" in _issues(hass)

    await _remove(hass, config_entry, "z1")

    assert _issues(hass) == {
        "item_r1": ("missing_zone_removed", _named("Living", "room")),
        "item_r2": ("missing_zone_removed", _named("Kitchen", "room")),
        "item_p1": ("missing_zone_removed", _named("Day - Night", "coupling")),
    }


async def test_reloads_keep_one_issue_per_item(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A reload reports the same things once."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "c1")
    first = _issues(hass)

    await _reload(hass, config_entry)
    await _reload(hass, config_entry)

    assert _issues(hass) == first
    assert sorted(first) == ["item_p1", "item_r1", "item_r2", "item_z1"]


def _create_foreign_issues(hass: HomeAssistant) -> None:
    """Add an issue of the HA version and one of another integration."""
    for domain, issue_id in (
        (DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION),
        ("other", "item_z1"),
    ):
        ir.async_create_issue(
            hass,
            domain,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=ISSUE_UNSUPPORTED_HA_VERSION,
        )


def _all_issue_ids(hass: HomeAssistant) -> list[tuple[str, str]]:
    return sorted(ir.async_get(hass).issues)


FOREIGN_ISSUES = [("other", "item_z1"), (DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION)]


async def test_unload_removes_the_issues_of_items_only(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Neither a reload nor the unload touches any other issue."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "c1")
    _create_foreign_issues(hass)

    await _reload(hass, config_entry)

    assert set(FOREIGN_ISSUES) <= set(_all_issue_ids(hass))
    assert len(_all_issue_ids(hass)) == 6

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert _all_issue_ids(hass) == FOREIGN_ISSUES


async def test_removing_the_entry_removes_the_issues_of_items(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Nothing is left to report about an integration that is gone."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "c1")
    assert len(_issues(hass)) == 4

    await cast(
        "Coroutine[object, object, object]",
        hass.config_entries.async_remove(config_entry.entry_id),
    )
    await hass.async_block_till_done()

    assert _all_issue_ids(hass) == []


async def test_setup_drops_the_issue_saved_before_a_restart(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """HA keeps issues over a restart without unloading; a repaired item loses its."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        "item_r1",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="missing_zone_removed",
        translation_placeholders={"name": "Living"},
    )

    await _setup(hass, config_entry, _installation(hass))

    assert _all_issue_ids(hass) == []


async def test_ignored_issue_is_shown_again_after_a_reload(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The unload deletes the issue, and the choice to ignore it goes with it."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "w1")
    ir.async_ignore_issue(hass, DOMAIN, "item_r1", True)
    ignored = ir.async_get(hass).async_get_issue(DOMAIN, "item_r1")
    assert ignored is not None
    assert ignored.dismissed_version is not None

    await _reload(hass, config_entry)

    again = ir.async_get(hass).async_get_issue(DOMAIN, "item_r1")
    assert again is not None
    assert again.dismissed_version is None
