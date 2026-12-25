"""Setup, control cycle, unload and the Home Assistant version check."""

from datetime import timedelta
from types import MappingProxyType
from typing import TYPE_CHECKING, TypedDict, cast

import pytest
from homeassistant import const as ha_const
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components import predictive_regulator as integration
from custom_components.predictive_regulator import async_setup, schema
from custom_components.predictive_regulator.const import (
    CONF_SETPOINT,
    DOMAIN,
    ISSUE_UNSUPPORTED_HA_VERSION,
    MIN_HA_VERSION,
    SERVICE_SET_SETPOINT,
)
from custom_components.predictive_regulator.models import (
    SETTINGS_ITEM_ID,
    Exclusion,
    ExclusionReason,
    InstallationModel,
    ItemKind,
    RegulatorSettings,
)
from custom_components.predictive_regulator.parameter_store import ParameterRegistry
from custom_components.predictive_regulator.parameters import PARAMETERS
from custom_components.predictive_regulator.registry import ValueEdit

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine

    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry

# The interval of the cycle of an entry with no own parameters.
CYCLE = timedelta(minutes=PARAMETERS["cycle_interval"].default)


class FlowOutcome(TypedDict, total=False):
    """Fields of a flow result the tests read, typed without Any."""

    type: FlowResultType
    flow_id: str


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


def _update_listener_count(entry: PredictiveRegulatorConfigEntry) -> int:
    """Return how many update listeners the entry has."""
    return len(cast("list[object]", entry.update_listeners))


