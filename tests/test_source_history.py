"""History of the changes of the sources: the rules, then the file and the restart."""

import asyncio
import errno
import json
import os
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.predictive_regulator import input_monitor, inputs
from custom_components.predictive_regulator.inputs import (
    InputId,
    Quantity,
    SourceId,
    SourceKind,
)
from custom_components.predictive_regulator.registry import ValueEdit
from custom_components.predictive_regulator.source_history import (
    HistoryState,
    SourceChange,
    forget_inputs,
    record_selection,
)

if TYPE_CHECKING:
    from collections.abc import Coroutine, Iterator

    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant

    from tests.conftest import Configure, Home

KEY = "predictive_regulator.source_history"

START = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
FLOOR = InputId(Quantity.FLOOR_TEMPERATURE, "z1")
OTHER_FLOOR = InputId(Quantity.FLOOR_TEMPERATURE, "z2")
WATER = InputId(Quantity.WATER_TEMPERATURE, "c1")
OUTDOOR = InputId(Quantity.OUTDOOR_TEMPERATURE)
FIRST = SourceId(SourceKind.SENSOR, "d1", "sensor.first")
SECOND = SourceId(SourceKind.SENSOR, "d2", "sensor.second")


def _at(minutes: int) -> datetime:
    return START + timedelta(minutes=minutes)


def _recorded(
    *selections: SourceId | None, state: HistoryState | None = None
) -> HistoryState:
    """Return the history after the floor took one selection per minute."""
    result = HistoryState() if state is None else state
    for minute, selected in enumerate(selections):
        result = record_selection(result, {FLOOR: selected}, time=_at(minute))
    return result


def _moves(state: HistoryState) -> list[tuple[SourceId | None, SourceId | None]]:
    return [(change.old, change.new) for change in state.changes]


# --- The rule of a change -----------------------------------------------------------


def test_every_change_of_the_source_is_recorded_also_to_no_value_and_back() -> None:
    """A jump of the value can then be told apart from a change in the home."""
    state = _recorded(FIRST, SECOND, FIRST, None, SECOND)

    assert state.changes == (
        SourceChange(_at(0), FLOOR, None, FIRST),
        SourceChange(_at(1), FLOOR, FIRST, SECOND),
        SourceChange(_at(2), FLOOR, SECOND, FIRST),
        SourceChange(_at(3), FLOOR, FIRST, None),
        SourceChange(_at(4), FLOOR, None, SECOND),
    )
    assert state.last == {FLOOR: SECOND}


def test_the_same_source_again_is_no_change() -> None:
    """Two evaluations in a row with one source leave the history as it was."""
    state = _recorded(FIRST)

    assert record_selection(state, {FLOOR: FIRST}, time=_at(1)) is state


def test_input_that_never_had_a_source_gives_no_entry() -> None:
    """An empty list at every cycle fills no history."""
    state = HistoryState()

    assert record_selection(state, {FLOOR: None}, time=_at(1)) is state
    assert _recorded(None, None) == HistoryState()


def test_another_entity_of_the_same_device_is_another_source() -> None:
    """A swapped entity can jump in value like another sensor."""
    swapped = SourceId(SourceKind.SENSOR, "d1", "sensor.replacement")

    assert _moves(_recorded(FIRST, swapped)) == [(None, FIRST), (FIRST, swapped)]


def test_each_input_has_a_source_of_its_own() -> None:
    """The same sensor on two lists changes each of them separately."""
    state = record_selection(HistoryState(), {FLOOR: FIRST, WATER: FIRST}, time=_at(0))

    state = record_selection(state, {FLOOR: FIRST, WATER: SECOND}, time=_at(1))

    assert state.changes[2:] == (SourceChange(_at(1), WATER, FIRST, SECOND),)


def test_input_left_out_of_an_evaluation_keeps_its_last_source() -> None:
    """A zone without a circuit for a while gives no entry when it comes back."""
    state = _recorded(FIRST)

    without = record_selection(state, {OUTDOOR: None}, time=_at(1))
    back = record_selection(without, {FLOOR: FIRST}, time=_at(2))

    assert back == state


