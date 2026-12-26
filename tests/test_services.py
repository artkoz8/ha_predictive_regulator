"""The action that changes the setpoint, called through hass.services."""

import asyncio
from typing import TYPE_CHECKING, cast

import probatio
import pytest
from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_USER
from homeassistant.core import Context
from homeassistant.exceptions import (
    ServiceValidationError,
    Unauthorized,
    UnknownUser,
)
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockUser

from custom_components import predictive_regulator as integration
from custom_components.predictive_regulator.const import (
    CONF_SETPOINT,
    DOMAIN,
)
from custom_components.predictive_regulator.models import (
    InstallationModel,
    RegulatorSettings,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry
    from tests.conftest import Configure

# probatio.Invalid takes Any, so the class object itself is an Any expression.
INVALID = cast("type[Exception]", probatio.Invalid)

ACTION = "set_setpoint"
# The setpoint of config_entry_with_options.
STORED_SETPOINT = 21.0


def _settings(setpoint: float) -> dict[str, object]:
    return {CONF_SETPOINT: setpoint}


async def _load(hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _set_setpoint(hass: HomeAssistant, value: object, context: Context) -> None:
    data: dict[str, object] = {CONF_SETPOINT: value}
    await hass.services.async_call(DOMAIN, ACTION, data, blocking=True, context=context)


def _stored_options(entry: PredictiveRegulatorConfigEntry) -> Mapping[str, object]:
    return cast("Mapping[str, object]", entry.options)


def _assert_nothing_changed(entry: PredictiveRegulatorConfigEntry) -> None:
    assert _stored_options(entry) == _settings(STORED_SETPOINT)


@pytest.fixture()
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Use a temporary config directory: setting up scripts writes files into it."""
    return hass_tmp_config_dir


@pytest.fixture()
async def regular_user(hass: HomeAssistant) -> MockUser:
    """Return a user of the group of ordinary users, who is not an administrator."""
    group = await hass.auth.async_get_group(GROUP_ID_USER)
    assert group is not None
    return MockUser(groups=[group]).add_to_hass(hass)


# The owner is an administrator without belonging to the administrators' group.
@pytest.mark.parametrize("who", ["admin", "owner"])
async def test_administrator_changes_setpoint_and_entry_reloads(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
    hass_owner_user: MockUser,
    who: str,
) -> None:
    """The new setpoint is stored and a new model is built."""
    user = {"admin": hass_admin_user, "owner": hass_owner_user}[who]
    await _load(hass, config_entry_with_options)
    old_runtime = config_entry_with_options.runtime_data

    await _set_setpoint(hass, 22.4, Context(user_id=user.id))
    await hass.async_block_till_done()

    assert _stored_options(config_entry_with_options) == _settings(22.4)
    runtime = config_entry_with_options.runtime_data
    assert runtime is not old_runtime
    assert runtime.model == InstallationModel(settings=RegulatorSettings(setpoint=22.4))


@pytest.mark.parametrize(
    ("entered", "stored"),
    [
        # Bounds of the range.
        (18.0, 18.0),
        (26.0, 26.0),
        # 23.3 % 0.1 is not 0.
        (23.3, 23.3),
        # 18.200000000000003: just off the step, accepted and stored rounded.
        (18.1 + 0.1, 18.2),
    ],
)
async def test_value_on_step_is_stored_rounded(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
    entered: float,
    stored: float,
) -> None:
    """Every value the form accepts is accepted by the action and rounded alike."""
    await _load(hass, config_entry_with_options)

    await _set_setpoint(hass, entered, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert _stored_options(config_entry_with_options) == _settings(stored)


async def test_call_without_user_is_refused(
    hass: HomeAssistant, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """An automation runs without a user, so it cannot change the setpoint."""
    await _load(hass, config_entry_with_options)

    with pytest.raises(Unauthorized) as error:
        await _set_setpoint(hass, 22.0, Context())
    await hass.async_block_till_done()

    assert type(error.value) is Unauthorized
    _assert_nothing_changed(config_entry_with_options)


@pytest.mark.parametrize("who", ["regular", "read_only"])
async def test_non_administrator_is_refused(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    regular_user: MockUser,
    hass_read_only_user: MockUser,
    who: str,
) -> None:
    """Neither an ordinary user nor a read-only one may change the setpoint."""
    user = {"regular": regular_user, "read_only": hass_read_only_user}[who]
    await _load(hass, config_entry_with_options)

    with pytest.raises(Unauthorized) as error:
        await _set_setpoint(hass, 22.0, Context(user_id=user.id))
    await hass.async_block_till_done()

    assert type(error.value) is Unauthorized
    _assert_nothing_changed(config_entry_with_options)


# Only the account of the HA cloud is limited to the local network.
@pytest.mark.parametrize(
    ("name", "local_only"), [("Home Assistant Link", True), ("Supervisor", None)]
)
async def test_system_account_with_administrator_rights_is_refused(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    name: str,
    local_only: bool | None,
) -> None:
    """No administrator stands behind the accounts HA makes for its own parts."""
    account = await hass.auth.async_create_system_user(
        name, group_ids=[GROUP_ID_ADMIN], local_only=local_only
    )
    assert account.is_admin
    await _load(hass, config_entry_with_options)

    with pytest.raises(Unauthorized) as error:
        await _set_setpoint(hass, 22.0, Context(user_id=account.id))
    await hass.async_block_till_done()

    assert type(error.value) is Unauthorized
    _assert_nothing_changed(config_entry_with_options)


async def test_unknown_user_is_refused(
    hass: HomeAssistant, config_entry_with_options: PredictiveRegulatorConfigEntry
) -> None:
    """A user id Home Assistant does not know is not an administrator."""
    await _load(hass, config_entry_with_options)

    with pytest.raises(UnknownUser):
        await _set_setpoint(hass, 22.0, Context(user_id="no-such-user"))
    await hass.async_block_till_done()

    _assert_nothing_changed(config_entry_with_options)


@pytest.mark.parametrize("value", [17.9, 26.1, True, "warm"])
async def test_value_outside_range_is_refused(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
    value: object,
) -> None:
    """The schema of the action refuses the value before the handler runs."""
    await _load(hass, config_entry_with_options)

    with pytest.raises(INVALID):
        await _set_setpoint(hass, value, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    _assert_nothing_changed(config_entry_with_options)


# NaN passes the range check of the selector, as in the form.
@pytest.mark.parametrize("value", [23.25, float("nan")])
async def test_value_off_step_is_refused(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
    value: float,
) -> None:
    """A value between the steps is refused with a translated message."""
    await _load(hass, config_entry_with_options)

    with pytest.raises(ServiceValidationError) as error:
        await _set_setpoint(hass, value, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert error.value.translation_domain == DOMAIN
    assert error.value.translation_key == "not_on_step"
    # Home Assistant drops the final period of the translated message.
    assert str(error.value) == "Enter a value in steps of 0.1"
    _assert_nothing_changed(config_entry_with_options)


async def test_call_is_refused_when_entry_is_unloaded(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
) -> None:
    """The action stays registered after unload, but has no regulator to change."""
    await _load(hass, config_entry_with_options)
    assert await hass.config_entries.async_unload(config_entry_with_options.entry_id)
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError) as error:
        await _set_setpoint(hass, 22.0, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert error.value.translation_key == "entry_not_loaded"
    assert str(error.value) == "Predictive Regulator is not loaded"
    _assert_nothing_changed(config_entry_with_options)


async def test_call_is_refused_without_entry(
    hass: HomeAssistant, hass_admin_user: MockUser
) -> None:
    """Without a config entry there is no setpoint to change."""
    config: dict[str, object] = {}
    assert await async_setup_component(hass, DOMAIN, config)

    with pytest.raises(ServiceValidationError) as error:
        await _set_setpoint(hass, 22.0, Context(user_id=hass_admin_user.id))

    assert error.value.translation_key == "entry_not_loaded"


async def test_damaged_setpoint_is_repaired(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    hass_admin_user: MockUser,
) -> None:
    """The new setpoint replaces an invalid stored one."""
    entry = add_entry(_settings(30.0))
    await _load(hass, entry)

    await _set_setpoint(hass, 22.0, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert _stored_options(entry) == _settings(22.0)
    assert entry.runtime_data.model == InstallationModel(
        settings=RegulatorSettings(setpoint=22.0)
    )


async def test_offset_left_in_the_options_does_not_refuse_the_call(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    hass_admin_user: MockUser,
) -> None:
    """The action changes the setpoint only and does not read the offset."""
    entry = add_entry({CONF_SETPOINT: 21.0, "offset_upper": 9.0})
    await _load(hass, entry)

    await _set_setpoint(hass, 22.0, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert _stored_options(entry) == _settings(22.0) | {"offset_upper": 9.0}


@pytest.mark.parametrize("stored", [21.0, "warm"], ids=["valid", "damaged"])
async def test_action_keeps_the_source_lists_of_the_home(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    hass_admin_user: MockUser,
    stored: object,
) -> None:
    """A new setpoint must not empty the lists, also next to a damaged setpoint."""
    lists: dict[str, object] = {
        "outdoor_sources": [{"kind": "sensor", "device_id": "outside"}],
        "solar_sources": [{"kind": "sensor", "device_id": "roof"}],
    }
    entry = add_entry({CONF_SETPOINT: stored, **lists})
    await _load(hass, entry)

    await _set_setpoint(hass, 22.0, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert _stored_options(entry) == _settings(22.0) | lists


@pytest.mark.parametrize("entered", [24.0, 24.1])
async def test_setpoint_not_below_the_safety_limit_of_the_home_is_refused(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
    entered: float,
) -> None:
    """A setpoint equal to the limit is refused too; the message names the limit."""
    await _load(hass, config_entry_with_options)
    await configure.set_safety_limit(config_entry_with_options, 24.0)

    with pytest.raises(ServiceValidationError) as error:
        await _set_setpoint(hass, entered, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert error.value.translation_key == "setpoint_not_below_safety_limit"
    assert str(error.value) == (
        "The setpoint must be lower than the safety limit of 24 °C"
    )
    _assert_nothing_changed(config_entry_with_options)


async def test_setpoint_just_below_the_safety_limit_is_stored(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
) -> None:
    """One step below the limit is enough."""
    await _load(hass, config_entry_with_options)
    await configure.set_safety_limit(config_entry_with_options, 24.0)

    await _set_setpoint(hass, 23.9, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert _stored_options(config_entry_with_options) == _settings(23.9)


async def test_setpoint_at_the_safety_limit_of_a_zone_is_refused_with_its_name(
    hass: HomeAssistant,
    configure: Configure,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
) -> None:
    """Also a zone the model leaves out counts, and its name is in the message."""
    await _load(hass, config_entry_with_options)
    zone_id = await configure.add_zone(config_entry_with_options, "Bathroom")
    await configure.set_safety_limit(config_entry_with_options, 22.5, zone_id)
    assert config_entry_with_options.runtime_data.model.zones == ()

    with pytest.raises(ServiceValidationError) as error:
        await _set_setpoint(hass, 22.5, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert error.value.translation_key == "setpoint_not_below_zone_safety_limit"
    assert str(error.value) == (
        "The setpoint must be lower than the safety limit of 22.5 °C set for the "
        'zone "Bathroom"'
    )
    _assert_nothing_changed(config_entry_with_options)


async def test_call_during_a_reload_is_refused_and_wins_when_repeated_after_it(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The reload after a change takes a moment in which there is no regulator."""
    entry = config_entry_with_options
    await _load(hass, entry)
    context = Context(user_id=hass_admin_user.id)
    reached = asyncio.Event()
    released = asyncio.Event()
    setup_entry = cast(
        "Callable[[HomeAssistant, PredictiveRegulatorConfigEntry], Awaitable[None]]",
        integration.async_setup_entry,
    )

    async def _held(hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry) -> None:
        reached.set()
        await released.wait()
        await setup_entry(hass, entry)

    monkeypatch.setattr(integration, "async_setup_entry", _held)
    try:
        # An action that waits for the reload instead of refusing fails, not hangs.
        async with asyncio.timeout(10):
            await _set_setpoint(hass, 22.0, context)
            await reached.wait()

            with pytest.raises(ServiceValidationError) as error:
                await _set_setpoint(hass, 24.0, context)

        assert error.value.translation_key == "entry_not_loaded"
        assert _stored_options(entry) == _settings(22.0)
    finally:
        released.set()
        # After a failure, a start that ends during the teardown leaves the cycle
        # timer behind, a second and misleading error.
        await hass.async_block_till_done()
    assert entry.runtime_data.model.settings.setpoint == 22.0

    await _set_setpoint(hass, 24.0, context)
    await hass.async_block_till_done()

    assert entry.runtime_data.model.settings.setpoint == 24.0


async def _run_script_with_action(hass: HomeAssistant, user: MockUser) -> None:
    """Start, as this user, a script whose step calls the action."""
    step: dict[str, object] = {
        "action": f"{DOMAIN}.{ACTION}",
        "data": {CONF_SETPOINT: 22.0},
    }
    script: dict[str, object] = {"warmer": {"sequence": [step]}}
    config: dict[str, object] = {"script": script}
    assert await async_setup_component(hass, "script", config)
    target: dict[str, object] = {"entity_id": "script.warmer"}
    await hass.services.async_call(
        "script", "turn_on", target, blocking=True, context=Context(user_id=user.id)
    )
    await hass.async_block_till_done()


async def test_script_started_by_administrator_changes_setpoint(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
) -> None:
    """A script carries the user who started it to the action."""
    await _load(hass, config_entry_with_options)

    await _run_script_with_action(hass, hass_admin_user)

    assert _stored_options(config_entry_with_options) == _settings(22.0)


async def test_script_started_by_non_administrator_is_refused(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    regular_user: MockUser,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A script does not raise the rights of the user who started it."""
    await _load(hass, config_entry_with_options)

    await _run_script_with_action(hass, regular_user)

    # The script reached the action and failed on it, not earlier.
    assert "Error executing script. Unauthorized for call_service" in caplog.text
    _assert_nothing_changed(config_entry_with_options)
