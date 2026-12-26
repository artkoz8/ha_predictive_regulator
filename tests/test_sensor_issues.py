"""The repair issues about a silent sensor and a low battery, on states and registries.

The memory of both issues is their presence in the issue registry, so the tests go
through cycles, reloads, restarts and removals.
"""

import dataclasses
from datetime import timedelta
from typing import TYPE_CHECKING, cast

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.predictive_regulator import inputs, issues, schema
from custom_components.predictive_regulator.const import CONF_ENTITY_ID, DOMAIN
from custom_components.predictive_regulator.registry import ValueEdit

if TYPE_CHECKING:
    from collections.abc import Coroutine
    from datetime import datetime

    from homeassistant.core import HomeAssistant

    from tests.conftest import Configure, Home

# Longer than the default silence limit of 2 hours, also after one cycle.
SILENCE = timedelta(hours=2, minutes=5)
LIMIT = timedelta(hours=2)

# The key and the placeholders of an issue, by the id of the issue.
type Issues = dict[str, tuple[str, dict[str, str]]]


def _silent(device_id: str, object_id: str | None = None) -> str:
    """Return the id of the issue about silence: the sensor and its entity."""
    return f"sensor_silent_{device_id}_sensor.{object_id or device_id}"


def _low(device_id: str, object_id: str | None = None) -> str:
    """Return the id of the issue about the battery: the sensor and its entity."""
    return f"sensor_low_battery_{device_id}_sensor.{object_id or device_id}"


def _issues(hass: HomeAssistant) -> Issues:
    """Return the shown issues of the integration, those of the items left aside."""
    found: Issues = {}
    for (domain, issue_id), issue in ir.async_get(hass).issues.items():
        if domain != DOMAIN or issue_id.startswith("item_") or not issue.active:
            continue
        assert issue.is_fixable is False
        assert issue.is_persistent is False
        assert issue.severity is ir.IssueSeverity.WARNING
        key = issue.translation_key
        placeholders = issue.translation_placeholders
        assert key is not None
        assert placeholders is not None
        found[issue_id] = (key, placeholders)
    return found


def _shown(hass: HomeAssistant) -> set[str]:
    return set(_issues(hass))


def _ignored(hass: HomeAssistant) -> set[str]:
    return {
        issue_id
        for (domain, issue_id), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN and issue.dismissed_version is not None
    }


def _ignore(hass: HomeAssistant, *issue_ids: str) -> None:
    for issue_id in issue_ids:
        ir.async_ignore_issue(hass, DOMAIN, issue_id, True)


async def _restart(hass: HomeAssistant, home: Home) -> None:
    """Set the entry up again on issues as Home Assistant loads them after a restart.

    It keeps their ids and the choice to ignore them, but they are inactive and have
    no text until the integration creates them again.
    """
    assert await hass.config_entries.async_unload(home.entry.entry_id)
    await hass.async_block_till_done()
    registry = ir.async_get(hass)
    for key, issue in list(registry.issues.items()):
        registry.issues[key] = dataclasses.replace(
            issue,
            active=False,
            is_fixable=None,
            severity=None,
            translation_key=None,
            translation_placeholders=None,
        )
    await home.setup()


def _floor_probe(home: Home, device_id: str = "f1", title: str | None = None) -> str:
    """A zone whose floor list is one sensor on a device; return the device id."""
    device = home.device("probe")
    home.sensor(device_id, device=device, title=title)
    home.circuit("c1")
    home.zone("z1", "c1", device_id)
    return device


def _battery(home: Home, device: str, entity_id: str = "sensor.battery") -> str:
    """Register a battery entity that gives a level; return its entity_id."""
    home.entity(entity_id, "battery", device=device)
    return entity_id


async def _go_silent(home: Home) -> None:
    """Let every sensor without a number pass the silence limit."""
    await home.cycle()
    await home.cycle(SILENCE)


def _chosen_floor(home: Home) -> str | None:
    evaluation = home.entry.runtime_data.evaluation
    assert evaluation is not None
    floor = inputs.InputId(inputs.Quantity.FLOOR_TEMPERATURE, "z1")
    value = evaluation.inputs[floor].value
    return None if value is None else value.source.device_id


