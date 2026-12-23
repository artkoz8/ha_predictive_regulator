"""The action that changes the setpoint, called through hass.services."""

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

from custom_components.predictive_regulator.const import (
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_SETPOINT,
    DOMAIN,
)
from custom_components.predictive_regulator.models import (
    InstallationModel,
    RegulatorSettings,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from homeassistant.core import HomeAssistant

    from custom_components.predictive_regulator import PredictiveRegulatorConfigEntry

# probatio.Invalid takes Any, so the class object itself is an Any expression.
INVALID = cast("type[Exception]", probatio.Invalid)

ACTION = "set_setpoint"
# The settings of config_entry_with_options.
STORED_SETPOINT = 21.0
STORED_LOWER = -0.5
STORED_UPPER = 1.5


def _settings(setpoint: float, lower: float, upper: float) -> dict[str, object]:
    return {CONF_SETPOINT: setpoint, CONF_OFFSET_LOWER: lower, CONF_OFFSET_UPPER: upper}


async def _load(hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _set_setpoint(hass: HomeAssistant, value: object, context: Context) -> None:
    data: dict[str, object] = {CONF_SETPOINT: value}
    await hass.services.async_call(DOMAIN, ACTION, data, blocking=True, context=context)


def _stored_options(entry: PredictiveRegulatorConfigEntry) -> Mapping[str, object]:
    return cast("Mapping[str, object]", entry.options)


def _assert_nothing_changed(entry: PredictiveRegulatorConfigEntry) -> None:
    assert _stored_options(entry) == _settings(
        STORED_SETPOINT, STORED_LOWER, STORED_UPPER
    )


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
    """The new setpoint is stored, the offsets stay and a new model is built."""
    user = {"admin": hass_admin_user, "owner": hass_owner_user}[who]
    await _load(hass, config_entry_with_options)
    old_runtime = config_entry_with_options.runtime_data

    await _set_setpoint(hass, 22.4, Context(user_id=user.id))
    await hass.async_block_till_done()

    assert _stored_options(config_entry_with_options) == _settings(
        22.4, STORED_LOWER, STORED_UPPER
    )
    runtime = config_entry_with_options.runtime_data
    assert runtime is not old_runtime
    assert runtime.model == InstallationModel(
        settings=RegulatorSettings(
            setpoint=22.4, offset_lower=STORED_LOWER, offset_upper=STORED_UPPER
        )
    )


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

    assert _stored_options(config_entry_with_options) == _settings(
        stored, STORED_LOWER, STORED_UPPER
    )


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


async def test_damaged_setpoint_is_repaired_and_the_offsets_stay(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    hass_admin_user: MockUser,
) -> None:
    """The new setpoint replaces an invalid stored one, valid bounds are kept."""
    entry = add_entry(_settings(30.0, STORED_LOWER, STORED_UPPER))
    await _load(hass, entry)

    await _set_setpoint(hass, 22.0, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert _stored_options(entry) == _settings(22.0, STORED_LOWER, STORED_UPPER)
    assert entry.runtime_data.model == InstallationModel(
        settings=RegulatorSettings(
            setpoint=22.0, offset_lower=STORED_LOWER, offset_upper=STORED_UPPER
        )
    )


@pytest.mark.parametrize(
    ("stored", "entered"),
    [
        (_settings(21.0, -0.5, 9.0), 22.0),
        (_settings(21.0, 0.2, 1.5), 22.0),
        # The setpoint is damaged too, but replacing it does not repair the bound.
        (_settings(30.0, -0.5, 9.0), 22.0),
        # A setpoint on the step would be refused as well, so the bound is reported.
        (_settings(21.0, -0.5, 9.0), 23.25),
    ],
)
async def test_damaged_offset_refuses_the_call_and_stays_stored(
    hass: HomeAssistant,
    add_entry: Callable[[dict[str, object]], PredictiveRegulatorConfigEntry],
    hass_admin_user: MockUser,
    stored: dict[str, object],
    entered: float,
) -> None:
    """The action never replaces a bound; it sends the administrator to the form."""
    entry = add_entry(dict(stored))
    await _load(hass, entry)

    with pytest.raises(ServiceValidationError) as error:
        await _set_setpoint(hass, entered, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert error.value.translation_domain == DOMAIN
    assert error.value.translation_key == "invalid_stored_offsets"
    assert str(error.value) == (
        "The stored bounds of the comfort correction are invalid. "
        "Correct them with Configure, then set the setpoint again"
    )
    assert _stored_options(entry) == stored


async def test_entry_without_options_stores_default_offsets(
    hass: HomeAssistant,
    config_entry: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
) -> None:
    """A missing bound is not damaged: a new entry takes the defaults."""
    await _load(hass, config_entry)

    await _set_setpoint(hass, 22.0, Context(user_id=hass_admin_user.id))
    await hass.async_block_till_done()

    assert _stored_options(config_entry) == _settings(22.0, -1.0, 1.0)


async def test_last_of_two_calls_in_a_row_wins(
    hass: HomeAssistant,
    config_entry_with_options: PredictiveRegulatorConfigEntry,
    hass_admin_user: MockUser,
) -> None:
    """Of two calls in a row, the setpoint of the last one is in use."""
    await _load(hass, config_entry_with_options)
    context = Context(user_id=hass_admin_user.id)

    await _set_setpoint(hass, 22.0, context)
    await _set_setpoint(hass, 24.0, context)
    await hass.async_block_till_done()

    assert config_entry_with_options.runtime_data.model.settings.setpoint == 24.0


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

    assert _stored_options(config_entry_with_options) == _settings(
        22.0, STORED_LOWER, STORED_UPPER
    )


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
