"""Migration of the entry: the offset moves from the options to the registry.

The storage fixture of Home Assistant keeps data in memory and cannot fail the way a
disk does, so these tests read and write real files in a temporary config directory.
"""

import errno
import json
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.predictive_regulator.const import CONF_SETPOINT, DOMAIN
from custom_components.predictive_regulator.registry import Source

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from custom_components.predictive_regulator.registry import RegistryState

KEY = "predictive_regulator.parameters"
OFFSETS: dict[str, object] = {"offset_lower": -0.5, "offset_upper": 1.5}
OLD_OPTIONS: dict[str, object] = {CONF_SETPOINT: 21.0, **OFFSETS}


@pytest.fixture()
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Give each test its own, empty .storage directory."""
    return hass_tmp_config_dir


@pytest.fixture()
def hass_storage() -> dict[str, object]:
    """Leave the storage of Home Assistant unmocked."""
    return {}


class _Disk:
    """The last step of a write of the parameter file, which a test can break."""

    def __init__(self) -> None:
        # None writes; "full" fails; "lost" writes nothing and says nothing;
        # "directory" leaves a directory where the file should be.
        self.fault: str | None = None

    def replace(self, source: str, target: str) -> None:
        """Put the written temporary file in place of the target."""
        fault = self.fault if Path(target).name == KEY else None
        if fault == "full":
            raise OSError(errno.ENOSPC, "No space left on device")
        if fault == "lost":
            return
        if fault == "directory":
            Path(target).mkdir(exist_ok=True)
            return
        Path(source).replace(target)


@pytest.fixture()
def disk(monkeypatch: pytest.MonkeyPatch) -> _Disk:
    """Control the library Home Assistant writes its storage files with."""
    controlled = _Disk()
    monkeypatch.setattr("atomicwrites.replace_atomic", controlled.replace)
    return controlled


def _old_entry(
    hass: HomeAssistant, options: dict[str, object], minor_version: int = 1
) -> PredictiveRegulatorConfigEntry:
    """Add an entry as an earlier version of the integration stored it."""
    # Typed variables: a dict literal would be inferred as dict[Any, Any].
    data: dict[str, object] = {}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Predictive Regulator",
        data=data,
        options=options,
        minor_version=minor_version,
    )
    entry.add_to_hass(hass)
    result: PredictiveRegulatorConfigEntry = entry
    return result


async def _setup(hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


def _options(entry: PredictiveRegulatorConfigEntry) -> dict[str, object]:
    return dict(cast("dict[str, object]", entry.options))


def _state(entry: PredictiveRegulatorConfigEntry) -> RegistryState:
    return entry.runtime_data.parameters.state


def _home_values(entry: PredictiveRegulatorConfigEntry) -> dict[str, float | None]:
    return {key: position.value for key, position in _state(entry).home.items()}


def _path(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(".storage", KEY))


def _put(hass: HomeAssistant, data: object, version: int = 1) -> None:
    """Write the registry file as Home Assistant stores it."""
    envelope = {"version": version, "minor_version": 1, "key": KEY, "data": data}
    path = _path(hass)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(envelope), encoding="utf-8")


def _empty_registry() -> dict[str, object]:
    home: dict[str, object] = {}
    zones: dict[str, object] = {}
    return {"registry_id": "before", "version": 0, "home": home, "zones": zones}


def _text(hass: HomeAssistant) -> str:
    return _path(hass).read_text(encoding="utf-8")


def _stored_home(hass: HomeAssistant) -> dict[str, dict[str, object]]:
    envelope = cast("dict[str, dict[str, object]]", json.loads(_text(hass)))
    return cast("dict[str, dict[str, object]]", envelope["data"]["home"])


def _assert_waits_for_a_retry(
    entry: PredictiveRegulatorConfigEntry, options: dict[str, object]
) -> None:
    """The entry is as it was, and Home Assistant tries again."""
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "parameter_file_error"
    assert entry.minor_version == 1
    assert _options(entry) == options


async def test_offset_moves_to_the_parameters_of_the_home(
    hass: HomeAssistant,
) -> None:
    """The values stay, marked as moved; the options keep the setpoint only."""
    entry = _old_entry(hass, OLD_OPTIONS)

    await _setup(hass, entry)

    assert entry.minor_version == 2
    assert _options(entry) == {CONF_SETPOINT: 21.0}
    assert entry.runtime_data.model.settings.setpoint == 21.0
    state = _state(entry)
    assert _home_values(entry) == {"offset_lower": -0.5, "offset_upper": 1.5}
    assert state.value_source("offset_lower") is Source.MIGRATION
    assert state.value_source("offset_upper") is Source.MIGRATION
    assert {(record.key, record.source) for record in state.history} == {
        ("offset_lower", Source.MIGRATION),
        ("offset_upper", Source.MIGRATION),
    }
    assert state.version == 1
    assert state.zones == {}
    stored = await hass.async_add_executor_job(_stored_home, hass)
    assert {
        key: (position["value"], position["value_source"])
        for key, position in stored.items()
    } == {"offset_lower": (-0.5, "migration"), "offset_upper": (1.5, "migration")}


@pytest.mark.parametrize(
    ("options", "values"),
    [
        pytest.param({}, {}, id="no options"),
        # A value equal to the default is no deviation, so nothing is stored for it.
        pytest.param({"offset_lower": -1.0, "offset_upper": 1.0}, {}, id="defaults"),
        pytest.param({"offset_lower": -0.5}, {"offset_lower": -0.5}, id="lower only"),
        pytest.param({"offset_upper": 1.5}, {"offset_upper": 1.5}, id="upper only"),
        pytest.param(
            {"offset_lower": 0.0, "offset_upper": 0.0},
            {"offset_lower": 0.0, "offset_upper": 0.0},
            id="switched off",
        ),
    ],
)
async def test_stored_offset_is_the_one_in_force_afterwards(
    hass: HomeAssistant, options: dict[str, object], values: dict[str, float]
) -> None:
    """A bound that was not stored keeps its default."""
    entry = _old_entry(hass, options)

    await _setup(hass, entry)

    assert entry.minor_version == 2
    assert _options(entry) == {}
    assert _home_values(entry) == values


@pytest.mark.parametrize(
    ("options", "values", "kept", "damaged"),
    [
        pytest.param(
            {"offset_lower": 0.5, "offset_upper": 1.5},
            {"offset_upper": 1.5},
            {},
            "offset_lower",
            id="lower damaged",
        ),
        pytest.param(
            {"offset_lower": -0.5, "offset_upper": "warm"},
            {"offset_lower": -0.5},
            {},
            "offset_upper",
            id="upper damaged",
        ),
        pytest.param(
            {"offset_lower": -0.5, "offset_upper": 1.55},
            {"offset_lower": -0.5},
            {},
            "offset_upper",
            id="upper off the step",
        ),
    ],
)
async def test_damaged_bound_takes_its_default_and_the_other_one_moves(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    options: dict[str, object],
    values: dict[str, float],
    kept: dict[str, object],
    damaged: str,
) -> None:
    """The log names the bound that was lost."""
    entry = _old_entry(hass, options)

    await _setup(hass, entry)

    assert _home_values(entry) == values
    assert _options(entry) == kept
    assert f"The stored {damaged}" in caplog.text


async def test_damaged_setpoint_does_not_stop_the_offset(
    hass: HomeAssistant,
) -> None:
    """The setpoint stays as it is and is reported as before."""
    options: dict[str, object] = {CONF_SETPOINT: 99.0, **OFFSETS}
    entry = _old_entry(hass, options)

    await _setup(hass, entry)

    assert _home_values(entry) == {"offset_lower": -0.5, "offset_upper": 1.5}
    assert _options(entry) == {CONF_SETPOINT: 99.0}
    assert ir.async_get(hass).async_get_issue(DOMAIN, "item_settings") is not None


async def test_migration_run_again_changes_nothing(hass: HomeAssistant) -> None:
    """The same offset written twice is one version of the registry."""
    entry = _old_entry(hass, OLD_OPTIONS)
    await _setup(hass, entry)
    before = _state(entry)

    assert hass.config_entries.async_update_entry(
        entry, options=OLD_OPTIONS, minor_version=1
    )
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert entry.minor_version == 2
    assert _options(entry) == {CONF_SETPOINT: 21.0}
    assert _state(entry).version == before.version
    assert _home_values(entry) == {"offset_lower": -0.5, "offset_upper": 1.5}


async def test_failed_write_keeps_the_options_and_the_retry_moves_them(
    hass: HomeAssistant, disk: _Disk
) -> None:
    """Nothing is lost between the two."""
    entry = _old_entry(hass, OLD_OPTIONS)
    disk.fault = "full"

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    _assert_waits_for_a_retry(entry, OLD_OPTIONS)

    disk.fault = None
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=10))
    await hass.async_block_till_done(wait_background_tasks=True)

    assert entry.state is ConfigEntryState.LOADED
    assert entry.minor_version == 2
    assert _options(entry) == {CONF_SETPOINT: 21.0}
    assert _home_values(entry) == {"offset_lower": -0.5, "offset_upper": 1.5}


@pytest.mark.parametrize("file_before", [False, True])
async def test_write_lost_without_an_error_keeps_the_options(
    hass: HomeAssistant, disk: _Disk, file_before: bool
) -> None:
    """Only reading the file again tells that the values are not there."""
    if file_before:
        await hass.async_add_executor_job(_put, hass, _empty_registry())
    entry = _old_entry(hass, OLD_OPTIONS)
    disk.fault = "lost"

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    _assert_waits_for_a_retry(entry, OLD_OPTIONS)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_file_that_cannot_be_read_back_keeps_the_options(
    hass: HomeAssistant, disk: _Disk
) -> None:
    """A disk error of the second read is one to try again after."""
    entry = _old_entry(hass, OLD_OPTIONS)
    disk.fault = "directory"

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    _assert_waits_for_a_retry(entry, OLD_OPTIONS)
    placeholders = cast(
        "dict[str, str] | None", entry.error_reason_translation_placeholders
    )
    assert placeholders is not None
    assert placeholders["error"] != "the file does not hold what was written"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_file_that_cannot_be_read_keeps_the_options(
    hass: HomeAssistant,
) -> None:
    """A directory in place of the file gives the read a real error."""
    await hass.async_add_executor_job(lambda: _path(hass).mkdir(parents=True))
    entry = _old_entry(hass, OLD_OPTIONS)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    _assert_waits_for_a_retry(entry, OLD_OPTIONS)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_file_of_a_newer_version_stops_the_migration_and_stays(
    hass: HomeAssistant,
) -> None:
    """Trying again would change nothing."""
    await hass.async_add_executor_job(_put, hass, _empty_registry(), 2)
    before = await hass.async_add_executor_job(_text, hass)
    entry = _old_entry(hass, OLD_OPTIONS)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert entry.error_reason_translation_key == "newer_parameter_file"
    assert entry.minor_version == 1
    assert _options(entry) == OLD_OPTIONS
    assert await hass.async_add_executor_job(_text, hass) == before


async def test_broken_file_found_by_the_migration_is_replaced_and_reported(
    hass: HomeAssistant,
) -> None:
    """The new registry takes the offset and remembers the file it replaced."""
    await hass.async_add_executor_job(_put, hass, {"nonsense": 1})
    entry = _old_entry(hass, OLD_OPTIONS)

    await _setup(hass, entry)

    assert _home_values(entry) == {"offset_lower": -0.5, "offset_upper": 1.5}
    rebuilt_from = entry.runtime_data.parameters.rebuilt_from
    assert rebuilt_from is not None
    assert rebuilt_from.startswith(f"{KEY}.corrupt.")


@pytest.mark.parametrize(
    "content",
    [
        pytest.param('{"nonsense": 1}', id="no-version"),
        pytest.param('{"version": "1", "data": {}}', id="version-as-text"),
        pytest.param('{"version": 0, "data": {}}', id="version-0"),
    ],
)
async def test_broken_file_that_cannot_be_replaced_keeps_the_options(
    hass: HomeAssistant, disk: _Disk, content: str
) -> None:
    """The second read finds a file that is none of the storage of Home Assistant."""

    def _write() -> None:
        path = _path(hass)
        path.parent.mkdir(exist_ok=True)
        path.write_text(content, encoding="utf-8")

    await hass.async_add_executor_job(_write)
    entry = _old_entry(hass, OLD_OPTIONS)
    disk.fault = "full"

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    _assert_waits_for_a_retry(entry, OLD_OPTIONS)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_entry_of_a_newer_minor_version_is_left_alone(
    hass: HomeAssistant,
) -> None:
    """A newer integration decides what its options mean."""
    entry = _old_entry(hass, OLD_OPTIONS, minor_version=3)

    await _setup(hass, entry)

    assert entry.minor_version == 3
    assert _options(entry) == OLD_OPTIONS
    assert _home_values(entry) == {}


async def test_new_entry_has_the_current_version(
    hass: HomeAssistant, disk: _Disk
) -> None:
    """So its first start moves nothing and needs no working disk."""
    disk.fault = "full"
    flow = hass.config_entries.flow
    await flow.async_init(DOMAIN, context={"source": SOURCE_USER})  # type: ignore[misc]  # Any from HA API: FlowManager.async_init(...) -> ConfigFlowResult, data: Mapping[str, Any]
    await hass.async_block_till_done()

    entry = cast(
        "Callable[[str], list[PredictiveRegulatorConfigEntry]]",
        hass.config_entries.async_entries,
    )(DOMAIN)[0]
    assert entry.minor_version == 2
    assert entry.state is ConfigEntryState.LOADED