# --- Silence --------------------------------------------------------------------------


async def test_silent_sensor_has_an_issue_with_its_name_and_limit_past_the_limit(
    hass: HomeAssistant, home: Home
) -> None:
    """A silence as long as the limit is none yet."""
    _floor_probe(home, title="Floor probe")
    await home.setup()
    home.report("sensor.f1", "21", "°C")

    await home.cycle(LIMIT)
    assert _issues(hass) == {}

    await home.cycle()

    assert _issues(hass) == {
        _silent("f1"): ("sensor_silent", {"name": "Floor probe", "limit": "120 min"})
    }


@pytest.mark.parametrize(
    ("state", "unit"),
    [("unavailable", None), ("unknown", None), ("-127", "°C"), ("21", None)],
)
async def test_issue_about_silence_stays_until_a_valid_fresh_reading(
    hass: HomeAssistant, home: Home, state: str, unit: str | None
) -> None:
    """A sensor that answers without a correct number is not back."""
    _floor_probe(home)
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    await home.cycle(SILENCE)
    assert _shown(hass) == {_silent("f1")}

    home.report("sensor.f1", state, unit)
    await home.cycle()
    assert _shown(hass) == {_silent("f1")}

    home.report("sensor.f1", "21", "°C")
    await home.cycle()
    assert _shown(hass) == set()


@pytest.mark.parametrize(
    "states",
    [
        [],
        ["unavailable"],
        ["-127", "-126"],
        ["unavailable", "unknown", "unavailable"],
    ],
    ids=["no state", "unavailable", "impossible numbers", "without a number"],
)
async def test_sensor_without_a_correct_number_has_an_issue_only_past_the_limit(
    hass: HomeAssistant, home: Home, states: list[str]
) -> None:
    """The time counts from the first evaluation that found no number."""
    _floor_probe(home)
    await home.setup()
    later = states[1:]
    if states:
        home.report("sensor.f1", states[0], "°C")
    await home.cycle()
    for state in later:
        home.report("sensor.f1", state, "°C")
        await home.cycle(timedelta(minutes=30))

    await home.cycle(LIMIT - timedelta(minutes=30) * len(later))
    assert _issues(hass) == {}

    await home.cycle()

    assert _shown(hass) == {_silent("f1")}


async def test_correct_number_in_between_starts_the_count_anew(
    hass: HomeAssistant, home: Home
) -> None:
    """Short breaks do not add up to a long one."""
    _floor_probe(home)
    await home.setup()
    home.report("sensor.f1", "unavailable")
    await home.cycle()
    await home.cycle(timedelta(minutes=90))
    home.report("sensor.f1", "21", "°C")
    await home.cycle()
    home.report("sensor.f1", "unavailable")
    await home.cycle()

    await home.cycle(timedelta(minutes=90))

    assert _issues(hass) == {}


@pytest.mark.parametrize("change", ["removed", "disabled"])
async def test_entity_gone_or_disabled_gives_the_issue_at_the_next_cycle(
    hass: HomeAssistant, home: Home, change: str
) -> None:
    """No limit is waited for, and the input takes its next source."""
    device = home.device("probe")
    first = home.sensor("f1", device=device)
    second = home.sensor("f2")
    _battery(home, device)
    home.circuit("c1")
    home.zone("z1", "c1", "f1", "f2")
    await home.setup()
    home.report(first, "21", "°C")
    home.report(second, "22", "°C")
    home.report("sensor.battery", "1", "%")
    await home.cycle()
    assert _shown(hass) == {_low("f1")}

    registry = er.async_get(hass)
    if change == "removed":
        registry.async_remove(first)
    else:
        registry.async_update_entity(first, disabled_by=er.RegistryEntryDisabler.USER)
    await home.cycle()

    # A removed entity leaves no device to read a battery from.
    battery = set() if change == "removed" else {_low("f1")}
    assert _shown(hass) == {_silent("f1"), *battery}
    assert _chosen_floor(home) == "f2"