async def _store_options_with_flow(
    hass: HomeAssistant, entry_id: str, user_input: dict[str, object]
) -> None:
    """Store a setpoint the way the UI does, through the options flow of the entry."""
    options = hass.config_entries.options
    menu = await cast(
        "Coroutine[object, object, FlowOutcome]", options.async_init(entry_id)
    )
    assert "flow_id" in menu
    step: dict[str, object] = {"next_step_id": "setpoint"}
    form = await cast(
        "Coroutine[object, object, FlowOutcome]",
        options.async_configure(menu["flow_id"], step),
    )
    assert "flow_id" in form
    result = await cast(
        "Coroutine[object, object, FlowOutcome]",
        options.async_configure(form["flow_id"], user_input),
    )
    assert "type" in result
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_setup_builds_model_from_stored_options(
    hass: HomeAssistant, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """The model in runtime_data holds the stored settings and no exclusion."""
    assert await hass.config_entries.async_setup(config_entry_with_options.entry_id)
    await hass.async_block_till_done()

    assert config_entry_with_options.runtime_data.model == InstallationModel(
        settings=RegulatorSettings(setpoint=21.0)
    )


async def test_damaged_options_load_entry_with_defaults_and_exclusion(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
) -> None:
    """A stored value of the wrong type does not stop the setup of the entry."""
    entry = add_entry({CONF_SETPOINT: "warm"})

    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.model == InstallationModel(
        settings=RegulatorSettings(setpoint=23.5),
        exclusions=(
            Exclusion(
                item_id=SETTINGS_ITEM_ID,
                kind=ItemKind.SETTINGS,
                reason=ExclusionReason.INVALID_SETTINGS,
            ),
        ),
    )


async def test_options_change_reloads_entry_with_new_model(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Storing the options flow replaces runtime_data by one with the new model."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    old_runtime = config_entry.runtime_data
    assert old_runtime.model.settings == RegulatorSettings(23.5)

    user_input: dict[str, object] = {CONF_SETPOINT: 21.0}
    await _store_options_with_flow(hass, config_entry.entry_id, user_input)

    assert config_entry.state is ConfigEntryState.LOADED
    new_runtime = config_entry.runtime_data
    assert new_runtime is not old_runtime
    assert new_runtime.model == InstallationModel(
        settings=RegulatorSettings(setpoint=21.0)
    )
    # The listener of the unloaded entry went with it, so a change reloads once.
    assert _update_listener_count(config_entry) == 1


async def test_subentry_add_change_and_removal_reload_entry(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """Every change of the subentries reloads the entry through the listener."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    runtimes = [config_entry.runtime_data]
    # A typed variable: built in the call, the proxy would be inferred with Any.
    data: MappingProxyType[str, object] = MappingProxyType({})
    subentry = ConfigSubentry(
        data=data,
        subentry_type="reload_probe",
        title="Probe",
        unique_id=None,
    )

    assert hass.config_entries.async_add_subentry(config_entry, subentry) is True
    await hass.async_block_till_done()
    runtimes.append(config_entry.runtime_data)
    assert hass.config_entries.async_update_subentry(
        config_entry, subentry, title="Renamed probe"
    )
    await hass.async_block_till_done()
    runtimes.append(config_entry.runtime_data)
    assert hass.config_entries.async_remove_subentry(config_entry, subentry.subentry_id)
    await hass.async_block_till_done()
    runtimes.append(config_entry.runtime_data)

    assert config_entry.state is ConfigEntryState.LOADED
    assert len({id(runtime) for runtime in runtimes}) == 4
    assert _update_listener_count(config_entry) == 1


@pytest.mark.parametrize(
    ("owner", "waited_for"),
    [
        pytest.param(integration, "async_get_translations", id="names of the issues"),
        pytest.param(ParameterRegistry, "async_remove_zones", id="removed zones"),
        pytest.param(schema, "async_load_stored_history", id="history of sources"),
    ],
)
async def test_setpoint_changed_while_the_entry_starts_reaches_the_model(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
    owner: object,
    waited_for: str,
) -> None:
    """Nothing reloads the entry after it: the listener is not registered yet."""

    async def _change_the_setpoint(*args: object) -> dict[str, str] | None:
        options: dict[str, object] = {"setpoint": 22.0}
        hass.config_entries.async_update_entry(config_entry, options=options)
        # No history file; the names of the issues are an empty translation.
        return None if owner is schema else {}

    monkeypatch.setattr(owner, waited_for, _change_the_setpoint)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.runtime_data.model.settings.setpoint == 22.0


async def test_unload_removes_update_listener(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """After unload no listener is left to reload the entry."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert _update_listener_count(config_entry) == 1

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert _update_listener_count(config_entry) == 0


async def test_setup_entry_loads_with_fresh_runtime_data(
    hass: HomeAssistant, config_entry: PredictiveRegulatorConfigEntry
) -> None:
    """A set up entry is loaded, its state is in runtime_data and nothing ran yet."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.runtime_data.cycle_count == 0
    assert config_entry.runtime_data.last_cycle_at is None
    assert config_entry.runtime_data.evaluation is None
    assert _domain_issue_ids(hass) == []


async def test_cycle_runs_once_per_interval(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """No run before the interval, one at it, three after three intervals."""
    assert timedelta(minutes=5) == CYCLE
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    runtime = config_entry.runtime_data

    await _advance(hass, freezer, CYCLE - timedelta(seconds=1))
    assert runtime.cycle_count == 0
    assert runtime.last_cycle_at is None

    await _advance(hass, freezer, timedelta(seconds=1))
    assert runtime.cycle_count == 1
    assert runtime.last_cycle_at == dt_util.utcnow()

    await _advance(hass, freezer, CYCLE)
    await _advance(hass, freezer, CYCLE)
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
    await _advance(hass, freezer, CYCLE)
    assert config_entry.runtime_data.cycle_count == 1
    # The inputs of the home were evaluated, so the check covers the evaluation.
    assert config_entry.runtime_data.evaluation is not None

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
    await _advance(hass, freezer, CYCLE)
    assert runtime.cycle_count == 1

    assert await hass.config_entries.async_unload(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.NOT_LOADED
    assert not hasattr(config_entry, "runtime_data")
    for _ in range(3):
        await _advance(hass, freezer, CYCLE)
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
    await _advance(hass, freezer, CYCLE)
    assert old_runtime.cycle_count == 1

    assert await hass.config_entries.async_reload(config_entry.entry_id) is True
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    new_runtime = config_entry.runtime_data
    assert new_runtime is not old_runtime
    assert new_runtime.cycle_count == 0

    await _advance(hass, freezer, CYCLE)
    assert new_runtime.cycle_count == 1
    assert old_runtime.cycle_count == 1


async def _set_parameter(
    hass: HomeAssistant, registry: ParameterRegistry, key: str, value: float
) -> None:
    """Change a parameter of the home, as a form will."""
    assert (
        await registry.async_change_by_administrator(
            (ValueEdit(key, value),), zone_id=None, setpoint=23.5, zone_ids=()
        )
        is None
    )
    await hass.async_block_till_done()


async def _run_minutes(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, minutes: int
) -> None:
    """Let time pass minute by minute, so that no run of a timer is merged."""
    for _ in range(minutes):
        await _advance(hass, freezer, timedelta(minutes=1))


async def test_new_interval_replaces_the_timer_at_once(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The new interval counts from the change and the old timer is gone."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    runtime = config_entry.runtime_data
    await _run_minutes(hass, freezer, 3)

    await _set_parameter(hass, runtime.parameters, "cycle_interval", 1.0)

    # No reload: the same runtime keeps running.
    assert config_entry.runtime_data is runtime
    await _advance(hass, freezer, timedelta(seconds=59))
    assert runtime.cycle_count == 0
    await _advance(hass, freezer, timedelta(seconds=1))
    assert runtime.cycle_count == 1
    # The first timer would have run in the second of these minutes.
    await _run_minutes(hass, freezer, 4)
    assert runtime.cycle_count == 5


async def test_interval_changed_twice_keeps_one_timer(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Only the last interval runs the cycle."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    runtime = config_entry.runtime_data

    await _set_parameter(hass, runtime.parameters, "cycle_interval", 1.0)
    await _set_parameter(hass, runtime.parameters, "cycle_interval", 15.0)

    await _run_minutes(hass, freezer, 14)
    assert runtime.cycle_count == 0
    await _run_minutes(hass, freezer, 1)
    assert runtime.cycle_count == 1
    await _run_minutes(hass, freezer, 15)
    assert runtime.cycle_count == 2


async def test_change_of_another_parameter_keeps_the_timer(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The next run stays where it was."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    runtime = config_entry.runtime_data
    await _run_minutes(hass, freezer, 4)

    await _set_parameter(hass, runtime.parameters, "tolerance", 0.7)

    await _run_minutes(hass, freezer, 1)
    assert runtime.cycle_count == 1


async def test_reload_starts_with_the_stored_interval(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The interval of the file runs the cycle of the next setup."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    await _set_parameter(
        hass, config_entry.runtime_data.parameters, "cycle_interval", 2.0
    )

    assert await hass.config_entries.async_reload(config_entry.entry_id) is True
    await hass.async_block_till_done()

    runtime = config_entry.runtime_data
    await _run_minutes(hass, freezer, 1)
    assert runtime.cycle_count == 0
    await _run_minutes(hass, freezer, 3)
    assert runtime.cycle_count == 2


async def test_no_cycle_after_unload_also_when_the_interval_changed(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Unload cancels the current timer, and a held registry starts no new one."""
    assert await hass.config_entries.async_setup(config_entry.entry_id) is True
    await hass.async_block_till_done()
    runtime = config_entry.runtime_data
    await _set_parameter(hass, runtime.parameters, "cycle_interval", 1.0)
    await _run_minutes(hass, freezer, 1)
    assert runtime.cycle_count == 1

    assert await hass.config_entries.async_unload(config_entry.entry_id) is True
    await hass.async_block_till_done()

    await _run_minutes(hass, freezer, 3)
    assert runtime.cycle_count == 1
    await _set_parameter(hass, runtime.parameters, "cycle_interval", 2.0)
    await _run_minutes(hass, freezer, 5)
    assert runtime.cycle_count == 1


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
    assert not hass.services.has_service(DOMAIN, SERVICE_SET_SETPOINT)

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

    await _advance(hass, freezer, CYCLE)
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
    assert hass.services.has_service(DOMAIN, SERVICE_SET_SETPOINT)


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
