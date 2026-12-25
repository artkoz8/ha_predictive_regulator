"""Repair issues of the integration, through Home Assistant.

The items the model leaves out (rule N2 of the installation) and the parameters of the
registry. The configuration changes the way it does in HA: subentries are added,
changed and removed, the entity registry changes and the entry is reloaded.

The parameter file is real, in a temporary config directory: the storage fixture of
Home Assistant keeps data in memory, so it cannot hold a damaged file.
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
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.predictive_regulator.const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_NAME,
    CONF_OFFSET_LOWER,
    CONF_OPEN_STATE,
    CONF_SETPOINT,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    DOMAIN,
    ENTRY_MINOR_VERSION,
    ISSUE_UNSUPPORTED_HA_VERSION,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.parameters import PARAMETERS
from custom_components.predictive_regulator.registry import RangeEdit, ValueEdit

if TYPE_CHECKING:
    from collections.abc import Coroutine

    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant
    from homeassistant.data_entry_flow import FlowResultType

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from tests.conftest import AddEntry, Configure

TRANSLATIONS = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / DOMAIN
    / "translations"
    / "en.json"
)

# The interval of the cycle of an entry with no own parameters.
CYCLE = timedelta(minutes=PARAMETERS["cycle_interval"].default)

# The key and the placeholders of an issue, by the id of the issue.
type Issues = dict[str, tuple[str, dict[str, str]]]


@pytest.fixture()
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Give each test its own, empty .storage directory."""
    return hass_tmp_config_dir


@pytest.fixture()
def hass_storage() -> dict[str, object]:
    """Leave the storage of Home Assistant unmocked."""
    return {}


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