async def test_issue_of_a_sensor_with_an_empty_name_says_that_it_has_none(
    hass: HomeAssistant, home: Home
) -> None:
    """The rename dialog of Home Assistant accepts an empty title."""
    device = _floor_probe(home, title="  ")
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "1", "%")

    await _go_silent(home)

    assert _issues(hass) == {
        _silent("f1"): ("sensor_silent", {"name": "no name", "limit": "120 min"}),
        _low("f1"): ("sensor_low_battery", {"name": "no name"}),
    }


async def test_sensor_without_a_number_has_an_issue_though_its_device_reports(
    hass: HomeAssistant, home: Home
) -> None:
    """The other sensor of the device, which reports, has none."""
    device = home.device("air")
    home.sensor("x1", device=device)
    home.sensor("x2", device=device)
    await home.setup()
    home.report("sensor.x1", "unavailable")
    home.report("sensor.x2", "21", "°C")
    await home.cycle()
    await home.cycle(SILENCE)
    home.report("sensor.x2", "21", "°C")
    await home.cycle()

    assert _shown(hass) == {_silent("x1")}


@pytest.mark.parametrize("state", ["unavailable", "unknown"])
async def test_long_silent_battery_does_not_hasten_the_issue_of_a_sensor_without_number(
    hass: HomeAssistant, home: Home, state: str
) -> None:
    """A short break is no silence, however long ago the battery reported."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "90", "%")
    # 150 minutes of temperature reports, the battery says nothing more.
    for _ in range(30):
        home.report("sensor.f1", "21", "°C")
        await home.cycle()

    home.report("sensor.f1", state)
    await home.cycle()
    assert _issues(hass) == {}

    await home.cycle(LIMIT)
    assert _issues(hass) == {}

    await home.cycle()

    assert _shown(hass) == {_silent("f1")}


async def test_new_silence_limit_moves_the_issue_from_the_next_cycle(
    hass: HomeAssistant, home: Home, configure: Configure
) -> None:
    """A shorter limit raises it, a longer one takes it back; no reload."""
    _floor_probe(home)
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    await home.cycle(timedelta(minutes=40))
    runtime = home.entry.runtime_data
    assert _issues(hass) == {}

    await configure.write(home.entry, ValueEdit("silence_limit", 30.0))
    assert _issues(hass) == {}
    await home.cycle()
    assert _issues(hass) == {
        _silent("f1"): ("sensor_silent", {"name": "f1", "limit": "30 min"})
    }

    await configure.write(home.entry, ValueEdit("silence_limit", 60.0))
    await home.cycle()
    assert _issues(hass) == {}
    assert home.entry.runtime_data is runtime


async def test_issue_saved_before_a_restart_counts_as_one_that_goes_on(
    hass: HomeAssistant, home: Home
) -> None:
    """A dead sensor that says unavailable is shown again without a new wait."""
    _floor_probe(home)
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    await home.cycle(SILENCE)
    _ignore(hass, _silent("f1"))

    await _restart(hass, home)
    assert ir.async_get(hass).async_get_issue(DOMAIN, _silent("f1")) is not None
    assert _issues(hass) == {}
    home.report("sensor.f1", "unavailable")
    await home.cycle()

    assert _shown(hass) == {_silent("f1")}
    assert _ignored(hass) == {_silent("f1")}


async def test_no_issue_appears_while_home_assistant_starts(
    hass: HomeAssistant, home: Home
) -> None:
    """The entities of other integrations are not all there yet."""
    _floor_probe(home)
    hass.set_state(CoreState.starting)
    await home.setup()
    er.async_get(hass).async_update_entity(
        "sensor.f1", disabled_by=er.RegistryEntryDisabler.USER
    )

    await home.cycle()
    assert _issues(hass) == {}

    hass.set_state(CoreState.running)
    await home.cycle()
    assert _shown(hass) == {_silent("f1")}


# --- Which sensors --------------------------------------------------------------------


async def test_every_sensor_of_the_regulator_is_watched_and_no_switch(
    hass: HomeAssistant, home: Home
) -> None:
    """Also a reserve, sensors of zones without a valve and one with no role."""
    sensors = {
        "floor": "temperature_sensor",
        "reserve": "temperature_sensor",
        "air": "temperature_sensor",
        "damp": "humidity_sensor",
        "cellar": "humidity_sensor",
        "lost": "temperature_sensor",
        "spare": "temperature_sensor",
        "sun": "solar_sensor",
    }
    home.circuit("c1")
    home.zone("z1", "c1", "floor", "reserve")
    home.zone("z2", "c1")
    # Its circuit is gone, so the model leaves the zone out.
    home.zone("z3", "no-circuit")
    home.switch("valve")
    for device_id, kind in sensors.items():
        device = home.device(device_id)
        home.sensor(device_id, kind=kind, device=device)
        _battery(home, device, f"sensor.battery_{device_id}")
    home.room("r1", "z1", "valve", "air", "damp")
    home.room("r2", "z2", "cellar")
    home.room("r3", "z3", "lost")
    await home.setup()
    for device_id in sensors:
        home.report(f"sensor.battery_{device_id}", "1", "%")

    await _go_silent(home)

    assert _shown(hass) == {
        issue_id
        for device_id in sensors
        for issue_id in (_silent(device_id), _low(device_id))
    }


async def test_silent_reserve_has_an_issue_while_the_first_source_works(
    hass: HomeAssistant, home: Home
) -> None:
    """The regulator does not use it now, but would need it when the first one fails."""
    for device_id in ("f1", "f2"):
        home.sensor(device_id)
    home.circuit("c1")
    home.zone("z1", "c1", "f1", "f2")
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    home.report("sensor.f2", "22", "°C")
    await home.cycle(timedelta(minutes=90))
    home.report("sensor.f1", "21", "°C")
    assert _shown(hass) == set()

    await home.cycle(timedelta(minutes=35))

    assert _chosen_floor(home) == "f1"
    assert _shown(hass) == {_silent("f2")}


# --- When the battery issue appears ---------------------------------------------------


@pytest.mark.parametrize(
    ("level", "low"), [("0", True), ("4.9", True), ("5", False), ("100", False)]
)
async def test_battery_below_five_percent_has_an_issue_and_the_sensor_is_still_used(
    hass: HomeAssistant, home: Home, level: str, low: bool
) -> None:
    """The text names the sensor and no level."""
    device = _floor_probe(home, title="Floor probe")
    _battery(home, device)
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    home.report("sensor.battery", level, "%")

    await home.cycle()

    issue = ("sensor_low_battery", {"name": "Floor probe"})
    assert _issues(hass) == ({_low("f1"): issue} if low else {})
    assert _chosen_floor(home) == "f1"


@pytest.mark.parametrize(
    ("percent", "low"), [(None, True), ("50", False)], ids=["alone", "beside 50%"]
)
async def test_battery_said_to_be_low_counts_only_without_a_level(
    hass: HomeAssistant, home: Home, percent: str | None, low: bool
) -> None:
    """A level says more than a yes or no."""
    device = _floor_probe(home)
    home.entity("binary_sensor.battery", "battery", device=device)
    if percent is not None:
        _battery(home, device)
    await home.setup()
    home.report("binary_sensor.battery", "on")
    if percent is not None:
        home.report("sensor.battery", percent, "%")

    await home.cycle()

    assert (_low("f1") in _shown(hass)) is low


@pytest.mark.parametrize("place", ["device", "parent device"])
async def test_lowest_battery_of_the_device_and_of_its_parent_decides(
    hass: HomeAssistant, home: Home, place: str
) -> None:
    """One good battery does not hide an empty one."""
    parent = home.device("board")
    device = home.device("probe", parent=parent)
    home.sensor("f1", device=device)
    _battery(home, device)
    other = device if place == "device" else parent
    _battery(home, other, "sensor.other_battery")
    await home.setup()
    home.report("sensor.battery", "90", "%")
    home.report("sensor.other_battery", "3", "%")

    await home.cycle()

    assert _low("f1") in _shown(hass)


# --- When the battery issue goes ------------------------------------------------------


async def test_issue_about_the_battery_goes_only_from_twenty_percent(
    hass: HomeAssistant, home: Home
) -> None:
    """A level moving around the threshold does not make it blink."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()

    shown: list[bool] = []
    for level in ("6", "4", "6", "19.9", "20", "6"):
        home.report("sensor.battery", level, "%")
        await home.cycle()
        shown.append(_low("f1") in _shown(hass))

    assert shown == [False, True, True, True, False, False]