def test_only_the_last_1000_changes_are_kept() -> None:
    """The oldest change goes when the 1001st comes."""
    selections = [FIRST, SECOND] * 500

    full = _recorded(*selections)
    over = record_selection(full, {FLOOR: None}, time=_at(1000))

    assert len(full.changes) == 1000
    assert full.changes[0] == SourceChange(_at(0), FLOOR, None, FIRST)
    assert len(over.changes) == 1000
    assert over.changes[0] == SourceChange(_at(1), FLOOR, FIRST, SECOND)
    assert over.changes[-1] == SourceChange(_at(1000), FLOOR, SECOND, None)


def test_last_source_of_a_removed_zone_or_circuit_goes_and_its_changes_stay() -> None:
    """The inputs of the home always exist."""
    state = record_selection(
        HistoryState(),
        {FLOOR: FIRST, OTHER_FLOOR: SECOND, WATER: FIRST, OUTDOOR: SECOND},
        time=_at(0),
    )

    kept = forget_inputs(state, {"z2"})

    assert kept.last == {OTHER_FLOOR: SECOND, OUTDOOR: SECOND}
    assert kept.changes == state.changes
    assert forget_inputs(kept, {"z2"}) is kept


# --- The file and the restart ---------------------------------------------------------


@pytest.fixture()
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Give each test its own, empty .storage directory."""
    return hass_tmp_config_dir


@pytest.fixture()
def hass_storage() -> dict[str, object]:
    """Leave the storage of Home Assistant unmocked."""
    return {}


class _Disk:
    """The last step of a write of the history file, which a test can hold or fail."""

    def __init__(self) -> None:
        self.full = False
        self._holding = False
        self._reached = threading.Semaphore(0)
        self._allowed = threading.Semaphore(0)

    def hold(self) -> None:
        """Make the following writes wait for the release."""
        self._holding = True

    def release(self) -> None:
        self._holding = False
        self._allowed.release()

    async def async_wait_for_write(self, hass: HomeAssistant) -> None:
        """Wait until a write is held."""
        assert await hass.async_add_executor_job(self._reached.acquire, True, 10)

    def replace(self, source: str, target: str) -> None:
        """Put the written temporary file in place of the target."""
        if Path(target).name == KEY:
            if self.full:
                raise OSError(errno.ENOSPC, "No space left on device")
            if self._holding:
                self._reached.release()
                assert self._allowed.acquire(timeout=30)
        Path(source).replace(target)


@pytest.fixture()
def disk(monkeypatch: pytest.MonkeyPatch) -> Iterator[_Disk]:
    """Control the library Home Assistant writes its storage files with."""
    controlled = _Disk()
    monkeypatch.setattr("atomicwrites.replace_atomic", controlled.replace)
    yield controlled
    controlled.release()


async def _fire_cycle(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Run one cycle without waiting for the write it starts."""
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass)
    await asyncio.sleep(0)