async def test_unload_keeps_the_issues_of_sensors_and_no_other(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Those of the items and of the parameters go; a sensor stays silent."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "w1")
    await _learn(hass, config_entry, "heating_time", 100, 100)
    # The sensors of the installation have no state, so they pass the silence limit.
    for after in (CYCLE, timedelta(hours=2, minutes=5)):
        freezer.tick(after + timedelta(seconds=1))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
    silent = ["sensor_silent_h1_sensor.damp", "sensor_silent_t1_sensor.air"]
    others = ["item_r1", "item_r2", "parameter_reached_upper_heating_time_home"]
    assert sorted(_issues(hass)) == [*others, *silent]

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert sorted(_issues(hass)) == silent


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


# --- Entries of the source lists ---------------------------------------------------


def _listed(*device_ids: str) -> list[object]:
    """Return a source list of sensors in the stored form."""
    return [{"kind": "sensor", "device_id": item} for item in device_ids]


def _with_lists(hass: HomeAssistant) -> list[ConfigSubentry]:
    """Return the installation with a floor list on Day and a water list on c1."""
    _register(hass, "sensor.floor", "temperature")
    _register(hass, "sensor.pipe", "temperature")
    replaced: dict[str, ConfigSubentry] = {
        "c1": _item(
            "c1",
            SUBENTRY_CIRCUIT,
            "Ground floor",
            {"water_sources": _listed("t3")},
        ),
        "z1": _item(
            "z1",
            SUBENTRY_ZONE,
            "Day",
            {CONF_CIRCUIT_ID: "c1", "floor_sources": _listed("t2")},
        ),
    }
    return [
        *(replaced.get(item.subentry_id, item) for item in _installation(hass)),
        _sensor("t2", "Floor", "temperature_sensor", "sensor.floor"),
        _sensor("t3", "Pipe", "temperature_sensor", "sensor.pipe"),
    ]


async def _setup_lists(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Set the entry up with a list at each of the four places."""
    _register(hass, "sensor.outside", "temperature")
    _register(hass, "sensor.sun", "irradiance")
    options: dict[str, object] = {
        "outdoor_sources": _listed("t4"),
        "solar_sources": _listed("s1"),
    }
    assert hass.config_entries.async_update_entry(entry, options=options)
    items = [
        *_with_lists(hass),
        _sensor("t4", "Outside", "temperature_sensor", "sensor.outside"),
        _sensor("s1", "Sun", "solar_sensor", "sensor.sun"),
    ]
    await _setup(hass, entry, items)


async def test_removed_sensors_are_reported_at_every_list_that_had_them(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A removed sensor has no name left; the issue names the list."""
    await _setup_lists(hass, config_entry)
    assert _issues(hass) == {}

    await _remove(hass, config_entry, "t2", "t3", "t4", "s1")

    assert _issues(hass) == {
        "item_z1": ("floor_sources_removed", _named("Day", "zone")),
        "item_c1": ("water_sources_removed", _named("Ground floor", "circuit")),
        "item_outdoor_sources": ("outdoor_sources_removed", {"count": "1"}),
        "item_solar_sources": ("solar_sources_removed", {"count": "1"}),
    }


@pytest.mark.parametrize("fault", ["disabled", "removed entity", "other class"])
async def test_dead_entry_of_a_list_is_reported_by_name_until_taken_off(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    fault: str,
) -> None:
    """The list and the sensor are named; saving the list without it clears it."""
    await _setup(hass, config_entry, _with_lists(hass))
    registry = er.async_get(hass)
    if fault == "disabled":
        registry.async_update_entity(
            "sensor.floor", disabled_by=er.RegistryEntryDisabler.USER
        )
    elif fault == "removed entity":
        registry.async_remove("sensor.floor")
    else:
        registry.async_update_entity("sensor.floor", device_class="humidity")
    assert "item_z1" not in _issues(hass)

    await _reload(hass, config_entry)

    assert _issues(hass)["item_z1"] == (
        "floor_sources",
        _named("Day", "zone", missing="Floor"),
    )

    zone = config_entry.subentries["z1"]
    data: dict[str, object] = {CONF_CIRCUIT_ID: "c1"}
    assert hass.config_entries.async_update_subentry(config_entry, zone, data=data)
    await hass.async_block_till_done()

    assert "item_z1" not in _issues(hass)


async def test_dead_entries_of_the_lists_of_the_home_are_reported_by_name(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Each list of the home has an issue of its own that names its sensor."""
    await _setup_lists(hass, config_entry)
    registry = er.async_get(hass)
    for entity_id in ("sensor.outside", "sensor.sun"):
        registry.async_update_entity(
            entity_id, disabled_by=er.RegistryEntryDisabler.USER
        )

    await _reload(hass, config_entry)

    issues = _issues(hass)
    assert issues["item_outdoor_sources"] == (
        "outdoor_sources",
        {"count": "1", "missing": "Outside"},
    )
    assert issues["item_solar_sources"] == (
        "solar_sources",
        {"count": "1", "missing": "Sun"},
    )


async def test_sensor_of_a_room_on_a_list_is_reported_with_the_room(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A stored list the forms would refuse; the room keeps the sensor."""
    items = _with_lists(hass)
    await _setup(hass, config_entry, items)
    circuit = config_entry.subentries["c1"]
    data: dict[str, object] = {"water_sources": _listed("t1", "t3")}

    assert hass.config_entries.async_update_subentry(config_entry, circuit, data=data)
    await hass.async_block_till_done()

    assert _issues(hass) == {
        "item_c1": (
            "water_sources",
            _named("Ground floor", "circuit", missing="Air (Living)", holder="Living"),
        )
    }


async def test_unreadable_list_of_the_home_is_reported_until_stored_again(
    hass: HomeAssistant, add_entry: AddEntry
) -> None:
    """The lists of the home have issues of their own, apart from the setpoint."""
    entry = add_entry({CONF_SETPOINT: 99.0, "solar_sources": "damaged"})
    await _setup(hass, entry, [])

    assert _issues(hass) == {
        "item_settings": ("invalid_settings", {}),
        "item_solar_sources": ("solar_sources_removed", {}),
    }

    options: dict[str, object] = {CONF_SETPOINT: 21.0}
    assert hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()

    assert _issues(hass) == {}


async def test_solar_sensor_in_a_room_is_reported(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The room works without it and says why."""
    _register(hass, "sensor.sun", "irradiance")
    items = [
        *_installation(hass),
        _sensor("s1", "Sun", "solar_sensor", "sensor.sun"),
        _room("x", "Study", "z2", "s1"),
    ]

    await _setup(hass, config_entry, items)

    assert _issues(hass) == {
        "item_x": ("solar_sensor_in_room", _named("Study", "room", missing="Sun"))
    }


# --- Parameters: learned values on a bound of their range (N4) -----------------------

PARAMETERS_KEY = "predictive_regulator.parameters"
TIME = "2026-12-23T12:00:00+00:00"
# A stored position nothing can read.
DAMAGED: dict[str, object] = {"value": "warm"}


async def _setup_zones(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> None:
    """Set the entry up with the zones "Day" (z1) and "Night" (z2), all in order."""
    await _setup(
        hass,
        entry,
        [
            _circuit("c1", "Ground floor"),
            _zone("z1", "Day", "c1"),
            _zone("z2", "Night", "c1"),
        ],
    )


def _zone_ids(entry: PredictiveRegulatorConfigEntry) -> list[str]:
    return [
        item.subentry_id
        for item in entry.subentries.values()
        if item.subentry_type == SUBENTRY_ZONE
    ]


async def _learn(
    hass: HomeAssistant,
    entry: PredictiveRegulatorConfigEntry,
    key: str,
    *targets: float,
    zone_id: str | None = None,
) -> None:
    """Move the learned value toward each target in turn, one largest step at most."""
    for target in targets:
        rejection = await entry.runtime_data.parameters.async_change_learned(
            key,
            target,
            zone_id=zone_id,
            setpoint=23.5,
            zone_ids=_zone_ids(entry),
        )
        assert rejection is None, rejection
    await hass.async_block_till_done()


def _limit(
    parameter: str, group: str, value: str, lower: str, upper: str, **zone: str
) -> dict[str, str]:
    """Return the placeholders of an issue about a value and its range."""
    return {
        "parameter": parameter,
        "group": group,
        "value": value,
        "lower": lower,
        "upper": upper,
        **zone,
    }


async def test_learned_value_on_a_bound_is_reported_until_it_leaves_it(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The upper and the lower end each have their own text, one issue at a time."""
    await _setup_zones(hass, config_entry)
    # From 20 by one step of 5: not on a bound yet.
    await _learn(hass, config_entry, "heating_time", 100)
    assert _issues(hass) == {}

    await _learn(hass, config_entry, "heating_time", 100)

    assert _issues(hass) == {
        "parameter_reached_upper_heating_time_home": (
            "reached_upper",
            _limit("Heating time", "Model and AI", "30 min", "15 min", "30 min"),
        )
    }

    await _learn(hass, config_entry, "heating_time", 25)
    assert _issues(hass) == {}

    await _learn(hass, config_entry, "heating_time", 0, 0)
    assert _issues(hass) == {
        "parameter_reached_lower_heating_time_home": (
            "reached_lower",
            _limit("Heating time", "Model and AI", "15 min", "15 min", "30 min"),
        )
    }


async def test_bound_reached_by_a_sum_of_small_steps_is_reported(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """0.03 and three steps of 0.01 miss 0.06 in floating point."""
    await _setup_zones(hass, config_entry)

    await _learn(hass, config_entry, "humidity_weight", 1, 1, 1)

    assert _issues(hass) == {
        "parameter_reached_upper_humidity_weight_home": (
            "reached_upper",
            _limit(
                "Effect of humidity",
                "Comfort",
                "0.06 °C per point",
                "0 °C per point",
                "0.06 °C per point",
            ),
        )
    }


async def test_share_of_the_floor_on_a_bound_is_shown_without_a_unit(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A share has none, as below its field in the form."""
    await _setup_zones(hass, config_entry)

    await _learn(hass, config_entry, "floor_weight", *[1] * 7)

    assert _issues(hass) == {
        "parameter_reached_upper_floor_weight_home": (
            "reached_upper",
            _limit("Share of the floor", "Comfort", "0.5", "0", "0.5"),
        )
    }


@pytest.mark.parametrize(
    ("zone_id", "suffix", "place", "zone"),
    [
        pytest.param(None, "", "home", {}, id="home"),
        pytest.param("z1", "_zone", "z1", {"zone": "Day"}, id="zone"),
    ],
)
async def test_learned_value_on_an_outermost_limit_has_a_text_of_its_own(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
    zone_id: str | None,
    suffix: str,
    place: str,
    zone: dict[str, str],
) -> None:
    """No range passes such a limit, also one the administrator extended up to it."""
    await _setup_zones(hass, config_entry)
    # The default range of the veto threshold starts at its outermost limit.
    await _learn(hass, config_entry, "veto_threshold", 0.1, 0, zone_id=zone_id)
    extended = RangeEdit("humidity_weight", 0, 0.1)
    await configure.write(config_entry, extended, zone_id=zone_id)
    # From 0.03 by seven steps of 0.01 up to the limit.
    await _learn(hass, config_entry, "humidity_weight", *[1] * 7, zone_id=zone_id)

    lowest = _limit("Veto threshold", "Model and AI", "0 °C", "0 °C", "0.5 °C", **zone)
    highest = _limit(
        "Effect of humidity",
        "Comfort",
        "0.1 °C per point",
        "0 °C per point",
        "0.1 °C per point",
        **zone,
    )
    assert _issues(hass) == {
        f"parameter_reached_lowest{suffix}_veto_threshold_{place}": (
            f"reached_lowest{suffix}",
            lowest,
        ),
        f"parameter_reached_highest{suffix}_humidity_weight_{place}": (
            f"reached_highest{suffix}",
            highest,
        ),
    }


async def test_value_of_the_administrator_on_a_bound_is_not_reported(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """Only the regulator running into a bound is news to the administrator."""
    await _setup_zones(hass, config_entry)

    await configure.write(config_entry, ValueEdit("heating_time", 30))
    await configure.write(config_entry, ValueEdit("cooling_time", 30), zone_id="z1")

    assert _issues(hass) == {}


async def test_home_and_every_zone_on_a_bound_have_an_issue_each(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A removed zone takes its issue with it; a restart brings the others back."""
    await _setup_zones(hass, config_entry)
    await _learn(hass, config_entry, "heating_time", 100, 100)
    # Each zone starts from the 30 of the home.
    await _learn(hass, config_entry, "heating_time", 25, zone_id="z1")
    await _learn(hass, config_entry, "heating_time", 0, 0, zone_id="z1")
    await _learn(hass, config_entry, "cooling_time", 0, 0, 0, 0, 0, 0, zone_id="z2")

    home = (
        "reached_upper",
        _limit("Heating time", "Model and AI", "30 min", "15 min", "30 min"),
    )
    day = (
        "reached_lower_zone",
        _limit(
            "Heating time", "Model and AI", "15 min", "15 min", "30 min", zone="Day"
        ),
    )
    night = (
        "reached_lower_zone",
        _limit(
            "Cooling time", "Model and AI", "30 min", "30 min", "90 min", zone="Night"
        ),
    )
    expected = {
        "parameter_reached_upper_heating_time_home": home,
        "parameter_reached_lower_zone_heating_time_z1": day,
        "parameter_reached_lower_zone_cooling_time_z2": night,
    }
    assert _issues(hass) == expected

    await _reload(hass, config_entry)
    assert _issues(hass) == expected

    await _remove(hass, config_entry, "z2")
    assert _issues(hass) == {
        "parameter_reached_upper_heating_time_home": home,
        "parameter_reached_lower_zone_heating_time_z1": day,
    }


async def test_narrowed_range_that_moves_a_learned_value_reports_it(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """A second narrowing moves it again; a wider range ends the report."""
    await _setup_zones(hass, config_entry)
    await _learn(hass, config_entry, "heating_time", 25)
    assert _issues(hass) == {}
    issue_id = "parameter_reached_upper_heating_time_home"

    for upper in (22, 21):
        await configure.write(config_entry, RangeEdit("heating_time", 15, upper))
        bound = f"{upper} min"
        assert _issues(hass) == {
            issue_id: (
                "reached_upper",
                _limit("Heating time", "Model and AI", bound, "15 min", bound),
            )
        }

    await configure.write(config_entry, RangeEdit("heating_time", 15, 30))
    assert _issues(hass) == {}


async def test_learning_of_the_home_stopped_by_the_range_of_a_zone_is_reported_there(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """The home is short of its own bound, so only the zone says why it stopped."""
    await _setup_zones(hass, config_entry)
    await configure.write(config_entry, RangeEdit("heating_time", 15, 25), zone_id="z1")

    await _learn(hass, config_entry, "heating_time", 30, 30)

    assert config_entry.runtime_data.parameters.state.value("heating_time") == 25
    bounds = ("Heating time", "Model and AI", "25 min", "15 min", "25 min")
    issue_id = "parameter_reached_upper_zone_heating_time_z1"
    assert _issues(hass) == {
        issue_id: ("reached_upper_zone", _limit(*bounds, zone="Day"))
    }

    # The rename dialog of HA accepts an empty name, which the issue must not show.
    zone = config_entry.subentries["z1"]
    assert hass.config_entries.async_update_subentry(config_entry, zone, title="")
    await hass.async_block_till_done()

    assert _issues(hass) == {
        issue_id: ("reached_upper_zone", _limit(*bounds, zone="no name"))
    }


@pytest.mark.parametrize(
    ("zone_id", "suffix", "place", "zone"),
    [
        pytest.param(None, "", "home", {}, id="home"),
        pytest.param("z1", "_zone", "z1", {"zone": "Day"}, id="zone"),
    ],
)
async def test_learning_that_starts_on_a_bound_is_reported_after_one_try(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    zone_id: str | None,
    suffix: str,
    place: str,
    zone: dict[str, str],
) -> None:
    """The defaults of these two stand on a bound; a restart brings the issues back."""
    await _setup_zones(hass, config_entry)

    await _learn(hass, config_entry, "mass_protection_duration", 10, zone_id=zone_id)
    await _learn(hass, config_entry, "veto_threshold", -1, zone_id=zone_id)

    duration = _limit(
        "Length",
        "Protection of the thermal mass",
        "20 min",
        "20 min",
        "30 min",
        **zone,
    )
    veto = _limit("Veto threshold", "Model and AI", "0 °C", "0 °C", "0.5 °C", **zone)
    expected = {
        f"parameter_reached_lower{suffix}_mass_protection_duration_{place}": (
            f"reached_lower{suffix}",
            duration,
        ),
        f"parameter_reached_lowest{suffix}_veto_threshold_{place}": (
            f"reached_lowest{suffix}",
            veto,
        ),
    }
    assert _issues(hass) == expected

    await _reload(hass, config_entry)

    assert _issues(hass) == expected


@pytest.mark.parametrize("way", ["field cleared", "zone removed"])
async def test_issue_of_a_value_stored_for_a_zone_ends_with_the_value(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
    way: str,
) -> None:
    """The zone then reads the home again, or is gone."""
    await _setup_zones(hass, config_entry)
    await _learn(hass, config_entry, "mass_protection_duration", 10, zone_id="z1")
    assert list(_issues(hass)) == [
        "parameter_reached_lower_zone_mass_protection_duration_z1"
    ]

    if way == "zone removed":
        await _remove(hass, config_entry, "z1")
    else:
        zones = await configure.open_step(config_entry.entry_id, "zone")
        groups = await configure.submit(zones, {CONF_ZONE_ID: "z1"})
        form = await configure.choose(groups, "zone_mass_protection")
        values = configure.suggested_values(form)
        del values["mass_protection_duration"]
        result = await configure.submit(form, values)
        assert "type" in result
        assert result["type"] == "create_entry"

    assert _issues(hass) == {}


# --- Parameters: rules the stored values break (N2, N8) ------------------------------


def _stored(
    value: float | None = None,
    value_range: tuple[float, float] | None = None,
) -> dict[str, object]:
    """Return a stored position of the administrator."""
    return {
        "value": value,
        "range": None if value_range is None else list(value_range),
        "value_source": None if value is None else "administrator",
        "range_source": None if value_range is None else "administrator",
        "changed_at": TIME,
        "changed_version": 1,
    }


def _put_file(hass: HomeAssistant, text: str) -> None:
    path = Path(hass.config.path(".storage", PARAMETERS_KEY))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _put_data(hass: HomeAssistant, data: object) -> None:
    envelope: dict[str, object] = {
        "version": 1,
        "minor_version": 1,
        "key": PARAMETERS_KEY,
        "data": data,
    }
    _put_file(hass, json.dumps(envelope))


def _put_registry(
    hass: HomeAssistant,
    home: dict[str, object] | None = None,
    zones: dict[str, object] | None = None,
) -> None:
    """Write a parameter file that was not made by the forms."""
    data: dict[str, object] = {
        "registry_id": "r1",
        "version": 1,
        "home": home or {},
        "zones": zones or {},
        "history": [],
    }
    _put_data(hass, data)


async def test_stored_values_outside_their_range_are_reported_while_they_are(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """Also an own range of a zone that leaves out the value of the home.

    A learned value past a bound has not reached it, so it gets no second issue.
    """
    _put_registry(
        hass,
        home={"heating_time": {**_stored(40), "value_source": "learned"}},
        zones={
            "z1": {"heating_time": _stored(value_range=(50, 60))},
            "z2": {"cooling_time": _stored(120)},
        },
    )
    await _setup_zones(hass, config_entry)
    home = (
        "out_of_range",
        _limit("Heating time", "Model and AI", "40 min", "15 min", "30 min"),
    )
    day = (
        "out_of_range_zone",
        _limit(
            "Heating time", "Model and AI", "40 min", "50 min", "60 min", zone="Day"
        ),
    )
    night = (
        "out_of_range_zone",
        _limit(
            "Cooling time", "Model and AI", "120 min", "30 min", "90 min", zone="Night"
        ),
    )
    # "Night" reads the heating time of the home and has nothing of its own behind it.
    assert _issues(hass) == {
        "parameter_out_of_range_heating_time_home": home,
        "parameter_out_of_range_zone_heating_time_z1": day,
        "parameter_out_of_range_zone_cooling_time_z2": night,
    }

    await configure.write(config_entry, ValueEdit("tolerance", 0.4))
    assert len(_issues(hass)) == 3

    await configure.write(config_entry, ValueEdit("cooling_time", 60), zone_id="z2")
    assert sorted(_issues(hass)) == [
        "parameter_out_of_range_heating_time_home",
        "parameter_out_of_range_zone_heating_time_z1",
    ]

    await configure.write(config_entry, RangeEdit("heating_time", 15, 45))
    assert _issues(hass) == {"parameter_out_of_range_zone_heating_time_z1": day}


def _pair(
    parameter: str, group: str, value: str, limit: str, **more: str
) -> dict[str, str]:
    """Return the placeholders of an issue about two values that contradict."""
    return {
        "parameter": parameter,
        "group": group,
        "value": value,
        "limit": limit,
        **more,
    }


_PULSE = {"other": "Shortest heating pulse", "other_group": "Valve and safety"}
_TOLERANCE = {"other": "Tolerance", "other_group": "Comfort"}


@pytest.mark.parametrize(
    ("broken", "mended", "key", "parameter", "placeholders"),
    [
        (
            {"safety_limit": 23.0},
            ValueEdit("safety_limit", 24.0),
            "safety_not_above_setpoint",
            "safety_limit",
            _pair("Safety limit", "Valve and safety", "23 °C", "23.5 °C"),
        ),
        # A limit equal to the setpoint is not higher than it.
        (
            {"safety_limit": 23.5},
            ValueEdit("safety_limit", 23.6),
            "safety_not_above_setpoint",
            "safety_limit",
            _pair("Safety limit", "Valve and safety", "23.5 °C", "23.5 °C"),
        ),
        (
            {"min_pulse": 30},
            ValueEdit("min_pulse", 20),
            "mass_shorter_than_pulse",
            "mass_protection_duration",
            _pair(
                "Length",
                "Protection of the thermal mass",
                "20 min",
                "30 min",
                **_PULSE,
            ),
        ),
        (
            {"veto_threshold": 0.5, "tolerance": 0.1},
            ValueEdit("tolerance", 0.5),
            "veto_above_tolerance",
            "veto_threshold",
            _pair("Veto threshold", "Model and AI", "0.5 °C", "0.1 °C", **_TOLERANCE),
        ),
    ],
)
@pytest.mark.parametrize("zone_id", [None, "z1"], ids=["home", "zone"])
async def test_contradicting_values_are_reported_until_they_agree(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
    broken: dict[str, float],
    mended: ValueEdit,
    key: str,
    parameter: str,
    placeholders: dict[str, str],
    zone_id: str | None,
) -> None:
    """One issue for the place that holds them; the other places repeat nothing."""
    positions: dict[str, object] = {
        name: _stored(value) for name, value in broken.items()
    }
    if zone_id is None:
        _put_registry(hass, home=positions)
        issue_id = f"parameter_{key}_{parameter}_home"
        expected = (key, placeholders)
    else:
        _put_registry(hass, zones={zone_id: positions})
        issue_id = f"parameter_{key}_zone_{parameter}_{zone_id}"
        expected = (f"{key}_zone", {**placeholders, "zone": "Day"})

    await _setup_zones(hass, config_entry)
    assert _issues(hass) == {issue_id: expected}

    await configure.write(config_entry, mended, zone_id=zone_id)
    assert _issues(hass) == {}


async def test_lower_setpoint_ends_the_report_of_a_safety_limit_below_it(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The setpoint is read again when the changed options reload the entry."""
    _put_registry(hass, home={"safety_limit": _stored(23.0)})
    await _setup_zones(hass, config_entry)
    assert list(_issues(hass)) == [
        "parameter_safety_not_above_setpoint_safety_limit_home"
    ]

    options: dict[str, object] = {CONF_SETPOINT: 22.0}
    assert hass.config_entries.async_update_entry(config_entry, options=options)
    await hass.async_block_till_done()

    assert _issues(hass) == {}


# --- Parameters: damaged stored data (N9) --------------------------------------------


def _damaged(*paths: str) -> tuple[str, dict[str, str]]:
    """Return the one issue of damaged parameters, given by their way in the forms."""
    return (
        "damaged_parameters",
        {"parameters": "\n".join(f"- {path}" for path in paths)},
    )


HOME_TOLERANCE = "Parameters of the home > Comfort > Tolerance"
HOME_DELAY = "Parameters of the home > Valve and safety > Valve delay"
DAY_PULSE = "Parameters of a zone > Day > Valve and safety > Shortest heating pulse"
NIGHT_PULSE = DAY_PULSE.replace("Day", "Night")


async def _submit_unchanged(
    configure: Configure,
    entry: PredictiveRegulatorConfigEntry,
    group: str,
    zone_id: str | None = None,
) -> None:
    """Approve a group in "Configure" with the values it shows."""
    if zone_id is None:
        form = await configure.open_step(entry.entry_id, "home", f"home_{group}")
    else:
        zones = await configure.open_step(entry.entry_id, "zone")
        groups = await configure.submit(zones, {CONF_ZONE_ID: zone_id})
        form = await configure.choose(groups, f"zone_{group}")
    result = await configure.submit(form, configure.suggested_values(form))
    assert "type" in result
    assert result["type"] == "create_entry"


async def test_damaged_parameters_are_listed_until_each_is_approved(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """Neither a learned write, a reload nor a removed zone approves anything."""
    _put_registry(
        hass,
        home={"tolerance": DAMAGED, "valve_delay": DAMAGED},
        zones={
            "z1": {"min_pulse": DAMAGED},
            "z2": {"cooling_time": _stored(45)},
        },
    )
    await _setup_zones(hass, config_entry)
    everything = {"parameter_damaged": _damaged(HOME_TOLERANCE, HOME_DELAY, DAY_PULSE)}
    assert _issues(hass) == everything

    await _learn(hass, config_entry, "heating_time", 25)
    await _remove(hass, config_entry, "z2")
    await _reload(hass, config_entry)
    assert _issues(hass) == everything

    # The same parameter of another place and another group approve nothing here.
    await _submit_unchanged(configure, config_entry, "model")
    assert _issues(hass) == everything

    await _submit_unchanged(configure, config_entry, "comfort")
    assert _issues(hass) == {"parameter_damaged": _damaged(HOME_DELAY, DAY_PULSE)}

    await _submit_unchanged(configure, config_entry, "valve")
    assert _issues(hass) == {"parameter_damaged": _damaged(DAY_PULSE)}

    await _submit_unchanged(configure, config_entry, "valve", zone_id="z1")
    assert _issues(hass) == {}


async def test_approval_in_one_zone_leaves_the_same_parameter_of_another(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """The administrator has not seen the form of the other zone."""
    _put_registry(
        hass, zones={"z1": {"min_pulse": DAMAGED}, "z2": {"min_pulse": DAMAGED}}
    )
    await _setup_zones(hass, config_entry)
    assert _issues(hass) == {"parameter_damaged": _damaged(DAY_PULSE, NIGHT_PULSE)}

    await _submit_unchanged(configure, config_entry, "valve", zone_id="z2")

    assert _issues(hass) == {"parameter_damaged": _damaged(DAY_PULSE)}


async def test_stored_parameter_no_form_has_is_not_listed(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Nothing could take it off the list: an unknown one, or one of the home only."""
    _put_registry(
        hass,
        home={"gone": DAMAGED},
        zones={"z1": {"cycle_interval": DAMAGED}},
    )

    await _setup_zones(hass, config_entry)

    assert _issues(hass) == {}


async def test_removed_zone_takes_its_damaged_parameters_off_the_list(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Also an orphan of the file never gets on it."""
    _put_registry(
        hass,
        home={"tolerance": DAMAGED},
        zones={"z1": {"min_pulse": DAMAGED}, "gone": {"min_pulse": DAMAGED}},
    )
    await _setup_zones(hass, config_entry)
    assert _issues(hass) == {"parameter_damaged": _damaged(HOME_TOLERANCE, DAY_PULSE)}

    await _remove(hass, config_entry, "z1")

    assert _issues(hass) == {"parameter_damaged": _damaged(HOME_TOLERANCE)}


async def test_zone_lost_as_a_whole_is_named_until_a_group_of_it_is_approved(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """The zone is named instead of parameters; the home keeps its own values."""
    _put_registry(
        hass,
        home={"safety_limit": _stored(25.0)},
        zones={"z1": "broken", "z2": {"min_pulse": _stored(15)}},
    )
    await _setup_zones(hass, config_entry)
    lost = {"parameter_damaged": ("damaged_zones", {"zones": '"Day"'})}
    assert _issues(hass) == lost

    await _submit_unchanged(configure, config_entry, "valve")
    await _submit_unchanged(configure, config_entry, "valve", zone_id="z2")
    await _learn(hass, config_entry, "heating_time", 25)
    await _reload(hass, config_entry)
    assert _issues(hass) == lost

    await _submit_unchanged(configure, config_entry, "base", zone_id="z1")

    assert _issues(hass) == {}
    assert config_entry.runtime_data.parameters.state.value("safety_limit") == 25.0


async def test_lost_zones_and_damaged_parameters_share_one_issue(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The text then has both lists; removing the zones leaves the parameters."""
    _put_registry(
        hass, home={"tolerance": DAMAGED}, zones={"z1": "broken", "z2": ["broken"]}
    )
    await _setup_zones(hass, config_entry)

    assert _issues(hass) == {
        "parameter_damaged": (
            "damaged_parameters_and_zones",
            {"parameters": f"- {HOME_TOLERANCE}", "zones": '"Day", "Night"'},
        )
    }

    await _remove(hass, config_entry, "z1", "z2")
    assert _issues(hass) == {"parameter_damaged": _damaged(HOME_TOLERANCE)}


async def test_lost_zone_covers_its_own_damaged_parameters_only(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """One of "Day", damaged before the whole zone was, is not named beside it."""
    data: dict[str, object] = {
        "registry_id": "r1",
        "version": 2,
        "home": {},
        "zones": {"z1": "broken", "z2": {"min_pulse": DAMAGED}},
        "history": [],
        "skipped": [{"key": "min_pulse", "zone_id": "z1", "raw": "warm"}],
    }
    _put_data(hass, data)

    await _setup_zones(hass, config_entry)

    assert _issues(hass) == {
        "parameter_damaged": (
            "damaged_parameters_and_zones",
            {"parameters": f"- {NIGHT_PULSE}", "zones": '"Day"'},
        )
    }


def _file_without(section: str) -> str:
    data: dict[str, object] = {
        "registry_id": "r1",
        "version": 1,
        "home": {},
        "zones": {},
        "history": [],
    }
    del data[section]
    envelope: dict[str, object] = {
        "version": 1,
        "minor_version": 1,
        "key": PARAMETERS_KEY,
        "data": data,
    }
    return json.dumps(envelope)


def _set_aside_names(hass: HomeAssistant) -> list[str]:
    storage = Path(hass.config.path(".storage"))
    return [path.name for path in storage.glob(f"{PARAMETERS_KEY}.corrupt.*")]


@pytest.mark.parametrize("section", ["home", "zones"])
async def test_rebuilt_file_is_reported_with_its_name_until_the_home_is_approved(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
    section: str,
) -> None:
    """The report outlasts a reload, and a group of a zone does not end it."""
    _put_file(hass, _file_without(section))
    await _setup_zones(hass, config_entry)
    names = await hass.async_add_executor_job(_set_aside_names, hass)
    assert len(names) == 1
    rebuilt = {"parameter_rebuilt": ("rebuilt_registry", {"file": names[0]})}
    assert _issues(hass) == rebuilt

    await _reload(hass, config_entry)
    await _submit_unchanged(configure, config_entry, "comfort", zone_id="z1")
    assert _issues(hass) == rebuilt

    await _submit_unchanged(configure, config_entry, "comfort")
    assert _issues(hass) == {}


async def test_file_found_damaged_by_the_migration_is_reported_after_the_setup(
    hass: HomeAssistant,
) -> None:
    """The migration reads the file first and writes the new one with its mark."""
    _put_file(hass, _file_without("home"))
    data: dict[str, object] = {}
    options: dict[str, object] = {CONF_OFFSET_LOWER: -0.5}
    mock_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Predictive Regulator",
        data=data,
        options=options,
        minor_version=1,
    )
    mock_entry.add_to_hass(hass)
    entry: PredictiveRegulatorConfigEntry = mock_entry

    await _setup(hass, entry, [])

    names = await hass.async_add_executor_job(_set_aside_names, hass)
    assert _issues(hass) == {
        "parameter_rebuilt": ("rebuilt_registry", {"file": names[0]})
    }


async def test_file_that_is_no_json_is_left_to_home_assistant_to_report(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A second issue about it would say the same."""
    _put_file(hass, "{broken")

    await _setup_zones(hass, config_entry)

    assert _issues(hass) == {}
    assert [domain for domain, _ in ir.async_get(hass).issues] == ["homeassistant"]


# --- Parameters: damage and an ignored issue (N9) ------------------------------------

HOME_REFERENCE = "Parameters of the home > Comfort > Reference humidity"
HOME_SAFETY = "Parameters of the home > Valve and safety > Safety limit"
# A file set aside before this start.
SET_ASIDE_BEFORE = f"{PARAMETERS_KEY}.corrupt.{TIME}"


def _ignore_before_start(hass: HomeAssistant, *issue_ids: str) -> None:
    """Leave issues the administrator ignored, as HA loads them after a restart."""
    for issue_id in issue_ids:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="rebuilt_registry",
        )
        ir.async_ignore_issue(hass, DOMAIN, issue_id, True)


def _ignored(hass: HomeAssistant) -> list[str]:
    """Return the ids of the issues of the domain the administrator ignores."""
    return sorted(
        issue_id
        for (domain, issue_id), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN and issue.dismissed_version is not None
    )


def _known_damage(**home: dict[str, object]) -> dict[str, object]:
    """Return a registry that holds damage found before, and what is damaged now."""
    skipped = [{"key": "humidity_reference", "zone_id": None, "raw": "warm"}]
    return {
        "registry_id": "r1",
        "version": 2,
        "home": home,
        "zones": {},
        "history": [],
        "skipped": skipped,
        "rebuilt_from": SET_ASIDE_BEFORE,
    }


async def _start(hass: HomeAssistant, *, migration: bool) -> None:
    """Start an entry; one of minor version 1 first moves its offset to the file."""
    data: dict[str, object] = {}
    options: dict[str, object] = {CONF_OFFSET_LOWER: -0.5} if migration else {}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Predictive Regulator",
        data=data,
        options=options,
        minor_version=1 if migration else ENTRY_MINOR_VERSION,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.minor_version == ENTRY_MINOR_VERSION


@pytest.mark.parametrize("migration", [False, True], ids=["setup", "migration"])
async def test_ignored_issues_of_known_damage_stay_ignored(
    hass: HomeAssistant, migration: bool
) -> None:
    """A start that finds nothing new shows neither of them again."""
    _ignore_before_start(hass, "parameter_damaged", "parameter_rebuilt")
    _put_data(hass, _known_damage())

    await _start(hass, migration=migration)

    assert _issues(hass) == {
        "parameter_damaged": _damaged(HOME_REFERENCE),
        "parameter_rebuilt": ("rebuilt_registry", {"file": SET_ASIDE_BEFORE}),
    }
    assert _ignored(hass) == ["parameter_damaged", "parameter_rebuilt"]


@pytest.mark.parametrize("migration", [False, True], ids=["setup", "migration"])
async def test_new_damaged_value_shows_the_ignored_issue_of_the_parameters_again(
    hass: HomeAssistant, migration: bool
) -> None:
    """It lists the old damage too; the one of the replaced file stays ignored."""
    _ignore_before_start(hass, "parameter_damaged", "parameter_rebuilt")
    _put_data(hass, _known_damage(safety_limit=DAMAGED))

    await _start(hass, migration=migration)

    assert _issues(hass)["parameter_damaged"] == _damaged(HOME_REFERENCE, HOME_SAFETY)
    assert _ignored(hass) == ["parameter_rebuilt"]


@pytest.mark.parametrize("migration", [False, True], ids=["setup", "migration"])
async def test_new_replaced_file_shows_the_ignored_issue_of_the_file_again(
    hass: HomeAssistant, migration: bool
) -> None:
    """It names the file set aside now."""
    _ignore_before_start(hass, "parameter_damaged", "parameter_rebuilt")
    _put_file(hass, _file_without("home"))

    await _start(hass, migration=migration)

    names = await hass.async_add_executor_job(_set_aside_names, hass)
    assert _issues(hass) == {
        "parameter_rebuilt": ("rebuilt_registry", {"file": names[0]})
    }
    assert _ignored(hass) == []


async def test_newly_lost_zone_shows_the_ignored_issue_again(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A zone damaged as a whole is new damage too."""
    _ignore_before_start(hass, "parameter_damaged")
    _put_registry(hass, zones={"z1": "broken"})

    await _setup_zones(hass, config_entry)

    assert _issues(hass) == {"parameter_damaged": ("damaged_zones", {"zones": '"Day"'})}
    assert _ignored(hass) == []


async def test_new_damage_of_a_file_that_cannot_be_written_shows_the_issue_again(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The start goes on, so the administrator has to see it now."""
    _ignore_before_start(hass, "parameter_damaged")
    _put_registry(hass, home={"safety_limit": DAMAGED})
    path = Path(hass.config.path(".storage", PARAMETERS_KEY))
    before = await hass.async_add_executor_job(path.read_text)

    def _refuse_the_parameters(source: str, target: str) -> None:
        if Path(target) == path:
            raise OSError("disk full")
        Path(source).replace(target)

    monkeypatch.setattr("atomicwrites.replace_atomic", _refuse_the_parameters)

    await _setup_zones(hass, config_entry)

    assert _issues(hass) == {"parameter_damaged": _damaged(HOME_SAFETY)}
    assert _ignored(hass) == []
    assert await hass.async_add_executor_job(path.read_text) == before


# --- Parameters: the issues and the entry --------------------------------------------


async def test_items_and_parameters_do_not_drop_each_other_s_issues(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Each cleanup takes its own kind only, at a setup and after a write."""
    await _setup(hass, config_entry, _installation(hass))
    await _remove(hass, config_entry, "w1")
    await _learn(hass, config_entry, "heating_time", 100, 100)
    expected = [
        "item_r1",
        "item_r2",
        "parameter_reached_upper_heating_time_home",
    ]
    assert sorted(_issues(hass)) == expected

    await _reload(hass, config_entry)
    await _learn(hass, config_entry, "cooling_time", 65)

    assert sorted(_issues(hass)) == expected


async def test_unload_removes_the_issues_of_parameters_for_good(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    configure: Configure,
) -> None:
    """A write through a registry kept after the unload reports nothing again."""
    await _setup_zones(hass, config_entry)
    await _learn(hass, config_entry, "heating_time", 100, 100)
    _create_foreign_issues(hass)
    registry = config_entry.runtime_data.parameters

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert _all_issue_ids(hass) == FOREIGN_ISSUES

    await registry.async_change_by_administrator(
        [ValueEdit("safety_limit", 23.0)],
        zone_id=None,
        setpoint=18.0,
        zone_ids=["z1", "z2"],
    )

    assert _all_issue_ids(hass) == FOREIGN_ISSUES


async def test_setup_drops_the_issue_of_a_parameter_saved_before_a_restart(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """HA keeps issues over a restart without unloading; a mended one goes."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        "parameter_reached_upper_heating_time_home",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="reached_upper",
    )

    await _setup_zones(hass, config_entry)

    assert _all_issue_ids(hass) == []