async def test_issue_of_a_low_flag_goes_when_the_battery_is_in_order(
    hass: HomeAssistant, home: Home
) -> None:
    """For a device that gives no level."""
    device = _floor_probe(home)
    home.entity("binary_sensor.battery", "battery", device=device)
    await home.setup()
    home.report("binary_sensor.battery", "on")
    await home.cycle()
    assert _low("f1") in _shown(hass)

    home.report("binary_sensor.battery", "off")
    await home.cycle()

    assert _low("f1") not in _shown(hass)


async def test_ignored_battery_issue_stays_ignored_while_the_level_wavers(
    hass: HomeAssistant, home: Home
) -> None:
    """The issue is never created anew in between."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "4", "%")
    await home.cycle()
    _ignore(hass, _low("f1"))

    for level in ("6", "4"):
        home.report("sensor.battery", level, "%")
        await home.cycle()

        assert _low("f1") in _shown(hass)
        assert _ignored(hass) == {_low("f1")}


async def test_battery_issue_saved_before_a_restart_is_shown_again_at_six_percent(
    hass: HomeAssistant, home: Home
) -> None:
    """Six percent would raise none, so the saved one is what remembers it."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "4", "%")
    await home.cycle()
    _ignore(hass, _low("f1"))

    await _restart(hass, home)
    home.report("sensor.battery", "6", "%")
    await home.cycle()

    assert _issues(hass) == {_low("f1"): ("sensor_low_battery", {"name": "f1"})}
    assert _ignored(hass) == {_low("f1")}