async def _pass_ha_patience(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Let the loop run past the 10 s Home Assistant gives the tasks at an unload.

    A write still held then takes longer than Home Assistant waits.
    """
    for _ in range(5):
        # Real time, for the threads; the clock of the loop moves only when told.
        await hass.async_add_executor_job(time.sleep, 0.05)
        freezer.tick(timedelta(seconds=11))
    await hass.async_add_executor_job(time.sleep, 0.05)


def _path(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(".storage", KEY))


def _put_text(hass: HomeAssistant, text: str) -> None:
    _path(hass).parent.mkdir(parents=True, exist_ok=True)
    _path(hass).write_text(text, encoding="utf-8")


def _envelope(data: object, *, version: int = 1) -> str:
    envelope = {"version": version, "minor_version": 1, "key": KEY, "data": data}
    return json.dumps(envelope)


def _aside(hass: HomeAssistant) -> dict[str, str]:
    """Return the content of every file set aside as corrupt, by its name."""
    path = _path(hass)
    return {
        item.name: item.read_text(encoding="utf-8")
        for item in path.parent.glob(f"{path.name}.corrupt.*")
    }


def _stored(hass: HomeAssistant) -> dict[str, object]:
    """Return the data of the file."""
    text = _path(hass).read_text(encoding="utf-8")
    return cast(
        "dict[str, object]", cast("dict[str, object]", json.loads(text))["data"]
    )


def _source(device_id: str) -> dict[str, str]:
    """Return a source of a sensor as the file holds it."""
    return {
        "kind": "sensor",
        "device_id": device_id,
        "entity_id": f"sensor.{device_id}",
    }


def _change(
    time: datetime,
    old: str | None,
    new: str | None,
    quantity: str = "floor_temperature",
    owner_id: str | None = "z1",
) -> dict[str, object]:
    """Return a change as the file holds it; old and new are sensors or None."""
    return {
        "time": time.isoformat(),
        "quantity": quantity,
        "owner_id": owner_id,
        "old": None if old is None else _source(old),
        "new": None if new is None else _source(new),
    }


def _last(hass: HomeAssistant) -> dict[tuple[str, str | None], str]:
    """Return the sensor of the last source of every input in the file."""
    items = cast("list[dict[str, object]]", _stored(hass)["last"])
    return {
        (cast("str", item["quantity"]), cast("str | None", item["owner_id"])): cast(
            "dict[str, str]", item["source"]
        )["device_id"]
        for item in items
    }


def _moved(hass: HomeAssistant) -> list[tuple[object, str | None, str | None]]:
    """Return the input, the old sensor and the new one of every stored change."""
    changes = cast("list[dict[str, object]]", _stored(hass)["changes"])

    def _sensor(source: object) -> str | None:
        return None if source is None else cast("dict[str, str]", source)["device_id"]

    return [
        (item["quantity"], _sensor(item["old"]), _sensor(item["new"]))
        for item in changes
    ]


async def _floor_of_two(home: Home) -> tuple[str, str]:
    """Set up a zone whose floor list is f1, then f2; both report."""
    first = home.sensor("f1")
    second = home.sensor("f2")
    home.circuit("c1")
    home.zone("z1", "c1", "f1", "f2")
    await home.setup()
    home.report(first, "21", "°C")
    home.report(second, "22", "°C")
    return first, second


FLOOR_NAME = "floor_temperature"


async def test_every_switch_of_the_source_is_saved_with_time_input_and_sources(
    hass: HomeAssistant, home: Home
) -> None:
    """To the second sensor and back."""
    first, _ = await _floor_of_two(home)
    await home.cycle()
    started = dt_util.utcnow()
    home.report(first, "unavailable")
    await home.cycle()
    switched = dt_util.utcnow()
    home.report(first, "21", "°C")
    await home.cycle()
    back = dt_util.utcnow()
    await home.cycle()

    assert _stored(hass)["changes"] == [
        _change(started, None, "f1"),
        _change(switched, "f1", "f2"),
        _change(back, "f2", "f1"),
    ]
    assert _last(hass) == {(FLOOR_NAME, "z1"): "f1"}


async def test_change_to_no_value_is_saved(hass: HomeAssistant, home: Home) -> None:
    """The input then has no last source."""
    first, second = await _floor_of_two(home)
    await home.cycle()

    home.report(first, "unavailable")
    home.report(second, "unavailable")
    await home.cycle()

    assert _moved(hass) == [(FLOOR_NAME, None, "f1"), (FLOOR_NAME, "f1", None)]
    assert _last(hass) == {}


async def test_first_start_with_empty_lists_saves_no_history(
    hass: HomeAssistant, home: Home
) -> None:
    """There is nothing to remember yet."""
    home.sensor("f1")
    home.circuit("c1")
    home.zone("z1", "c1")
    await home.setup()

    await home.cycle()
    await home.cycle()

    assert not _path(hass).exists()


async def test_nothing_is_recorded_until_home_assistant_is_fully_started(
    hass: HomeAssistant, home: Home
) -> None:
    """The sensors of a starting system would look dead."""
    hass.set_state(CoreState.starting)
    await _floor_of_two(home)

    await home.cycle()

    assert home.entry.runtime_data.history.state == HistoryState()
    assert not _path(hass).exists()

    hass.set_state(CoreState.running)
    await home.cycle()
    assert _moved(hass) == [(FLOOR_NAME, None, "f1")]


@pytest.mark.parametrize(
    ("first_state", "moved"),
    [
        pytest.param("21", [], id="same source"),
        pytest.param("unavailable", [(FLOOR_NAME, "f1", "f2")], id="another source"),
    ],
)
async def test_restart_records_only_a_difference_to_the_last_source(
    hass: HomeAssistant,
    home: Home,
    first_state: str,
    moved: list[tuple[object, str | None, str | None]],
) -> None:
    """The last source of every input is read from the file."""
    first, _ = await _floor_of_two(home)
    await home.cycle()

    await home.reload()
    home.report(first, first_state, "°C")
    await home.cycle()

    assert _moved(hass) == [(FLOOR_NAME, None, "f1"), *moved]


async def test_restart_with_the_same_source_of_a_circuit_records_nothing(
    hass: HomeAssistant, home: Home
) -> None:
    """The water of a circuit is remembered as the floor of a zone is."""
    water = home.sensor("w1")
    home.circuit("c1", "w1")
    await home.setup()
    home.report(water, "31", "°C")
    await home.cycle()

    await home.reload()
    await home.cycle()

    assert home.entry.runtime_data.evaluation is not None
    assert _moved(hass) == [("water_temperature", None, "w1")]


async def test_source_below_the_quality_threshold_is_recorded_as_no_value(
    hass: HomeAssistant,
    home: Home,
    configure: Configure,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The history follows the chosen value, not the measurement for the lockout."""
    # A sensor has the full quality, so a low one stands for a computed source.
    monkeypatch.setattr(inputs, "SENSOR_QUALITY", 0.4)
    await _floor_of_two(home)
    await home.cycle()

    await configure.write(home.entry, ValueEdit("floor_quality_threshold", 0.5))
    await home.cycle()

    assert _moved(hass) == [(FLOOR_NAME, None, "f1"), (FLOOR_NAME, "f1", None)]


async def test_failure_of_the_choice_is_recorded_as_no_value(
    hass: HomeAssistant, home: Home, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The input has no value then, so the history says the same."""
    await _floor_of_two(home)
    await home.cycle()

    def _broken(*args: object, **kwargs: object) -> inputs.Selection:
        raise RuntimeError("broken input")

    # The monitor calls the name it imported.
    monkeypatch.setattr(f"{input_monitor.__name__}.select_source", _broken)
    await home.cycle()

    assert _moved(hass) == [(FLOOR_NAME, None, "f1"), (FLOOR_NAME, "f1", None)]


async def test_zone_without_a_circuit_for_a_while_comes_back_without_an_entry(
    hass: HomeAssistant, home: Home
) -> None:
    """The model leaves the zone out, but its subentry is still there."""
    await _floor_of_two(home)
    await home.cycle()
    zone = home.entry.subentries["z1"]
    lost: dict[str, object] = dict(cast("dict[str, object]", zone.data))
    lost["circuit_id"] = "gone"
    hass.config_entries.async_update_subentry(home.entry, zone, data=lost)
    await hass.async_block_till_done()
    await home.cycle()
    assert _last(hass) == {(FLOOR_NAME, "z1"): "f1"}

    restored: dict[str, object] = {**lost, "circuit_id": "c1"}
    hass.config_entries.async_update_subentry(
        home.entry, home.entry.subentries["z1"], data=restored
    )
    await hass.async_block_till_done()
    home.report("sensor.f1", "21", "°C")
    await home.cycle()

    assert home.entry.runtime_data.evaluation is not None
    assert _moved(hass) == [(FLOOR_NAME, None, "f1")]


async def test_removed_zone_and_circuit_lose_their_last_source_and_keep_changes(
    hass: HomeAssistant, home: Home
) -> None:
    """The lists of the home always exist, so theirs stay."""
    floor = home.sensor("f1")
    water = home.sensor("w1")
    outdoor = home.sensor("o1")
    home.circuit("c1", "w1")
    home.zone("z1", "c1", "f1")
    home.home_lists(outdoor=("o1",))
    await home.setup()
    for entity_id in (floor, water, outdoor):
        home.report(entity_id, "20", "°C")
    await home.cycle()
    changes = _moved(hass)
    assert len(changes) == 3

    for subentry_id in ("z1", "c1"):
        assert hass.config_entries.async_remove_subentry(home.entry, subentry_id)
    await hass.async_block_till_done()

    assert _last(hass) == {("outdoor_temperature", None): "o1"}
    assert _moved(hass) == changes


async def test_history_is_read_from_the_file(hass: HomeAssistant, home: Home) -> None:
    """With the changes it already holds."""
    time = datetime(2026, 12, 24, 8, 0, tzinfo=UTC)
    stored = {
        "last": [{"quantity": FLOOR_NAME, "owner_id": "z1", "source": _source("f2")}],
        "changes": [_change(time, None, "f2")],
    }
    _put_text(hass, _envelope(stored))
    await _floor_of_two(home)

    await home.cycle()

    assert _stored(hass)["changes"] == [
        _change(time, None, "f2"),
        _change(dt_util.utcnow(), "f2", "f1"),
    ]


def _with_change(**replaced: object) -> str:
    change = _change(datetime(2026, 12, 24, 8, 0, tzinfo=UTC), None, "f2") | replaced
    return _envelope({"last": [], "changes": [change]})


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(_envelope("text"), id="data is a text"),
        pytest.param(_envelope({"changes": []}), id="no last sources"),
        pytest.param(_envelope({"last": 1, "changes": []}), id="last is no list"),
        pytest.param(_envelope({"last": [1], "changes": []}), id="item is no object"),
        pytest.param(_with_change(time="yesterday"), id="no time"),
        pytest.param(_with_change(time="2026-12-24T08:00:00"), id="no time zone"),
        pytest.param(_with_change(quantity="pressure"), id="unknown quantity"),
        pytest.param(_with_change(owner_id=7), id="owner is no id"),
        pytest.param(_with_change(new={"kind": "oracle"}), id="unknown source"),
        pytest.param('{"data": {}}', id="no version"),
        pytest.param("[1, 2]", id="no envelope"),
        pytest.param(_envelope({}, version=0), id="version nobody wrote"),
        # Home Assistant answers None for these two, as for a file that is not there.
        pytest.param("{}", id="empty object"),
        pytest.param(_envelope(None), id="data is null"),
    ],
)
async def test_damaged_file_is_set_aside_and_the_history_starts_empty(
    hass: HomeAssistant, home: Home, caplog: pytest.LogCaptureFixture, text: str
) -> None:
    """The start goes on, the old file is kept and the log names the copy."""
    _put_text(hass, text)

    await _floor_of_two(home)
    assert home.entry.state is ConfigEntryState.LOADED
    assert home.entry.runtime_data.history.state == HistoryState()
    await home.cycle()

    assert _moved(hass) == [(FLOOR_NAME, None, "f1")]
    aside = _aside(hass)
    assert list(aside.values()) == [text]
    assert str(_path(hass)) in caplog.text
    assert next(iter(aside)) in caplog.text
    assert "history of the sources starts empty" in caplog.text


@pytest.mark.parametrize("damaged", ["data", "changes", "time"])
async def test_log_of_a_damaged_file_names_the_copy_without_whole_lists(
    hass: HomeAssistant, home: Home, caplog: pytest.LogCaptureFixture, damaged: str
) -> None:
    """A thousand changes in the place of something else would bury the name."""
    time = datetime(2026, 12, 24, 8, 0, tzinfo=UTC)
    changes = {str(number): _change(time, None, "lost") for number in range(3)}
    text = {
        "data": _envelope(list(changes.values())),
        "changes": _envelope({"last": [], "changes": changes}),
        "time": _with_change(time=changes),
    }[damaged]
    _put_text(hass, text)

    await _floor_of_two(home)

    aside = _aside(hass)
    assert list(aside.values()) == [text]
    assert next(iter(aside)) in caplog.text
    assert "sensor.lost" not in caplog.text


async def test_damaged_file_is_set_aside_once_also_when_no_source_ever_changes(
    hass: HomeAssistant, home: Home
) -> None:
    """With empty lists no change would replace the file for the next start."""
    _put_text(hass, "[1, 2]")
    home.circuit("c1")
    home.zone("z1", "c1")
    await home.setup()
    await home.cycle()

    await home.reload()

    assert list(_aside(hass).values()) == ["[1, 2]"]
    assert _stored(hass) == {"last": [], "changes": []}


async def test_second_damaged_file_does_not_replace_the_first_copy(
    hass: HomeAssistant, home: Home
) -> None:
    """Every damaged file has a name of its own."""
    _put_text(hass, "[1, 2]")
    await _floor_of_two(home)
    await home.cycle()

    _put_text(hass, _envelope("text"))
    await home.reload()

    assert sorted(_aside(hass).values()) == sorted(["[1, 2]", _envelope("text")])


async def test_damaged_file_stays_when_the_new_one_cannot_be_written(
    hass: HomeAssistant, home: Home, disk: _Disk
) -> None:
    """The next start then finds the damage again, and no content is lost."""
    _put_text(hass, "[1, 2]")
    disk.full = True

    await _floor_of_two(home)
    await home.cycle()

    assert home.entry.state is ConfigEntryState.LOADED
    assert _path(hass).read_text(encoding="utf-8") == "[1, 2]"
    assert list(_aside(hass).values()) == ["[1, 2]"]


async def test_damaged_file_the_disk_refuses_to_set_aside_stays_and_nothing_is_saved(
    hass: HomeAssistant,
    home: Home,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The file is not replaced while there is no copy of it under another name."""

    def _refuse(path: Path, target: Path) -> None:
        raise OSError(errno.EROFS, "Read-only file system")

    _put_text(hass, "[1, 2]")
    monkeypatch.setattr(Path, "hardlink_to", _refuse)

    first, _ = await _floor_of_two(home)
    await home.cycle()
    home.report(first, "unavailable")
    await home.cycle()

    assert home.entry.state is ConfigEntryState.LOADED
    assert home.entry.runtime_data.evaluation is not None
    # The history of this run is still there, only not on the disk.
    assert len(home.entry.runtime_data.history.state.changes) == 2
    assert _path(hass).read_text(encoding="utf-8") == "[1, 2]"
    assert _aside(hass) == {}
    assert "Read-only file system" in caplog.text
    assert "is not saved until the next start" in caplog.text


async def test_file_that_is_no_json_does_not_stop_the_start(
    hass: HomeAssistant, home: Home, caplog: pytest.LogCaptureFixture
) -> None:
    """Home Assistant sets it aside itself, so there is one copy and no second one."""
    _put_text(hass, "{not json")

    await _floor_of_two(home)
    await home.cycle()

    assert _moved(hass) == [(FLOOR_NAME, None, "f1")]
    assert list(_aside(hass).values()) == ["{not json"]
    assert "history of the sources starts empty" not in caplog.text


async def test_file_that_cannot_be_set_aside_stays_and_nothing_is_saved(
    hass: HomeAssistant,
    home: Home,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The disk refuses Home Assistant the new name of a file that is no JSON."""
    _put_text(hass, "{not json")
    rename = os.rename

    def _refuse(source: str, target: str) -> None:
        if Path(source).name == KEY:
            raise OSError(errno.EROFS, "Read-only file system")
        rename(source, target)

    monkeypatch.setattr("os.rename", _refuse)

    await _floor_of_two(home)
    await home.cycle()

    assert home.entry.state is ConfigEntryState.LOADED
    assert home.entry.runtime_data.evaluation is not None
    assert _path(hass).read_text(encoding="utf-8") == "{not json"
    assert "is not saved until the next start" in caplog.text


async def test_file_of_a_newer_version_stays_untouched_and_nothing_is_saved(
    hass: HomeAssistant, home: Home, caplog: pytest.LogCaptureFixture
) -> None:
    """A newer integration wrote it and will read it again."""
    text = _envelope({"something": "new"}, version=2)
    _put_text(hass, text)

    first, _ = await _floor_of_two(home)
    await home.cycle()
    home.report(first, "unavailable")
    await home.cycle()

    assert home.entry.state is ConfigEntryState.LOADED
    assert home.entry.runtime_data.evaluation is not None
    assert _path(hass).read_text(encoding="utf-8") == text
    assert _aside(hass) == {}
    assert "is not saved until the next start" in caplog.text


async def test_unreadable_file_stops_saving_and_not_the_start(
    hass: HomeAssistant, home: Home, caplog: pytest.LogCaptureFixture
) -> None:
    """A directory in place of the file is a failure of the disk."""
    _path(hass).mkdir(parents=True)

    await _floor_of_two(home)
    await home.cycle()

    assert home.entry.state is ConfigEntryState.LOADED
    assert home.entry.runtime_data.evaluation is not None
    assert _path(hass).is_dir()
    assert _aside(hass) == {}
    assert "is not saved until the next start" in caplog.text


async def test_failed_write_is_only_logged(
    hass: HomeAssistant,
    home: Home,
    disk: _Disk,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The cycle goes on."""
    await _floor_of_two(home)
    disk.full = True

    await home.cycle()
    await home.cycle()

    assert home.entry.runtime_data.cycle_count == 2
    assert not _path(hass).exists()
    assert "No space left on device" in caplog.text


async def test_change_survives_a_reload_during_its_write(
    hass: HomeAssistant,
    home: Home,
    disk: _Disk,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The new start reads the file only after the write, however long it takes."""
    await _floor_of_two(home)
    disk.hold()
    await _fire_cycle(hass, freezer)
    changed = dt_util.utcnow()
    await disk.async_wait_for_write(hass)

    reload = hass.async_create_task(
        hass.config_entries.async_reload(home.entry.entry_id)
    )
    await _pass_ha_patience(hass, freezer)
    disk.release()
    assert await reload is True
    await home.cycle()

    assert _stored(hass)["changes"] == [_change(changed, None, "f1")]


async def test_removal_during_a_write_leaves_no_file(
    hass: HomeAssistant,
    home: Home,
    disk: _Disk,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A late write does not bring back the file of a removed entry."""
    await _floor_of_two(home)
    disk.hold()
    await _fire_cycle(hass, freezer)
    await disk.async_wait_for_write(hass)

    removal = hass.async_create_task(
        cast(
            "Coroutine[object, object, object]",
            hass.config_entries.async_remove(home.entry.entry_id),
        )
    )
    await _pass_ha_patience(hass, freezer)
    disk.release()
    await removal
    await hass.async_block_till_done()

    assert not _path(hass).exists()


async def test_removal_of_the_entry_deletes_the_file_and_keeps_the_copies(
    hass: HomeAssistant, home: Home
) -> None:
    """A new entry starts with a new history; a damaged one stays for its owner."""
    _put_text(hass, "[1, 2]")
    await _floor_of_two(home)
    await home.cycle()
    assert _path(hass).exists()

    await cast(
        "Coroutine[object, object, object]",
        hass.config_entries.async_remove(home.entry.entry_id),
    )
    await hass.async_block_till_done()

    assert not _path(hass).exists()
    assert list(_aside(hass).values()) == ["[1, 2]"]
