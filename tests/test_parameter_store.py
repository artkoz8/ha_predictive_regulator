"""The file of the parameter registry: persistence, damaged data and removal.

The storage fixture of Home Assistant keeps data in memory and raises other errors
than the real storage, so these tests read and write real files in a temporary
config directory.
"""

import asyncio
import errno
import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol, cast

import pytest
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry

from custom_components.predictive_regulator.const import (
    CONF_CIRCUIT_ID,
    SUBENTRY_CIRCUIT,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.parameters import Bounds
from custom_components.predictive_regulator.registry import (
    RangeEdit,
    Rejection,
    RuleFault,
    SkippedPosition,
    Source,
    ValueEdit,
    violations,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Coroutine, Iterator

    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from custom_components.predictive_regulator.parameter_store import ParameterRegistry
    from custom_components.predictive_regulator.registry import ParameterEdit
    from tests.conftest import AddEntry

    class _Wait(Protocol):
        """asyncio.wait without the Any of its declaration."""

        def __call__(
            self,
            tasks: Collection[asyncio.Future[bool]],
            /,
            *,
            timeout: float | None = None,
        ) -> Coroutine[object, object, object]: ...


SETPOINT = 23.5
KEY = "predictive_regulator.parameters"
TIME = datetime(2026, 12, 23, 12, 0, tzinfo=UTC).isoformat()


@pytest.fixture()
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Give each test its own, empty .storage directory."""
    return hass_tmp_config_dir


@pytest.fixture()
def hass_storage() -> dict[str, object]:
    """Leave the storage of Home Assistant unmocked."""
    return {}


class _Disk:
    """The last step of a write of the parameter file, which a test can hold or fail."""

    def __init__(self) -> None:
        self.full = False
        self._holding = False
        self._reached = threading.Semaphore(0)
        self._allowed = threading.Semaphore(0)

    def hold(self) -> None:
        """Make each of the following writes wait for a release."""
        self._holding = True

    def release_one(self) -> None:
        """Let one held write finish; a later one is held again."""
        self._allowed.release()

    def release(self) -> None:
        """Let the held write and all later ones finish."""
        self._holding = False
        self._allowed.release()

    async def async_wait_for_write(self, hass: HomeAssistant) -> None:
        """Wait until the next write is held."""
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


@pytest.fixture()
def impatient_ha(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shorten the 10 s Home Assistant gives the tasks of an entry at its unload.

    A write held in the test is then one that takes longer than that.
    """
    wait = cast("_Wait", asyncio.wait)

    def _shortened(
        tasks: Collection[asyncio.Future[bool]], /, *, timeout: float | None = None
    ) -> Coroutine[object, object, object]:
        return wait(tasks, timeout=0.01 if timeout == 10 else timeout)

    monkeypatch.setattr(asyncio, "wait", _shortened)


# --- The file ----------------------------------------------------------------------


def _path(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(".storage", KEY))


def _put_text(hass: HomeAssistant, text: str) -> None:
    path = _path(hass)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _envelope(data: object, version: int = 1) -> str:
    envelope: dict[str, object] = {
        "version": version,
        "minor_version": 1,
        "key": KEY,
        "data": data,
    }
    return json.dumps(envelope)


def _position(
    value: object = None,
    bounds: object = None,
    source: str = "administrator",
) -> dict[str, object]:
    """Return a position in the stored form."""
    return {
        "value": value,
        "range": bounds,
        "value_source": None if value is None else source,
        "range_source": None if bounds is None else "administrator",
        "changed_at": TIME,
        "changed_version": 1,
    }


def _data(
    home: dict[str, object] | None = None,
    zones: dict[str, object] | None = None,
    **other: object,
) -> dict[str, object]:
    data: dict[str, object] = {
        "registry_id": "stored-1",
        "version": 3,
        "home": home or {},
        "zones": zones or {},
        "history": [],
        "skipped": [],
        "rebuilt_from": None,
    }
    data.update(other)
    return data


def _put(hass: HomeAssistant, data: object) -> None:
    _put_text(hass, _envelope(data))


def _text(hass: HomeAssistant) -> str:
    return _path(hass).read_text(encoding="utf-8")


def _file(hass: HomeAssistant) -> dict[str, object]:
    """Return the data of the file."""
    envelope = cast("dict[str, object]", json.loads(_text(hass)))
    return cast("dict[str, object]", envelope["data"])


def _exists(hass: HomeAssistant) -> bool:
    return _path(hass).exists()


def _aside(hass: HomeAssistant) -> dict[str, str]:
    """Return the content of every file set aside as corrupt, by its name."""
    path = _path(hass)
    return {
        item.name: item.read_text(encoding="utf-8")
        for item in path.parent.glob(f"{path.name}.corrupt.*")
    }


def _make_directory(hass: HomeAssistant) -> None:
    _path(hass).mkdir(parents=True)


def _is_directory(hass: HomeAssistant) -> bool:
    return _path(hass).is_dir()


# --- The entry ---------------------------------------------------------------------


def _item(
    subentry_id: str, subentry_type: str, data: dict[str, object]
) -> ConfigSubentry:
    stored: MappingProxyType[str, object] = MappingProxyType(data)
    return ConfigSubentry(
        data=stored,
        subentry_id=subentry_id,
        subentry_type=subentry_type,
        title=subentry_id,
        unique_id=None,
    )


def _add_zones(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, *zone_ids: str
) -> None:
    """Add a circuit and zones of it, before or after the setup."""
    hass.config_entries.async_add_subentry(
        entry, _item("circuit", SUBENTRY_CIRCUIT, {})
    )
    for zone_id in zone_ids:
        data: dict[str, object] = {CONF_CIRCUIT_ID: "circuit"}
        hass.config_entries.async_add_subentry(
            entry, _item(zone_id, SUBENTRY_ZONE, data)
        )


def _zone_ids(entry: PredictiveRegulatorConfigEntry) -> set[str]:
    return {
        item.subentry_id
        for item in entry.subentries.values()
        if item.subentry_type == SUBENTRY_ZONE
    }


async def _setup(hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def _reload(hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry) -> None:
    assert await hass.config_entries.async_reload(entry.entry_id) is True
    await hass.async_block_till_done()


def _registry(entry: PredictiveRegulatorConfigEntry) -> ParameterRegistry:
    return entry.runtime_data.parameters


async def _write(
    entry: PredictiveRegulatorConfigEntry,
    *edits: ParameterEdit,
    zone: str | None = None,
    confirmed: Collection[str] = (),
    source: Source = Source.ADMINISTRATOR,
) -> Rejection | None:
    return await _registry(entry).async_change_by_administrator(
        edits,
        zone_id=zone,
        setpoint=SETPOINT,
        zone_ids=_zone_ids(entry),
        confirmed=confirmed,
        source=source,
    )


async def _learn(
    entry: PredictiveRegulatorConfigEntry, key: str, target: float
) -> Rejection | None:
    return await _registry(entry).async_change_learned(
        key, target, zone_id=None, setpoint=SETPOINT, zone_ids=_zone_ids(entry)
    )


# --- Persistence -------------------------------------------------------------------


async def test_first_start_saves_an_empty_registry_that_the_next_start_reads(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Without a file a new one is written at once, so its identifier stays."""
    assert not _exists(hass)

    await _setup(hass, config_entry)

    state = _registry(config_entry).state
    assert state.registry_id
    assert _file(hass) == {
        "registry_id": state.registry_id,
        "version": 0,
        "home": {},
        "zones": {},
        "history": [],
        "skipped": [],
        "rebuilt_from": None,
    }
    written = _text(hass)

    await _reload(hass, config_entry)

    assert _registry(config_entry).state.registry_id == state.registry_id
    assert _registry(config_entry).state.version == 0
    assert _text(hass) == written
    assert _aside(hass) == {}


async def test_values_ranges_history_and_version_survive_a_reload(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The next start reads the state as the last change left it."""
    _add_zones(hass, config_entry, "a", "b")
    await _setup(hass, config_entry)
    # Two parameters in one write make one version.
    assert (
        await _write(
            config_entry,
            ValueEdit("tolerance", 0.7),
            ValueEdit("safety_limit", 28.0),
        )
        is None
    )
    assert (
        await _write(config_entry, ValueEdit("base_hysteresis", 0.2), zone="a") is None
    )
    # A range alone is a change too.
    assert await _write(config_entry, RangeEdit("heating_time", 15.0, 45.0)) is None
    assert await _learn(config_entry, "prediction_horizon", 90.0) is None
    state = _registry(config_entry).state
    assert state.version == 4

    await _reload(hass, config_entry)

    read = _registry(config_entry).state
    assert read is not state
    assert read == state
    assert [(item.version, item.source) for item in read.history] == [
        (1, Source.ADMINISTRATOR),
        (1, Source.ADMINISTRATOR),
        (2, Source.ADMINISTRATOR),
        (3, Source.ADMINISTRATOR),
        (4, Source.LEARNED),
    ]
    assert read.value("base_hysteresis", "a") == 0.2
    assert read.value("base_hysteresis", "b") == 0.15
    assert read.value("prediction_horizon") == 80.0


async def test_history_in_the_file_keeps_what_a_change_replaced(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The old value and the old range of a second change survive a reload."""
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.7))
    await _write(config_entry, ValueEdit("tolerance", 0.8))
    await _write(config_entry, RangeEdit("heating_time", 15.0, 45.0))
    await _write(config_entry, RangeEdit("heating_time", 10.0, 50.0))

    await _reload(hass, config_entry)

    history = _registry(config_entry).state.history
    assert [(item.old_value, item.new_value) for item in history[:2]] == [
        (None, 0.7),
        (0.7, 0.8),
    ]
    assert [(item.old_range, item.new_range) for item in history[2:]] == [
        (None, Bounds(15.0, 45.0)),
        (Bounds(15.0, 45.0), Bounds(10.0, 50.0)),
    ]


async def test_cleared_zone_value_stays_cleared_after_a_reload(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Removing an own value is saved like any other change."""
    _add_zones(hass, config_entry, "a")
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.7), zone="a")
    await _write(config_entry, ValueEdit("tolerance", None), zone="a")

    await _reload(hass, config_entry)

    state = _registry(config_entry).state
    assert state.position("tolerance", "a") is None
    assert state.version == 2


async def test_refused_or_empty_write_leaves_the_file(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A write that changes nothing makes no version and writes nothing."""
    await _setup(hass, config_entry)
    written = _text(hass)

    assert await _write(config_entry, ValueEdit("tolerance", 0.5)) is None
    assert isinstance(
        await _write(config_entry, ValueEdit("safety_limit", 23.0)), Rejection
    )
    assert isinstance(await _learn(config_entry, "safety_limit", 25.0), Rejection)

    assert _text(hass) == written
    assert _registry(config_entry).state.version == 0


async def test_history_keeps_the_last_1000_changes(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The change after the limit drops the oldest record from the file."""
    record: dict[str, object] = {
        "time": TIME,
        "key": "tolerance",
        "zone_id": None,
        "old_value": None,
        "new_value": 0.7,
        "old_range": None,
        "new_range": None,
        "source": "administrator",
    }
    history = [{**record, "version": version} for version in range(1, 1001)]
    _put(hass, _data(version=1000, history=history))
    await _setup(hass, config_entry)

    await _write(config_entry, ValueEdit("tolerance", 0.8))
    await _reload(hass, config_entry)

    versions = [item.version for item in _registry(config_entry).state.history]
    assert versions == list(range(2, 1002))


# --- Writes in progress -------------------------------------------------------------


@pytest.mark.parametrize("dropped", [False, True], ids=["waiting", "dropped"])
async def test_change_survives_a_reload_during_its_write(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    disk: _Disk,
    dropped: bool,
) -> None:
    """The new registry reads the file only after the write, also an abandoned one.

    Home Assistant cancels a request when the browser drops its connection.
    """
    await _setup(hass, config_entry)
    disk.hold()
    change = hass.async_create_task(
        _write(config_entry, ValueEdit("safety_limit", 24.0))
    )
    await disk.async_wait_for_write(hass)
    if dropped:
        change.cancel()

    reload = hass.async_create_task(
        hass.config_entries.async_reload(config_entry.entry_id)
    )
    # Long enough for a reload that waits for nothing to finish.
    await asyncio.wait({reload}, timeout=0.3)
    disk.release()
    assert await reload is True
    await asyncio.wait({change})
    await hass.async_block_till_done()

    assert _registry(config_entry).state.value("safety_limit") == 24.0
    await _write(config_entry, ValueEdit("tolerance", 0.7))
    assert _file(hass)["version"] == 2
    home = cast("dict[str, object]", _file(hass)["home"])
    assert set(home) == {"safety_limit", "tolerance"}


@pytest.mark.usefixtures("impatient_ha")
@pytest.mark.parametrize("late", [False, True], ids=["before", "during-the-unload"])
async def test_reload_waits_for_every_write_however_long_it_takes(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    disk: _Disk,
    late: bool,
) -> None:
    """Two changes on a slow disk, the second made before or during the unload."""
    await _setup(hass, config_entry)
    disk.hold()
    changes = [
        hass.async_create_task(_write(config_entry, ValueEdit("tolerance", 0.7)))
    ]
    await disk.async_wait_for_write(hass)

    def _change_again() -> None:
        change = _write(config_entry, ValueEdit("safety_limit", 24.0))
        changes.append(hass.async_create_task(change))

    if not late:
        _change_again()
    reload = hass.async_create_task(
        hass.config_entries.async_reload(config_entry.entry_id)
    )
    await asyncio.wait({reload}, timeout=0.1)
    if late:
        _change_again()

    disk.release_one()
    await disk.async_wait_for_write(hass)
    await asyncio.wait({reload}, timeout=0.3)
    disk.release()
    assert await reload is True
    assert await asyncio.gather(*changes) == [None, None]

    assert _registry(config_entry).state.value("safety_limit") == 24.0
    assert _registry(config_entry).state.version == 2


@pytest.mark.parametrize("dropped", [False, True], ids=["waiting", "dropped"])
async def test_removal_during_a_write_leaves_no_file(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    disk: _Disk,
    dropped: bool,
) -> None:
    """A late write does not bring back the file of a removed entry."""
    await _setup(hass, config_entry)
    disk.hold()
    change = hass.async_create_task(
        _write(config_entry, ValueEdit("safety_limit", 24.0))
    )
    await disk.async_wait_for_write(hass)
    if dropped:
        change.cancel()

    removal = hass.async_create_task(
        cast(
            "Coroutine[object, object, object]",
            hass.config_entries.async_remove(config_entry.entry_id),
        )
    )
    await asyncio.wait({removal}, timeout=0.3)
    disk.release()
    await removal
    await asyncio.wait({change})
    await hass.async_block_till_done()

    assert not _exists(hass)


async def test_abandoned_change_that_waits_for_another_write_is_saved(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """Such a change is already in force, so the file has to get it too."""
    await _setup(hass, config_entry)
    disk.hold()
    first = hass.async_create_task(_write(config_entry, ValueEdit("tolerance", 0.7)))
    await disk.async_wait_for_write(hass)
    second = hass.async_create_task(
        _write(config_entry, ValueEdit("safety_limit", 24.0))
    )
    assert _registry(config_entry).state.value("safety_limit") == 24.0
    second.cancel()
    await asyncio.wait({second})

    disk.release()
    assert await first is None
    await _reload(hass, config_entry)

    assert _registry(config_entry).state.value("safety_limit") == 24.0
    assert _registry(config_entry).state.version == 2


@pytest.mark.usefixtures("impatient_ha")
async def test_removal_after_an_abandoned_first_start_leaves_no_file(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """The request that adds the entry also runs its first start.

    Home Assistant does not unload an entry that has not started.
    """
    disk.hold()
    start = hass.async_create_task(
        hass.config_entries.async_setup(config_entry.entry_id)
    )
    await disk.async_wait_for_write(hass)
    start.cancel()

    removal = hass.async_create_task(
        cast(
            "Coroutine[object, object, object]",
            hass.config_entries.async_remove(config_entry.entry_id),
        )
    )
    await asyncio.wait({removal}, timeout=0.3)
    disk.release()
    await removal
    await asyncio.wait({start})
    await hass.async_block_till_done()

    assert not _exists(hass)


async def test_failure_of_a_listener_stops_neither_the_write_nor_the_others(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The change succeeds; the failure is only logged."""
    await _setup(hass, config_entry)
    registry = _registry(config_entry)
    seen: list[float] = []

    def _fail() -> None:
        raise ValueError("listener failed")

    def _record() -> None:
        seen.append(registry.state.value("tolerance"))

    registry.async_add_listener(_fail)
    registry.async_add_listener(_record)

    assert await _write(config_entry, ValueEdit("tolerance", 0.7)) is None

    assert seen == [0.7]
    assert "listener failed" in caplog.text
    await _reload(hass, config_entry)
    assert _registry(config_entry).state.value("tolerance") == 0.7


# --- A write that failed ------------------------------------------------------------


async def test_change_after_a_failed_write_and_a_restart_gets_a_mark_of_its_own(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """The number repeats, since the old file is read; the time tells the two apart."""
    await _setup(hass, config_entry)
    disk.full = True
    await _write(config_entry, ValueEdit("tolerance", 0.6))
    lost = _registry(config_entry).state
    disk.full = False
    await _reload(hass, config_entry)

    await _write(config_entry, ValueEdit("tolerance", 0.7))

    state = _registry(config_entry).state
    assert state.version_mark != lost.version_mark
    assert state.version == lost.version


async def test_no_mark_repeats_after_several_changes_were_lost(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """Three changes that never reached the file, and three after the restart."""
    await _setup(hass, config_entry)
    states = []
    disk.full = True
    for value in (0.6, 0.7, 0.8):
        await _write(config_entry, ValueEdit("tolerance", value))
        states.append(_registry(config_entry).state)
    disk.full = False
    await _reload(hass, config_entry)

    for value in (0.9, 0.4, 0.3):
        await _write(config_entry, ValueEdit("tolerance", value))
        states.append(_registry(config_entry).state)

    assert [state.version for state in states] == [1, 2, 3, 1, 2, 3]
    assert len({state.version_mark for state in states}) == 6


@pytest.mark.parametrize("next_change", ["learned", "zone removed"])
async def test_change_no_form_made_after_a_lost_one_gets_a_mark_of_its_own(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    disk: _Disk,
    next_change: str,
) -> None:
    """A learned value and the removal of a zone are changes like any other."""
    _add_zones(hass, config_entry, "a")
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.7), zone="a")
    disk.full = True
    await _write(config_entry, ValueEdit("tolerance", 0.8))
    lost = _registry(config_entry).state.version_mark
    disk.full = False
    await _reload(hass, config_entry)

    if next_change == "learned":
        await _learn(config_entry, "prediction_horizon", 90.0)
    else:
        assert hass.config_entries.async_remove_subentry(config_entry, "a")
        await hass.async_block_till_done()

    state = _registry(config_entry).state
    assert state.version == lost.number
    assert state.version_mark != lost


async def test_write_after_a_failed_one_saves_everything_with_its_mark(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """The file gets the whole state, so nothing is lost in the same run."""
    await _setup(hass, config_entry)
    disk.full = True
    await _write(config_entry, ValueEdit("tolerance", 0.7))
    disk.full = False
    await _write(config_entry, ValueEdit("safety_limit", 28.0))
    before = _registry(config_entry).state

    await _reload(hass, config_entry)

    state = _registry(config_entry).state
    assert state == before


async def test_restart_after_a_failed_write_brings_the_old_set_with_its_mark(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """The set of the file is the one it was, so it keeps its name."""
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.6))
    before = _registry(config_entry).state
    disk.full = True
    await _write(config_entry, ValueEdit("tolerance", 0.7))

    await _reload(hass, config_entry)

    state = _registry(config_entry).state
    assert state == before


async def test_damage_in_a_file_that_cannot_be_written_gives_no_mark_to_two_sets(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """Each start skips the damage again and records it as the same number."""
    _put(hass, _data(home={"min_pulse": _position("x"), "tolerance": _position(0.7)}))
    disk.full = True
    await _setup(hass, config_entry)
    first = _registry(config_entry).state
    await _write(config_entry, ValueEdit("tolerance", 0.8))
    lost = _registry(config_entry).state

    await _reload(hass, config_entry)

    second = _registry(config_entry).state
    assert (second.home, second.version) == (first.home, first.version)

    await _write(config_entry, ValueEdit("tolerance", 0.9))

    third = _registry(config_entry).state
    assert third.version == lost.version
    used = {first.version_mark, lost.version_mark, second.version_mark}
    assert third.version_mark not in used


# --- Damaged positions --------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "stored"),
    [
        pytest.param("safety_limit", _position(30.1), id="step-above-the-bound"),
        pytest.param("safety_limit", _position(19.9), id="step-below-the-bound"),
        pytest.param("base_hysteresis", _position(0.17), id="off-the-step-of-0.05"),
        pytest.param("humidity_weight", _position(0.035), id="off-the-step-of-0.01"),
        pytest.param(
            "mass_protection_interval", _position(1.7), id="off-the-step-of-0.5"
        ),
        # True counts as 1, which this parameter allows, so only its type is wrong.
        pytest.param("valve_changes_per_hour", _position(True), id="bool"),
        pytest.param("min_pulse", _position("20"), id="text"),
        pytest.param(
            "heating_time", _position(bounds=[40.0, 20.0]), id="reversed-range"
        ),
        pytest.param(
            "heating_time",
            _position(bounds=[4.0, 30.0]),
            id="range-below-the-outer-limit",
        ),
        pytest.param(
            "heating_time",
            _position(bounds=[15.0, 121.0]),
            id="range-above-the-outer-limit",
        ),
        pytest.param("heating_time", _position(bounds=[15.0]), id="one-bound"),
        pytest.param(
            "safety_limit", _position(bounds=[20.0, 30.0]), id="range-of-a-hard-limit"
        ),
    ],
)
async def test_damaged_position_acts_as_missing_and_goes_to_the_list(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    key: str,
    stored: dict[str, object],
) -> None:
    """The good positions stay, and the damaged one makes one new version."""
    _put(hass, _data(home={key: stored, "tolerance": _position(0.7)}))

    await _setup(hass, config_entry)

    registry = _registry(config_entry)
    assert registry.state.position(key, None) is None
    assert registry.state.value("tolerance") == 0.7
    assert registry.state.registry_id == "stored-1"
    assert registry.state.version == 4
    last = registry.state.history[-1]
    assert (last.version, last.key, last.zone_id) == (4, key, None)
    assert last.source is Source.DAMAGED
    assert registry.skipped == (SkippedPosition(key, None, stored),)
    assert registry.rebuilt_from is None
    data = _file(hass)
    assert data["version"] == 4
    assert data["home"] == {"tolerance": _position(0.7)}
    assert data["skipped"] == [{"key": key, "zone_id": None, "raw": stored}]


async def test_stored_numbers_at_the_limits_are_read_and_nothing_is_written(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Bounds, outer limits of a range and floating point noise are no damage."""
    _put(
        hass,
        _data(
            home={
                "safety_limit": _position(30.0),
                "base_hysteresis": _position(0.15, [0.05, 1.0]),
                "humidity_weight": _position(0.03),
                "veto_threshold": _position(0.1 + 0.2),
                "mass_protection_interval": _position(1.5),
            }
        ),
    )
    written = _text(hass)

    await _setup(hass, config_entry)

    state = _registry(config_entry).state
    assert state.value("safety_limit") == 30.0
    assert state.value("veto_threshold") == 0.3
    assert state.value("mass_protection_interval") == 1.5
    assert state.version == 3
    assert _registry(config_entry).skipped == ()
    assert _text(hass) == written


async def test_one_reading_makes_one_version_and_the_next_one_none(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Several damaged positions and a lost zone are recorded once."""
    _add_zones(hass, config_entry, "a", "b")
    _put(
        hass,
        _data(
            home={"safety_limit": _position(99.0), "min_pulse": _position("x")},
            zones={"a": "broken", "b": {"base_hysteresis": _position(0.2)}},
        ),
    )

    await _setup(hass, config_entry)

    state = _registry(config_entry).state
    assert state.version == 4
    assert [(item.version, item.key, item.zone_id) for item in state.history] == [
        (4, None, "a"),
        (4, "safety_limit", None),
        (4, "min_pulse", None),
    ]
    skipped = _registry(config_entry).skipped
    assert len(skipped) == 3
    written = _text(hass)

    await _reload(hass, config_entry)

    assert _registry(config_entry).state == state
    assert _registry(config_entry).skipped == skipped
    assert _text(hass) == written


async def test_parameter_no_form_has_is_ignored_without_a_version(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """An unknown parameter and a zone interval never reach the list."""
    _add_zones(hass, config_entry, "a")
    _put(
        hass,
        _data(
            home={"no_such_parameter": _position(1.0)},
            zones={"a": {"cycle_interval": _position(1.0)}},
        ),
    )
    written = _text(hass)

    await _setup(hass, config_entry)

    assert _registry(config_entry).skipped == ()
    assert _registry(config_entry).state.version == 3
    assert _registry(config_entry).state.value("cycle_interval", "a") == 5.0
    assert _text(hass) == written


async def test_lost_zone_keeps_the_home_and_the_other_zones(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Only the zone whose data is no object falls back to the home."""
    _add_zones(hass, config_entry, "a", "b")
    _put(
        hass,
        _data(
            home={"safety_limit": _position(24.0)},
            zones={"a": [1], "b": {"base_hysteresis": _position(0.2)}},
        ),
    )

    await _setup(hass, config_entry)

    registry = _registry(config_entry)
    assert registry.state.value("safety_limit") == 24.0
    assert registry.state.value("safety_limit", "a") == 24.0
    assert registry.state.value("base_hysteresis", "b") == 0.2
    assert registry.skipped == (SkippedPosition(None, "a", [1]),)

    # A group of another place does not approve the lost zone.
    await _write(config_entry, zone="b", confirmed=("tolerance",))
    await _write(config_entry, confirmed=("tolerance",))
    assert registry.skipped == (SkippedPosition(None, "a", [1]),)
    # Any group of the zone does.
    await _write(config_entry, zone="a", confirmed=("base_lead",))

    assert list(registry.skipped) == []
    assert registry.state.version == 4
    await _reload(hass, config_entry)
    assert _registry(config_entry).skipped == ()


async def test_damaged_zone_value_reads_the_value_of_the_home(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A damaged own value of a zone does not put the default over the home."""
    _add_zones(hass, config_entry, "a")
    _put(
        hass,
        _data(
            home={"tolerance": _position(0.7)},
            zones={"a": {"tolerance": _position(5.0)}},
        ),
    )

    await _setup(hass, config_entry)

    assert _registry(config_entry).state.value("tolerance", "a") == 0.7
    assert _registry(config_entry).skipped == (
        SkippedPosition("tolerance", "a", _position(5.0)),
    )


async def test_damaged_home_value_leaving_zones_out_of_range_blocks_nothing_else(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Other parameters and the repair of one zone still pass."""
    _add_zones(hass, config_entry, "a", "b")
    zone = {"heating_time": _position(bounds=[30.0, 45.0])}
    _put(
        hass,
        _data(home={"heating_time": _position("x")}, zones={"a": zone, "b": zone}),
    )
    await _setup(hass, config_entry)

    assert await _write(config_entry, ValueEdit("tolerance", 0.7)) is None
    assert await _write(config_entry, ValueEdit("heating_time", 35.0), zone="a") is None

    broken = violations(_registry(config_entry).state, SETPOINT, ("a", "b"))
    assert [(item.reason, item.zone_id) for item in broken] == [
        (RuleFault.OUT_OF_RANGE, "b")
    ]


# --- The list of damaged positions --------------------------------------------------


async def test_damaged_position_stays_on_the_list_through_other_changes(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Only an approval by the administrator takes a position off."""
    _add_zones(hass, config_entry, "a", "b")
    _put(
        hass,
        _data(
            home={"heating_time": _position("x")},
            zones={"a": {"base_hysteresis": _position("x")}, "b": {}},
        ),
    )
    await _setup(hass, config_entry)
    skipped = _registry(config_entry).skipped
    # The zones are read before the home.
    assert [(item.key, item.zone_id) for item in skipped] == [
        ("base_hysteresis", "a"),
        ("heating_time", None),
    ]

    await _write(config_entry, ValueEdit("tolerance", 0.7), confirmed=("tolerance",))
    # No learned write approves, not even one of the damaged parameter itself.
    assert await _learn(config_entry, "prediction_horizon", 80.0) is None
    assert await _learn(config_entry, "heating_time", 25.0) is None
    await _write(config_entry, ValueEdit("tolerance", 0.8), zone="b")
    assert hass.config_entries.async_remove_subentry(config_entry, "b")
    await hass.async_block_till_done()

    assert _registry(config_entry).skipped == skipped


async def test_approval_without_a_change_takes_the_parameter_off_the_list(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The group of the parameter has to be submitted in the place it is damaged."""
    _add_zones(hass, config_entry, "a")
    _put(hass, _data(home={"safety_limit": _position("x")}))
    await _setup(hass, config_entry)
    entry = SkippedPosition("safety_limit", None, _position("x"))
    registry = _registry(config_entry)

    await _write(config_entry, confirmed=("tolerance", "offset_lower"))
    await _write(config_entry, zone="a", confirmed=("safety_limit",))
    refused = await _write(
        config_entry,
        ValueEdit("safety_limit", 23.0),
        confirmed=("safety_limit",),
    )
    assert isinstance(refused, Rejection)
    assert registry.skipped == (entry,)

    await _write(config_entry, confirmed=("safety_limit", "min_pulse"))

    assert list(registry.skipped) == []
    # Taking a position off changes no value.
    assert registry.state.version == 4
    assert _file(hass)["skipped"] == []
    await _reload(hass, config_entry)
    assert _registry(config_entry).skipped == ()


async def test_new_damage_of_a_listed_position_replaces_its_entry(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A position is listed once, with what was damaged last."""
    old: dict[str, object] = {"key": "tolerance", "zone_id": None, "raw": "old"}
    _put(hass, _data(home={"tolerance": _position("new")}, skipped=[old]))

    await _setup(hass, config_entry)

    assert _registry(config_entry).skipped == (
        SkippedPosition("tolerance", None, _position("new")),
    )


async def test_new_damage_keeps_the_other_positions_of_the_list(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A position nobody has approved yet stays when another one is damaged."""
    old: dict[str, object] = {"key": "safety_limit", "zone_id": None, "raw": "old"}
    _put(hass, _data(home={"tolerance": _position("new")}, skipped=[old]))

    await _setup(hass, config_entry)

    expected = {"safety_limit", "tolerance"}
    assert {item.key for item in _registry(config_entry).skipped} == expected
    await _reload(hass, config_entry)
    assert {item.key for item in _registry(config_entry).skipped} == expected


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param("text", id="not-a-list"),
        # Unlike text, a number cannot be gone through.
        pytest.param(5, id="number"),
        # Unlike a number, a list cannot be a key of a mapping.
        pytest.param(
            [{"key": "tolerance", "zone_id": [], "raw": 1}], id="list-as-the-zone"
        ),
        pytest.param(
            [
                1,
                {"key": "no_such_parameter", "zone_id": None, "raw": 1},
                {"key": "cycle_interval", "zone_id": "a", "raw": 1},
                {"key": None, "zone_id": None, "raw": 1},
                {"key": "tolerance", "zone_id": 5, "raw": 1},
                {"key": 5, "zone_id": None, "raw": 1},
            ],
            id="entries-no-form-could-take-off",
        ),
    ],
)
async def test_damaged_list_of_damaged_positions_does_not_stop_the_start(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    stored: object,
) -> None:
    """Such entries are dropped."""
    _add_zones(hass, config_entry, "a")
    _put(hass, _data(skipped=stored))

    await _setup(hass, config_entry)

    assert _registry(config_entry).skipped == ()
    assert _registry(config_entry).state.registry_id == "stored-1"


async def test_damaged_name_of_a_replaced_file_is_no_report(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Only a name can say which file was set aside."""
    _put(hass, _data(rebuilt_from=5))

    await _setup(hass, config_entry)

    assert _registry(config_entry).rebuilt_from is None
    assert _registry(config_entry).state.registry_id == "stored-1"


# --- A file that holds no registry --------------------------------------------------


def _without(section: str) -> str:
    data = _data()
    del data[section]
    return _envelope(data)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("{}", id="empty-object"),
        pytest.param("[]", id="list"),
        pytest.param("null", id="null"),
        pytest.param('"text"', id="text"),
        pytest.param('{"data": {}}', id="no-envelope-version"),
        pytest.param('{"version": 1}', id="no-data"),
        pytest.param('{"version": "1", "data": {}}', id="version-as-text"),
        pytest.param('{"version": 0, "data": {}}', id="version-zero"),
        pytest.param(_envelope(None), id="data-null"),
        pytest.param(_envelope([]), id="data-list"),
        pytest.param(_without("registry_id"), id="no-identifier"),
        pytest.param(_envelope(_data(registry_id="")), id="empty-identifier"),
        pytest.param(_without("version"), id="no-registry-version"),
        pytest.param(_without("home"), id="no-home"),
        pytest.param(_without("zones"), id="no-zones"),
        pytest.param(_envelope(_data(version=-1)), id="negative-version"),
    ],
)
async def test_file_with_no_registry_is_set_aside_and_reported_until_approved(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    content: str,
) -> None:
    """The regulator starts with the defaults and keeps the old file."""
    _put_text(hass, content)

    await _setup(hass, config_entry)

    aside = _aside(hass)
    assert list(aside.values()) == [content]
    name = next(iter(aside))
    registry = _registry(config_entry)
    state = registry.state
    assert registry.rebuilt_from == name
    assert state.registry_id != "stored-1"
    assert (state.version, state.home, state.zones) == (0, {}, {})
    data = _file(hass)
    assert (data["version"], data["home"], data["zones"]) == (0, {}, {})
    assert data["rebuilt_from"] == name

    await _reload(hass, config_entry)

    assert _registry(config_entry).rebuilt_from == name
    assert _registry(config_entry).state.registry_id == state.registry_id
    assert _aside(hass) == {name: content}


async def test_damaged_file_is_reported_again_until_a_new_one_is_written(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry, disk: _Disk
) -> None:
    """With a full disk the damaged file stays, so the next start finds it again."""
    _put_text(hass, "[]")
    disk.full = True

    await _setup(hass, config_entry)

    assert _registry(config_entry).rebuilt_from in _aside(hass)
    assert _text(hass) == "[]"

    disk.full = False
    await _reload(hass, config_entry)

    name = _registry(config_entry).rebuilt_from
    assert name in _aside(hass)
    assert set(_aside(hass).values()) == {"[]"}
    assert _file(hass)["rebuilt_from"] == name
    await _reload(hass, config_entry)
    assert _registry(config_entry).rebuilt_from == name


@pytest.mark.parametrize("code", [errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS])
async def test_damaged_file_is_renamed_where_the_file_system_has_no_hard_links(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
    code: int,
) -> None:
    """Such a disk does not stop the start, and the damaged file is kept."""

    def _refuse(path: Path, target: Path) -> None:
        raise OSError(code, "No hard links here")

    _put_text(hass, "[]")
    monkeypatch.setattr(Path, "hardlink_to", _refuse)

    await _setup(hass, config_entry)

    name = _registry(config_entry).rebuilt_from
    assert name is not None
    assert _aside(hass) == {name: "[]"}
    assert _file(hass)["rebuilt_from"] == name


async def test_damaged_file_stays_in_place_when_the_disk_refuses_its_second_name(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rename would lose the report if the new file could not be written either."""

    def _refuse(path: Path, target: Path) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    _put_text(hass, "[]")
    monkeypatch.setattr(Path, "hardlink_to", _refuse)

    assert await hass.config_entries.async_setup(config_entry.entry_id) is False
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert _text(hass) == "[]"
    assert _aside(hass) == {}


async def test_only_an_approval_of_the_home_ends_the_report_of_a_rebuilt_file(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A zone group and a write nobody approved leave the report."""
    _add_zones(hass, config_entry, "a")
    _put_text(hass, "[]")
    await _setup(hass, config_entry)
    registry = _registry(config_entry)
    name = registry.rebuilt_from
    assert name is not None

    await _write(config_entry, zone="a", confirmed=("tolerance",))
    await _write(config_entry, ValueEdit("offset_lower", -0.5), source=Source.MIGRATION)
    assert await _learn(config_entry, "heating_time", 25.0) is None
    assert registry.rebuilt_from == name

    await _write(config_entry, confirmed=("tolerance",))

    assert registry.rebuilt_from is None
    await _reload(hass, config_entry)
    assert _registry(config_entry).rebuilt_from is None


async def test_file_that_is_no_json_is_replaced_without_a_report_of_our_own(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Home Assistant moves it aside and reports it itself."""
    _put_text(hass, '{"version": 1, "data": {')

    await _setup(hass, config_entry)

    assert list(_aside(hass).values()) == ['{"version": 1, "data": {']
    assert _registry(config_entry).rebuilt_from is None
    assert _registry(config_entry).state.version == 0
    assert _file(hass)["registry_id"] == _registry(config_entry).state.registry_id


# --- A file that cannot be read -----------------------------------------------------


async def test_file_of_a_newer_version_stops_the_start_and_stays(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The setup fails with its own message and does not touch the file."""
    content = _envelope(_data(), version=2)
    _put_text(hass, content)

    assert await hass.config_entries.async_setup(config_entry.entry_id) is False
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert config_entry.error_reason_translation_key == "newer_parameter_file"
    assert config_entry.reason == (
        f"The parameter file {_path(hass)} has format version 2, but this version of "
        "Predictive Regulator reads version 1. Update the integration. The file was "
        "not changed"
    )
    assert _text(hass) == content
    assert _aside(hass) == {}


async def test_unreadable_file_makes_home_assistant_retry(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A failure of the disk is no damage: nothing is replaced."""
    # A directory in place of the file gives the read a real OSError.
    _make_directory(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id) is False
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert config_entry.error_reason_translation_key == "parameter_file_error"
    assert _is_directory(hass)
    assert _aside(hass) == {}


async def test_damaged_file_that_cannot_be_set_aside_makes_home_assistant_retry(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file is not replaced while there is no copy of it under another name."""

    def _refuse(path: Path, target: Path) -> None:
        raise PermissionError(13, "Permission denied")

    _put_text(hass, "[]")
    # Both ways to give the file another name.
    monkeypatch.setattr(Path, "rename", _refuse)
    monkeypatch.setattr(Path, "hardlink_to", _refuse)

    assert await hass.config_entries.async_setup(config_entry.entry_id) is False
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert config_entry.reason == (
        f"The parameter file {_path(hass)} cannot be read or written: [Errno 13] "
        "Permission denied. Home Assistant tries again later"
    )
    assert _text(hass) == "[]"
    assert _aside(hass) == {}


# --- Removed zones ------------------------------------------------------------------


async def test_removing_a_zone_of_a_loaded_entry_drops_its_values(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The reload after the removal cleans up; the other zone keeps its values."""
    _add_zones(hass, config_entry, "a", "b")
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.7), zone="a")
    await _write(config_entry, ValueEdit("tolerance", 0.8), zone="b")

    assert hass.config_entries.async_remove_subentry(config_entry, "a")
    await hass.async_block_till_done()

    state = _registry(config_entry).state
    assert list(state.zones) == ["b"]
    assert state.version == 3
    last = state.history[-1]
    assert (last.key, last.zone_id, last.old_value) == ("tolerance", "a", 0.7)
    assert last.source is Source.ZONE_REMOVED
    assert list(cast("dict[str, object]", _file(hass)["zones"])) == ["b"]


async def test_zone_removed_while_not_loaded_loses_its_values_at_the_next_start(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """No listener saw the removal."""
    _add_zones(hass, config_entry, "a")
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.7), zone="a")
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_remove_subentry(config_entry, "a")

    await _setup(hass, config_entry)

    assert _registry(config_entry).state.zones == {}
    assert _file(hass)["zones"] == {}


async def test_removed_zone_leaves_the_list_of_damaged_positions(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A lost zone and a damaged value go with their zone."""
    _add_zones(hass, config_entry, "a", "b")
    _put(
        hass,
        _data(
            home={"min_pulse": _position("x")},
            zones={"a": "broken", "b": {"tolerance": _position("x")}},
        ),
    )
    await _setup(hass, config_entry)
    assert len(_registry(config_entry).skipped) == 3

    assert hass.config_entries.async_remove_subentry(config_entry, "a")
    await hass.async_block_till_done()
    assert hass.config_entries.async_remove_subentry(config_entry, "b")
    await hass.async_block_till_done()

    assert _registry(config_entry).skipped == (
        SkippedPosition("min_pulse", None, _position("x")),
    )
    # Neither zone had a readable position, so their removal is no new version.
    assert _registry(config_entry).state.version == 4


async def test_damage_and_a_zone_removed_earlier_are_two_versions_of_one_start(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The damage is recorded before the zones are cleaned up."""
    _put(
        hass,
        _data(
            home={"min_pulse": _position("x")},
            zones={"gone": {"tolerance": _position(0.7), "base_lead": _position("x")}},
        ),
    )

    await _setup(hass, config_entry)

    state = _registry(config_entry).state
    assert [(item.version, item.zone_id, item.source) for item in state.history] == [
        (4, "gone", Source.DAMAGED),
        (4, None, Source.DAMAGED),
        (5, "gone", Source.ZONE_REMOVED),
    ]
    assert state.zones == {}
    assert [item.zone_id for item in _registry(config_entry).skipped] == [None]


async def test_zone_without_a_circuit_keeps_its_values(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """The model leaves the zone out, but it is still an item of the entry."""
    _add_zones(hass, config_entry, "a")
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.7), zone="a")

    assert hass.config_entries.async_remove_subentry(config_entry, "circuit")
    await hass.async_block_till_done()

    assert config_entry.runtime_data.model.zones == ()
    assert _registry(config_entry).state.value("tolerance", "a") == 0.7
    assert _registry(config_entry).state.version == 1


# --- Removing the entry -------------------------------------------------------------


async def test_removing_the_entry_deletes_the_file_and_a_new_one_starts_anew(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    add_entry: AddEntry,
) -> None:
    """Nothing of the removed regulator reaches the next one."""
    await _setup(hass, config_entry)
    await _write(config_entry, ValueEdit("tolerance", 0.7))
    identifier = _registry(config_entry).state.registry_id

    await cast(
        "Coroutine[object, object, object]",
        hass.config_entries.async_remove(config_entry.entry_id),
    )
    await hass.async_block_till_done()

    assert not _exists(hass)

    entry = add_entry({})
    await _setup(hass, entry)

    state = _registry(entry).state
    assert state.registry_id != identifier
    assert (state.version, state.value("tolerance")) == (0, 0.5)