# --- A battery without a reading ------------------------------------------------------

NO_READING = ["unavailable", "unknown", "abc", "101", "-1"]


@pytest.mark.parametrize("state", NO_READING)
async def test_battery_without_a_reading_raises_no_issue(
    hass: HomeAssistant, home: Home, state: str
) -> None:
    """Nor does it cost the sensor its value."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    home.report("sensor.battery", state, "%")

    await home.cycle()

    assert _issues(hass) == {}
    assert _chosen_floor(home) == "f1"


@pytest.mark.parametrize("state", NO_READING)
async def test_battery_without_a_reading_takes_no_issue_away(
    hass: HomeAssistant, home: Home, state: str
) -> None:
    """A dying sensor often loses its level first; also after a restart."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "4", "%")
    await home.cycle()

    home.report("sensor.battery", state, "%")
    await home.cycle()
    assert _low("f1") in _shown(hass)

    await _restart(hass, home)
    home.report("sensor.battery", state, "%")
    await home.cycle()
    assert _low("f1") in _shown(hass)


async def test_sensor_without_a_battery_entity_has_no_battery_issue(
    hass: HomeAssistant, home: Home
) -> None:
    """Mains powered sensors stay quiet."""
    _floor_probe(home)
    await home.setup()
    home.report("sensor.f1", "21", "°C")

    await home.cycle()

    assert _issues(hass) == {}


@pytest.mark.parametrize(
    ("percent", "other_percent", "flag", "low"),
    [
        ("3", "unavailable", None, True),
        ("unavailable", None, "on", True),
        ("90", "unavailable", None, False),
    ],
    ids=["low beside a mute one", "flag beside a mute level", "good beside a mute one"],
)
async def test_batteries_with_a_reading_decide_whether_an_issue_appears(
    hass: HomeAssistant,
    home: Home,
    percent: str,
    other_percent: str | None,
    flag: str | None,
    low: bool,
) -> None:
    """A mute battery does not keep a new one from appearing."""
    device = _floor_probe(home)
    _battery(home, device)
    if other_percent is not None:
        _battery(home, device, "sensor.other_battery")
    if flag is not None:
        home.entity("binary_sensor.battery", "battery", device=device)
    await home.setup()
    home.report("sensor.battery", percent, "%")
    if other_percent is not None:
        home.report("sensor.other_battery", other_percent, "%")
    if flag is not None:
        home.report("binary_sensor.battery", flag)

    await home.cycle()

    assert (_low("f1") in _shown(hass)) is low


