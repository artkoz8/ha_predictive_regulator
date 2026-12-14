"""Setup, control cycle, unload and the Home Assistant version check."""

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from homeassistant import const as ha_const
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.predictive_regulator import async_setup
from custom_components.predictive_regulator.const import (
    CYCLE_INTERVAL,
    DOMAIN,
    ISSUE_UNSUPPORTED_HA_VERSION,
    MIN_HA_VERSION,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry


async def _advance(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta
) -> None:
    """Move the clock forward and let Home Assistant run what became due."""
    freezer.tick(delta)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def _domain_issue_ids(hass: HomeAssistant) -> list[str]:
    """Return ids of all issues of the domain in the issue registry."""
    registry = ir.async_get(hass)
    return sorted(issue_id for domain, issue_id in registry.issues if domain == DOMAIN)


async def test_setup_entry_loads_with_fresh_runtime_data(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A set up entry is loaded, its state is in runtime_data and nothing ran yet."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.runtime_data.cycle_count == 0
    assert config_entry.runtime_data.last_cycle_at is None
    assert _domain_issue_ids(hass) == []


async def test_cycle_runs_once_per_interval(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """No run before the interval, one at it, three after three intervals."""
    assert timedelta(minutes=5) == CYCLE_INTERVAL
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    runtime = config_entry.runtime_data

    await _advance(hass, freezer, CYCLE_INTERVAL - timedelta(seconds=1))
    assert runtime.cycle_count == 0
    assert runtime.last_cycle_at is None

    await _advance(hass, freezer, timedelta(seconds=1))
    assert runtime.cycle_count == 1
    assert runtime.last_cycle_at == dt_util.utcnow()

    await _advance(hass, freezer, CYCLE_INTERVAL)
    await _advance(hass, freezer, CYCLE_INTERVAL)
    assert runtime.cycle_count == 3
    assert runtime.last_cycle_at == dt_util.utcnow()


async def test_no_entities_and_no_issue_after_cycle(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The integration creates no entities or states, also after a cycle ran."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    await _advance(hass, freezer, CYCLE_INTERVAL)
    assert config_entry.runtime_data.cycle_count == 1

    entity_registry = er.async_get(hass)
    assert (
        er.async_entries_for_config_entry(entity_registry, config_entry.entry_id) == []
    )
    assert [
        entry.entity_id
        for entry in entity_registry.entities.values()
        if entry.platform == DOMAIN
    ] == []
    assert hass.states.async_entity_ids() == []


async def test_unload_stops_cycle_and_drops_runtime_data(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """After unload the cycle no longer runs and runtime_data is gone."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    runtime = config_entry.runtime_data
    await _advance(hass, freezer, CYCLE_INTERVAL)
    assert runtime.cycle_count == 1

    assert await hass.config_entries.async_unload(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.NOT_LOADED
    assert not hasattr(config_entry, "runtime_data")
    for _ in range(3):
        await _advance(hass, freezer, CYCLE_INTERVAL)
    assert runtime.cycle_count == 1


async def test_reload_starts_new_counter_with_single_timer(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A reload starts from zero and the timer of the old entry no longer runs."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    old_runtime = config_entry.runtime_data
    await _advance(hass, freezer, CYCLE_INTERVAL)
    assert old_runtime.cycle_count == 1

    assert await hass.config_entries.async_reload(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    new_runtime = config_entry.runtime_data
    assert new_runtime is not old_runtime
    assert new_runtime.cycle_count == 0

    await _advance(hass, freezer, CYCLE_INTERVAL)
    assert new_runtime.cycle_count == 1
    assert old_runtime.cycle_count == 1


@pytest.mark.parametrize(
    "running_version",
    [
        # Production at the time of writing.
        "2026.10.4",
        # A beta of the minimum release.
        "2026.12.0b1",
        # Newer than the minimum when compared as text.
        "2026.9.5",
    ],
)
async def test_too_old_ha_does_not_start_and_reports_issue(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    running_version: str,
) -> None:
    """On an older HA the domain fails, the entry does not load and no cycle runs."""
    monkeypatch.setattr(ha_const, "__version__", running_version)

    assert await hass.config_entries.async_setup(config_entry.entry_id) is False
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.NOT_LOADED
    assert DOMAIN not in hass.config.components
    assert not hasattr(config_entry, "runtime_data")

    error_messages = [
        record.getMessage()
        for record in caplog.records
        if record.levelname == "ERROR"
        and record.name == "custom_components.predictive_regulator"
    ]
    assert error_messages == [
        f"Home Assistant {running_version} is older than {MIN_HA_VERSION}, the "
        "minimum version of this integration; the integration does not start"
    ]

    assert _domain_issue_ids(hass) == [ISSUE_UNSUPPORTED_HA_VERSION]
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.ERROR
    assert issue.is_fixable is False
    assert issue.is_persistent is False
    assert issue.translation_key == ISSUE_UNSUPPORTED_HA_VERSION
    assert issue.translation_placeholders == {
        "required_version": "2026.12.0",
        "current_version": running_version,
    }

    await _advance(hass, freezer, CYCLE_INTERVAL)
    assert not hasattr(config_entry, "runtime_data")


@pytest.mark.parametrize("running_version", ["2026.12.0", "2026.12.10"])
async def test_minimum_or_newer_ha_starts(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
    running_version: str,
) -> None:
    """The minimum version itself and later patch releases start the entry."""
    monkeypatch.setattr(ha_const, "__version__", running_version)

    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert _domain_issue_ids(hass) == []


@pytest.mark.parametrize("ignored", [False, True])
async def test_successful_start_deletes_earlier_issue(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    ignored: bool,
) -> None:
    """An issue left by an older HA is deleted on start, also when it was ignored."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_UNSUPPORTED_HA_VERSION,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=ISSUE_UNSUPPORTED_HA_VERSION,
        translation_placeholders={
            "required_version": MIN_HA_VERSION,
            "current_version": "2026.10.4",
        },
    )
    if ignored:
        ir.async_ignore_issue(hass, DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION, True)
        issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION)
        assert issue is not None
        assert issue.dismissed_version == ha_const.__version__
    assert _domain_issue_ids(hass) == [ISSUE_UNSUPPORTED_HA_VERSION]

    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION) is None
    )
    assert _domain_issue_ids(hass) == []


async def test_repeated_version_check_keeps_one_issue(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two failed checks, as after two restarts, leave a single issue."""
    monkeypatch.setattr(ha_const, "__version__", "2026.10.4")
    # HA remembers a failed domain setup within one instance, so the test calls the
    # hook that HA calls once per start.
    assert await async_setup(hass, {}) is False
    monkeypatch.setattr(ha_const, "__version__", "2026.11.0")
    assert await async_setup(hass, {}) is False

    assert _domain_issue_ids(hass) == [ISSUE_UNSUPPORTED_HA_VERSION]
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_UNSUPPORTED_HA_VERSION)
    assert issue is not None
    assert issue.translation_placeholders == {
        "required_version": "2026.12.0",
        "current_version": "2026.11.0",
    }