@pytest.mark.parametrize("good", ["other level", "flag in order"])
async def test_mute_battery_keeps_the_issue_whatever_the_others_say(
    hass: HomeAssistant, home: Home, good: str
) -> None:
    """The battery that was low has said nothing since."""
    device = _floor_probe(home)
    _battery(home, device)
    if good == "other level":
        other, state, unit = _battery(home, device, "sensor.other_battery"), "90", "%"
    else:
        other, state, unit = "binary_sensor.battery", "off", None
        home.entity(other, "battery", device=device)
    await home.setup()
    home.report("sensor.battery", "3", "%")
    home.report(other, state, unit)
    await home.cycle()
    assert _low("f1") in _shown(hass)

    home.report("sensor.battery", "unavailable", "%")
    await home.cycle()

    assert _low("f1") in _shown(hass)


async def test_issue_goes_when_the_mute_battery_is_disabled(
    hass: HomeAssistant, home: Home
) -> None:
    """The administrator ends the wait for a reading that never comes."""
    device = _floor_probe(home)
    _battery(home, device)
    _battery(home, device, "sensor.other_battery")
    await home.setup()
    home.report("sensor.battery", "3", "%")
    home.report("sensor.other_battery", "90", "%")
    await home.cycle()
    home.report("sensor.battery", "unavailable", "%")
    await home.cycle()
    assert _low("f1") in _shown(hass)

    er.async_get(hass).async_update_entity(
        "sensor.battery", disabled_by=er.RegistryEntryDisabler.USER
    )
    await home.cycle()

    assert _low("f1") not in _shown(hass)


@pytest.mark.parametrize("change", ["removed", "disabled"])
async def test_issue_goes_when_the_sensor_has_no_battery_entity_any_more(
    hass: HomeAssistant, home: Home, change: str
) -> None:
    """Such as after a change to mains power."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "3", "%")
    await home.cycle()
    assert _low("f1") in _shown(hass)

    registry = er.async_get(hass)
    if change == "removed":
        registry.async_remove("sensor.battery")
    else:
        registry.async_update_entity(
            "sensor.battery", disabled_by=er.RegistryEntryDisabler.USER
        )
    await home.cycle()

    assert _low("f1") not in _shown(hass)


async def test_failed_evaluation_of_a_sensor_leaves_both_its_issues(
    hass: HomeAssistant, home: Home, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failure is no news about the sensor."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.f1", "unavailable")
    home.report("sensor.battery", "4", "%")
    await _go_silent(home)
    assert _shown(hass) == {_silent("f1"), _low("f1")}

    def _broken(*args: object) -> inputs.SensorSnapshot:
        raise RuntimeError("broken sensor")

    home.report("sensor.f1", "21", "°C")
    home.report("sensor.battery", "100", "%")
    with monkeypatch.context() as patch:
        patch.setattr(schema, "sensor_snapshot", _broken)
        await home.cycle()
    assert _shown(hass) == {_silent("f1"), _low("f1")}

    await home.cycle()
    assert _shown(hass) == set()


async def test_failed_evaluation_of_a_sensor_stops_no_issue_of_another(
    hass: HomeAssistant,
    home: Home,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The first sensor of the model fails at every evaluation."""
    for device_id in ("x1", "x2"):
        device = home.device(device_id)
        home.sensor(device_id, device=device)
        _battery(home, device, f"sensor.battery_{device_id}")
    await home.setup()
    home.report("sensor.battery_x2", "1", "%")
    snapshot = schema.sensor_snapshot

    def _broken(
        hass: HomeAssistant, entity_id: str, measure: inputs.Measure
    ) -> inputs.SensorSnapshot:
        if entity_id == "sensor.x1":
            raise RuntimeError("broken sensor")
        return snapshot(hass, entity_id, measure)

    monkeypatch.setattr(schema, "sensor_snapshot", _broken)
    await _go_silent(home)

    assert _shown(hass) == {_silent("x2"), _low("x2")}
    # No snapshot is no failure of an issue.
    assert "cannot be reported" not in caplog.text


@pytest.mark.parametrize("broken", ["silence_issue", "battery_issue"])
async def test_failure_of_one_issue_stops_no_other(
    hass: HomeAssistant,
    home: Home,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    broken: str,
) -> None:
    """Neither the other issue of the sensor nor those of the next one."""
    for device_id in ("x1", "x2"):
        device = home.device(device_id)
        home.sensor(device_id, device=device)
        _battery(home, device, f"sensor.battery_{device_id}")
    await home.setup()
    home.report("sensor.battery_x1", "1", "%")
    home.report("sensor.battery_x2", "2", "%")
    silence = inputs.silence_issue
    low = inputs.battery_issue

    def _broken_silence(
        sensor: inputs.SensorSnapshot,
        *,
        missing_since: datetime | None,
        active: bool,
        now: datetime,
        silence_limit: timedelta,
    ) -> bool:
        if sensor.battery.percents == (1.0,):
            raise RuntimeError("broken rule")
        return silence(
            sensor,
            missing_since=missing_since,
            active=active,
            now=now,
            silence_limit=silence_limit,
        )

    def _broken_battery(battery: inputs.Battery, *, active: bool) -> bool:
        if battery.percents == (1.0,):
            raise RuntimeError("broken rule")
        return low(battery, active=active)

    # The reports call the names they imported.
    rules = {"silence_issue": _broken_silence, "battery_issue": _broken_battery}
    monkeypatch.setattr(f"{issues.__name__}.{broken}", rules[broken])
    await _go_silent(home)

    lost = _silent("x1") if broken == "silence_issue" else _low("x1")
    assert _shown(hass) == {_silent("x1"), _low("x1"), _silent("x2"), _low("x2")} - {
        lost
    }
    assert "broken rule" in caplog.text
    assert "sensor.x1" in caplog.text


# --- Removal of a sensor --------------------------------------------------------------


async def test_removing_a_sensor_removes_both_its_issues_and_no_other(
    hass: HomeAssistant, home: Home
) -> None:
    """Home Assistant removes them with the sensor, and all of them with the entry."""
    device = home.device("air")
    home.sensor("x1", device=device)
    home.sensor("x2", device=device)
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "1", "%")
    await _go_silent(home)
    _ignore(hass, _silent("x1"))
    assert _shown(hass) == {_silent("x1"), _low("x1"), _silent("x2"), _low("x2")}

    assert hass.config_entries.async_remove_subentry(home.entry, "x1")
    await hass.async_block_till_done()

    assert _shown(hass) == {_silent("x2"), _low("x2")}
    await cast(
        "Coroutine[object, object, object]",
        hass.config_entries.async_remove(home.entry.entry_id),
    )
    await hass.async_block_till_done()
    assert [key for key in ir.async_get(hass).issues if key[0] == DOMAIN] == []


async def test_sensor_removed_while_the_entry_runs_on_gets_no_issue(
    hass: HomeAssistant,
    home: Home,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A cycle can run before the reload; Home Assistant refuses a removed sensor."""
    for device_id in ("x1", "x2"):
        device = home.device(device_id)
        home.sensor(device_id, device=device)
        _battery(home, device, f"sensor.battery_{device_id}")
    await home.setup()
    home.report("sensor.battery_x1", "1", "%")
    home.report("sensor.battery_x2", "1", "%")
    await home.cycle()

    def _no_reload(entry_id: str) -> None:
        """Keep the entry on the model that still has the sensor."""

    monkeypatch.setattr(hass.config_entries, "async_schedule_reload", _no_reload)
    assert hass.config_entries.async_remove_subentry(home.entry, "x1")
    await hass.async_block_till_done()
    await home.cycle(SILENCE)

    assert _shown(hass) == {_silent("x2"), _low("x2")}
    assert [item for item in caplog.records if item.levelname == "ERROR"] == []


# --- Reload of the entry --------------------------------------------------------------


async def test_ignored_issues_stay_ignored_over_a_reload(
    hass: HomeAssistant, home: Home
) -> None:
    """Also while the silent sensor says only unavailable."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.f1", "unavailable")
    home.report("sensor.battery", "4", "%")
    await _go_silent(home)
    both = {_silent("f1"), _low("f1")}
    _ignore(hass, *both)

    await home.reload()
    assert _shown(hass) == both
    await home.cycle()

    assert _shown(hass) == both
    assert _ignored(hass) == both


async def test_issues_stay_after_a_failed_start_until_the_first_cycle_of_the_next(
    hass: HomeAssistant, home: Home, hass_storage: dict[str, object]
) -> None:
    """Removing them would lose "Ignore" and the memory of the battery alarm."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.f1", "unavailable")
    home.report("sensor.battery", "4", "%")
    await _go_silent(home)
    both = {_silent("f1"), _low("f1")}
    _ignore(hass, _low("f1"))
    assert _shown(hass) == both

    # A file of a newer version of the integration stops the start.
    newer: dict[str, object] = {
        "version": 99,
        "minor_version": 1,
        "key": "predictive_regulator.parameters",
        "data": {},
    }
    hass_storage["predictive_regulator.parameters"] = newer
    assert not await hass.config_entries.async_reload(home.entry.entry_id)
    await hass.async_block_till_done()
    assert home.entry.state is ConfigEntryState.SETUP_ERROR
    home.report("sensor.f1", "21", "°C")
    home.report("sensor.battery", "100", "%")
    await home.cycle()
    assert _shown(hass) == both
    assert _ignored(hass) == {_low("f1")}

    del hass_storage["predictive_regulator.parameters"]
    await home.reload()
    assert _shown(hass) == both
    assert _ignored(hass) == {_low("f1")}

    await home.cycle()

    assert _shown(hass) == set()


async def test_new_entity_of_a_sensor_starts_its_issues_anew(
    hass: HomeAssistant, home: Home
) -> None:
    """The choice to ignore was about the old entity."""
    _floor_probe(home)
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    await home.cycle(SILENCE)
    _ignore(hass, _silent("f1"))
    home.entity("sensor.new", "temperature", device=home.device("new"))
    subentry = home.entry.subentries["f1"]
    data: dict[str, object] = dict(schema.subentry_data(subentry))
    data[CONF_ENTITY_ID] = "sensor.new"

    assert hass.config_entries.async_update_subentry(home.entry, subentry, data=data)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, _silent("f1")) is None

    await _go_silent(home)
    assert _shown(hass) == {_silent("f1", "new")}
    assert _ignored(hass) == set()


async def test_sensor_the_model_leaves_out_keeps_only_the_issue_of_the_item(
    hass: HomeAssistant, home: Home
) -> None:
    """Nothing evaluates it any more, so its issues could never go."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.battery", "1", "%")
    await _go_silent(home)
    assert _shown(hass) == {_silent("f1"), _low("f1")}

    er.async_get(hass).async_remove("sensor.f1")
    await home.reload()

    assert _shown(hass) == set()
    assert ir.async_get(hass).async_get_issue(DOMAIN, "item_f1") is not None


# --- Nothing in Home Assistant --------------------------------------------------------


async def test_issues_of_sensors_create_no_state_and_no_entity(
    hass: HomeAssistant, home: Home
) -> None:
    """They are no states."""
    device = _floor_probe(home)
    _battery(home, device)
    await home.setup()
    home.report("sensor.f1", "21", "°C")
    home.report("sensor.battery", "1", "%")
    states = sorted(hass.states.async_entity_ids())
    registry = er.async_get(hass)
    entities = sorted(registry.entities)

    await home.cycle()
    await home.cycle(SILENCE)

    assert _shown(hass) == {_silent("f1"), _low("f1")}
    assert sorted(hass.states.async_entity_ids()) == states
    assert sorted(registry.entities) == entities
    assert er.async_entries_for_config_entry(registry, home.entry.entry_id) == []
