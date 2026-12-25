"""The evaluation of the sensors and inputs in the cycle, on states and registries."""

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components.predictive_regulator import input_monitor as monitor
from custom_components.predictive_regulator import inputs, schema
from custom_components.predictive_regulator.const import DOMAIN
from custom_components.predictive_regulator.inputs import (
    Battery,
    InputId,
    Quantity,
    Reading,
    Selection,
    SourceId,
    SourceKind,
)
from custom_components.predictive_regulator.registry import ValueEdit

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from homeassistant.core import HomeAssistant

    from tests.conftest import Configure, Home

FLOOR = InputId(Quantity.FLOOR_TEMPERATURE, "z1")
WATER = InputId(Quantity.WATER_TEMPERATURE, "c1")
OUTDOOR = InputId(Quantity.OUTDOOR_TEMPERATURE)
SOLAR = InputId(Quantity.SOLAR_IRRADIANCE)
NO_VALUE = Selection(value=None, measurement=None)
# Longer than the default silence limit of 2 hours, also after one cycle.
SILENCE = timedelta(hours=2, minutes=5)


def _source(device_id: str) -> SourceId:
    return SourceId(SourceKind.SENSOR, device_id, f"sensor.{device_id}")


def _input(home: Home, input_id: InputId) -> Selection:
    evaluation = home.entry.runtime_data.evaluation
    assert evaluation is not None
    return evaluation.inputs[input_id]


def _chosen(home: Home, input_id: InputId = FLOOR) -> str | None:
    """Return the sensor the input takes its value from, None when it has none."""
    value = _input(home, input_id).value
    return None if value is None else value.source.device_id


def _value(home: Home, input_id: InputId = FLOOR) -> float | None:
    value = _input(home, input_id).value
    return None if value is None else value.value


def _sensor(home: Home, device_id: str) -> monitor.SensorState:
    evaluation = home.entry.runtime_data.evaluation
    assert evaluation is not None
    return evaluation.sensors[device_id]


def _missing_since(home: Home, device_id: str) -> datetime | None:
    return _sensor(home, device_id).missing_since


def _floor_of_two(home: Home) -> tuple[str, str]:
    """A zone whose floor list is f1, then f2; return their entity_ids."""
    first = home.sensor("f1")
    second = home.sensor("f2")
    home.circuit("c1")
    home.zone("z1", "c1", "f1", "f2")
    return first, second


def _floor_of_one(home: Home, device: str | None = None) -> str:
    """A zone whose floor list is f1 alone; return its entity_id."""
    entity_id = home.sensor("f1", device=device)
    home.circuit("c1")
    home.zone("z1", "c1", "f1")
    return entity_id


# --- The choice of the source ---------------------------------------------------------


async def test_input_takes_the_next_source_while_the_first_is_silent(
    home: Home,
) -> None:
    """A better source that reports again is back at the next cycle."""
    first, second = _floor_of_two(home)
    await home.setup()
    home.report(first, "21", "°C")
    home.report(second, "22", "°C")
    await home.cycle()
    assert _chosen(home) == "f1"

    await home.cycle(SILENCE)
    home.report(second, "22", "°C")
    await home.cycle()
    assert (_chosen(home), _value(home)) == ("f2", 22.0)

    home.report(first, "21.5", "°C")
    await home.cycle()
    assert (_chosen(home), _value(home)) == ("f1", 21.5)


async def test_input_without_a_good_source_says_no_value_and_keeps_no_old_number(
    home: Home,
) -> None:
    """The cycle goes on."""
    first, second = _floor_of_two(home)
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle()
    assert _value(home) == 21.0

    home.report(first, "unavailable")
    home.report(second, "unavailable")
    await home.cycle()

    assert _input(home, FLOOR) == NO_VALUE
    assert home.entry.runtime_data.cycle_count == 2


async def test_input_with_an_empty_list_has_no_value(home: Home) -> None:
    """Every zone, circuit and the home have their inputs from the start."""
    home.sensor("f1")
    home.circuit("c1")
    home.zone("z1", "c1")
    await home.setup()

    await home.cycle()

    for input_id in (FLOOR, WATER, OUTDOOR, SOLAR):
        assert _input(home, input_id) == NO_VALUE, input_id


@pytest.mark.parametrize(
    "death",
    [
        "removed",
        "disabled",
        "removed before a reload",
        "of a wrong class before a reload",
        "sensor removed from the regulator",
    ],
)
async def test_dead_first_source_is_passed_over(
    hass: HomeAssistant, home: Home, death: str
) -> None:
    """Also while the entity of an earlier state still has one."""
    first, second = _floor_of_two(home)
    await home.setup()
    registry = er.async_get(hass)
    if death.startswith("removed"):
        registry.async_remove(first)
    elif death == "disabled":
        registry.async_update_entity(first, disabled_by=er.RegistryEntryDisabler.USER)
    elif death == "of a wrong class before a reload":
        registry.async_update_entity(first, device_class="humidity")
    else:
        assert hass.config_entries.async_remove_subentry(home.entry, "f1")
        await hass.async_block_till_done()
    if death.endswith("before a reload"):
        await home.reload()
    home.report(first, "21", "°C")
    home.report(second, "22", "°C")

    await home.cycle()

    assert (_chosen(home), _value(home)) == ("f2", 22.0)


@pytest.mark.parametrize("change", ["removed", "disabled"])
async def test_entity_gone_or_disabled_while_loaded_is_not_usable(
    hass: HomeAssistant, home: Home, change: str
) -> None:
    """Silence is not waited for then; the next cycle sees it without a reload."""
    first = _floor_of_one(home)
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle()
    snapshot = _sensor(home, "f1").snapshot
    assert snapshot is not None
    assert snapshot.entity_usable

    registry = er.async_get(hass)
    if change == "removed":
        registry.async_remove(first)
    else:
        registry.async_update_entity(first, disabled_by=er.RegistryEntryDisabler.USER)
    await home.cycle()

    snapshot = _sensor(home, "f1").snapshot
    assert snapshot is not None
    assert not snapshot.entity_usable
    assert _value(home) is None


async def test_dead_first_source_of_a_list_of_the_home_is_passed_over(
    hass: HomeAssistant, home: Home
) -> None:
    """The lists of the home are in the options."""
    first = home.sensor("o1")
    second = home.sensor("o2")
    home.home_lists(outdoor=("o1", "o2"))
    await home.setup()
    er.async_get(hass).async_remove(first)
    home.report(first, "1", "°C")
    home.report(second, "2", "°C")

    await home.cycle()

    assert (_chosen(home, OUTDOOR), _value(home, OUTDOOR)) == ("o2", 2.0)


async def test_every_quantity_takes_its_own_list(home: Home) -> None:
    """The floor, the water of a circuit, the outdoor temperature and the sun."""
    floor = home.sensor("f1")
    water = home.sensor("w1")
    outdoor = home.sensor("o1")
    solar = home.sensor("s1", kind="solar_sensor")
    home.circuit("c1", "w1")
    home.zone("z1", "c1", "f1")
    home.home_lists(outdoor=("o1",), solar=("s1",))
    await home.setup()
    home.report(floor, "23", "°C")
    home.report(water, "31", "°C")
    home.report(outdoor, "-3", "°C")
    home.report(solar, "450", "W/m²")

    await home.cycle()

    assert {key: _value(home, key) for key in (FLOOR, WATER, OUTDOOR, SOLAR)} == {
        FLOOR: 23.0,
        WATER: 31.0,
        OUTDOOR: -3.0,
        SOLAR: 450.0,
    }


# --- What a value carries -------------------------------------------------------------


async def test_input_has_the_value_its_quality_the_time_of_reading_and_the_source(
    home: Home,
) -> None:
    """The time is that of the report, not that of the evaluation."""
    first = _floor_of_one(home)
    await home.setup()
    home.report(first, "21", "°C")
    reported = dt_util.utcnow()

    await home.cycle()

    evaluation = home.entry.runtime_data.evaluation
    assert evaluation is not None
    assert evaluation.time == reported + timedelta(minutes=5)
    reading = Reading(value=21.0, quality=1.0, read_at=reported, source=_source("f1"))
    assert evaluation.inputs[FLOOR] == Selection(value=reading, measurement=reading)


# --- The sign of life -----------------------------------------------------------------


async def test_time_of_reading_is_the_latest_report_of_the_device(home: Home) -> None:
    """Humidity keeps a temperature older than the limit alive."""
    device = home.device("air")
    first = _floor_of_one(home, device)
    home.entity("sensor.damp", "humidity", device=device)
    home.entity("sensor.signal", "signal_strength", device=device)
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle(timedelta(minutes=50))
    home.report("sensor.signal", "-60", "dBm")
    await home.cycle(timedelta(minutes=50))
    home.report("sensor.damp", "40", "%")
    reported = dt_util.utcnow()

    await home.cycle(timedelta(minutes=100))

    value = _input(home, FLOOR).value
    assert value is not None
    assert (value.value, value.read_at) == (21.0, reported)


async def test_same_number_reported_again_keeps_the_sensor_alive(
    hass: HomeAssistant, home: Home
) -> None:
    """Freshness counts from the report, not from the last change of the number."""
    first = _floor_of_one(home)
    await home.setup()
    home.report(first, "21", "°C")
    changed = dt_util.utcnow()
    await home.cycle(timedelta(minutes=110))
    home.report(first, "21", "°C")
    state = hass.states.get(first)
    assert state is not None
    assert state.last_changed == changed

    await home.cycle(timedelta(minutes=110))

    assert _value(home) == 21.0


@pytest.mark.parametrize(
    ("sign", "alive"),
    [
        ("binary sensor of the device", True),
        ("switch of the device", False),
        ("sensor of another integration on the device", False),
        ("unavailable sensor of the device", False),
        ("unknown sensor of the device", False),
        ("disabled sensor of the device", False),
        ("sensor of the parent device", False),
        ("sensor of a child device", False),
    ],
)
async def test_only_a_reading_of_the_own_device_keeps_a_sensor_alive(
    home: Home, sign: str, alive: bool
) -> None:
    """The sign comes after the sensor itself has been silent past the limit."""
    parent = home.device("board")
    device = home.device("probe", parent=parent)
    if sign == "sensor of a child device":
        # A child device has no children, so this sensor is on a main device.
        device = home.device("board-2")
    first = _floor_of_one(home, device)
    value = "5"
    other = "sensor.other"
    if sign == "binary sensor of the device":
        other, value = "binary_sensor.other", "on"
        home.entity(other, "motion", device=device)
    elif sign == "switch of the device":
        other, value = "switch.other", "on"
        home.entity(other, device=device)
    elif sign == "sensor of another integration on the device":
        home.entity(other, device=device, integration="template")
    elif sign == "disabled sensor of the device":
        home.entity(other, device=device, disabled=True)
    elif sign == "sensor of the parent device":
        home.entity(other, device=parent)
    elif sign == "sensor of a child device":
        home.entity(other, device=home.device("part", parent=device))
    else:
        home.entity(other, device=device)
        value = sign.split()[0]
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle()
    assert _value(home) == 21.0

    await home.cycle(SILENCE)
    home.report(other, value)
    await home.cycle()

    assert _value(home) == (21.0 if alive else None)


@pytest.mark.parametrize("change", ["removed", "disabled", "moved"])
async def test_entity_that_left_the_device_is_no_sign_of_life_from_the_next_cycle(
    hass: HomeAssistant, home: Home, change: str
) -> None:
    """The registries are read at every evaluation, without a reload."""
    device = home.device("air")
    first = _floor_of_one(home, device)
    home.entity("sensor.damp", "humidity", device=device)
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle(SILENCE)
    home.report("sensor.damp", "40", "%")
    await home.cycle()
    assert _value(home) == 21.0

    registry = er.async_get(hass)
    if change == "removed":
        registry.async_remove("sensor.damp")
    elif change == "disabled":
        registry.async_update_entity(
            "sensor.damp", disabled_by=er.RegistryEntryDisabler.USER
        )
    else:
        registry.async_update_entity("sensor.damp", device_id=home.device("other"))
    home.report("sensor.damp", "41", "%")
    await home.cycle()

    assert _value(home) is None


async def test_sensor_without_a_device_counts_only_its_own_reports(
    home: Home,
) -> None:
    """Such an entity shares no sign of life."""
    first = home.sensor("f1", deviceless=True)
    home.entity("sensor.other")
    home.circuit("c1")
    home.zone("z1", "c1", "f1")
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle()
    assert _value(home) == 21.0

    await home.cycle(SILENCE)
    home.report("sensor.other", "5")
    await home.cycle()
    assert _value(home) is None

    home.report(first, "21", "°C")
    await home.cycle()
    assert _value(home) == 21.0


# --- The number and its unit ----------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "reported", "unit", "value"),
    [
        ("temperature_sensor", "21.5", "°C", 21.5),
        ("temperature_sensor", "77", "°F", 25.0),
        ("temperature_sensor", "298.15", "K", 25.0),
        ("temperature_sensor", "-60", "°C", -60.0),
        ("temperature_sensor", "120", "°C", 120.0),
        ("temperature_sensor", "-127", "°C", None),
        ("temperature_sensor", "120.1", "°C", None),
        ("temperature_sensor", "nan", "°C", None),
        ("temperature_sensor", "inf", "°F", None),
        ("temperature_sensor", "unavailable", "°C", None),
        ("temperature_sensor", "unknown", "°C", None),
        ("temperature_sensor", "warm", "°C", None),
        ("temperature_sensor", "21", None, None),
        ("temperature_sensor", "21", "mK", None),
        ("humidity_sensor", "55", "%", 55.0),
        ("humidity_sensor", "55", None, None),
        ("humidity_sensor", "101", "%", None),
        ("solar_sensor", "0", "W/m²", 0.0),
        ("solar_sensor", "500", "lx", None),
        ("solar_sensor", "100", "BTU/(h⋅ft²)", None),
        ("solar_sensor", "2000.1", "W/m²", None),
    ],
)
async def test_reading_needs_a_possible_number_in_a_known_unit(
    home: Home, kind: str, reported: str, unit: str | None, value: float | None
) -> None:
    """Temperatures are converted to °C; the reading of the sensor is kept."""
    entity_id = home.sensor("x1", kind=kind)
    await home.setup()
    home.report(entity_id, reported, unit)

    await home.cycle()

    reading = _sensor(home, "x1").reading
    if value is None:
        assert reading is None
    else:
        assert reading is not None
        assert reading.value == pytest.approx(value)


async def test_unit_that_is_no_text_is_no_number(
    hass: HomeAssistant, home: Home
) -> None:
    """A state set by hand can carry anything; the evaluation goes on."""
    entity_id = home.sensor("x1")
    await home.setup()
    attributes: dict[str, object] = {"unit_of_measurement": ["°C"]}
    hass.states.async_set(entity_id, "21", attributes)

    await home.cycle()

    state = _sensor(home, "x1")
    assert state.snapshot is not None
    assert state.reading is None


# --- The rules of the home ------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "rejected"),
    [
        ("floor_quality_threshold", FLOOR),
        ("water_quality_threshold", WATER),
        ("outdoor_quality_threshold", OUTDOOR),
        ("solar_quality_threshold", SOLAR),
    ],
)
async def test_threshold_of_a_quantity_refuses_low_quality_of_that_quantity_only(
    home: Home,
    configure: Configure,
    monkeypatch: pytest.MonkeyPatch,
    key: str,
    rejected: InputId,
) -> None:
    """The measurement stays for the lockout; no reload, the next cycle has it."""
    # A sensor has the full quality, so a low one stands for a computed source.
    monkeypatch.setattr(inputs, "SENSOR_QUALITY", 0.4)
    entities = [home.sensor("f1"), home.sensor("w1"), home.sensor("o1")]
    solar = home.sensor("s1", kind="solar_sensor")
    home.circuit("c1", "w1")
    home.zone("z1", "c1", "f1")
    home.home_lists(outdoor=("o1",), solar=("s1",))
    await home.setup()
    for entity_id in entities:
        home.report(entity_id, "20", "°C")
    home.report(solar, "200", "W/m²")
    await home.cycle()
    runtime = home.entry.runtime_data
    everything = (FLOOR, WATER, OUTDOOR, SOLAR)
    assert all(_value(home, item) is not None for item in everything)

    await configure.write(home.entry, ValueEdit(key, 0.5))
    await home.cycle()

    assert home.entry.runtime_data is runtime
    assert [item for item in everything if _value(home, item) is None] == [rejected]
    assert _input(home, rejected).measurement is not None


async def test_new_silence_limit_applies_from_the_next_cycle_without_a_reload(
    home: Home, configure: Configure
) -> None:
    """A shorter limit drops the reading, a longer one takes it back."""
    first = _floor_of_one(home)
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle(timedelta(minutes=40))
    runtime = home.entry.runtime_data
    assert _value(home) == 21.0

    await configure.write(home.entry, ValueEdit("silence_limit", 30.0))
    assert _value(home) == 21.0
    await home.cycle()
    assert _value(home) is None

    await configure.write(home.entry, ValueEdit("silence_limit", 60.0))
    await home.cycle()
    assert _value(home) == 21.0
    assert home.entry.runtime_data is runtime


# --- Which sensors and when -----------------------------------------------------------


async def test_every_sensor_of_the_regulator_is_evaluated_and_no_switch(
    home: Home,
) -> None:
    """Also a reserve, sensors of zones without a valve and one with no role."""
    home.circuit("c1")
    home.zone("z1", "c1", "floor", "reserve")
    home.zone("z2", "c1")
    # Its circuit is gone, so the model leaves the zone out.
    home.zone("z3", "no-circuit")
    home.switch("valve")
    home.sensor("floor")
    home.sensor("reserve")
    home.sensor("air")
    home.sensor("damp", kind="humidity_sensor")
    home.sensor("cellar", kind="humidity_sensor")
    home.sensor("lost")
    home.sensor("spare")
    home.sensor("sun", kind="solar_sensor")
    home.room("r1", "z1", "valve", "air", "damp")
    home.room("r2", "z2", "cellar")
    home.room("r3", "z3", "lost")
    await home.setup()

    await home.cycle()

    evaluation = home.entry.runtime_data.evaluation
    assert evaluation is not None
    assert set(evaluation.sensors) == {
        "floor",
        "reserve",
        "air",
        "damp",
        "cellar",
        "lost",
        "spare",
        "sun",
    }


async def test_nothing_is_evaluated_until_home_assistant_is_fully_started(
    hass: HomeAssistant, home: Home
) -> None:
    """While it starts, the states of other integrations are not there yet."""
    first = _floor_of_one(home)
    hass.set_state(CoreState.starting)
    await home.setup()
    home.report(first, "21", "°C")

    await home.cycle()

    assert home.entry.runtime_data.cycle_count == 1
    assert home.entry.runtime_data.evaluation is None

    hass.set_state(CoreState.running)
    await home.cycle()
    assert _value(home) == 21.0


async def test_after_a_reload_the_inputs_are_evaluated_at_the_next_cycle(
    home: Home,
) -> None:
    """Not sooner, also while Home Assistant runs."""
    first = _floor_of_one(home)
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle()

    await home.reload()

    assert home.entry.runtime_data.evaluation is None
    await home.cycle()
    assert _value(home) == 21.0


# --- Since when there is no number ----------------------------------------------------


async def test_time_without_a_number_starts_at_the_first_evaluation_that_finds_it(
    home: Home,
) -> None:
    """Changes between states without a number keep it; a number ends it."""
    first = _floor_of_one(home)
    await home.setup()
    home.report(first, "21", "°C")
    await home.cycle()
    assert _missing_since(home, "f1") is None

    home.report(first, "unavailable")
    await home.cycle()
    started = dt_util.utcnow()
    assert _missing_since(home, "f1") == started
    for state in ("unknown", "-127", "-126", "unavailable"):
        home.report(first, state, "°C")
        await home.cycle()
        assert _missing_since(home, "f1") == started, state

    home.report(first, "21", "°C")
    await home.cycle()
    assert _missing_since(home, "f1") is None

    home.report(first, "unavailable")
    await home.cycle()
    assert _missing_since(home, "f1") == dt_util.utcnow()


async def test_sensor_without_any_state_has_no_number_from_the_first_evaluation(
    home: Home,
) -> None:
    """Two sensors of one device count apart."""
    device = home.device("air")
    home.sensor("x1", device=device)
    second = home.sensor("x2", device=device)
    await home.setup()
    home.report(second, "21", "°C")
    await home.cycle()
    first_evaluation = dt_util.utcnow()

    home.report(second, "unavailable")
    await home.cycle()

    assert _missing_since(home, "x1") == first_evaluation
    assert _missing_since(home, "x2") == dt_util.utcnow()


async def test_reload_counts_the_time_without_a_number_from_the_start(
    home: Home,
) -> None:
    """The memory is that of the loaded entry."""
    home.sensor("x1")
    await home.setup()
    await home.cycle()

    await home.reload()
    await home.cycle()

    assert _missing_since(home, "x1") == dt_util.utcnow()


# --- Batteries ------------------------------------------------------------------------


def _levels(readings: Sequence[float | None]) -> list[float]:
    return sorted(item for item in readings if item is not None)


async def test_battery_of_a_sensor_is_that_of_its_device_and_of_the_parent(
    hass: HomeAssistant, home: Home
) -> None:
    """From any integration, percent and yes/no; an entity without a reading counts."""
    parent = home.device("board")
    device = home.device("probe", parent=parent)
    _floor_of_one(home, device)
    home.entity("sensor.own", "battery", device=device)
    home.entity("sensor.of_board", "battery", device=parent, integration="mqtt")
    home.entity("sensor.silent", "battery", device=device)
    home.entity("sensor.volts", "battery", device=device)
    home.entity("sensor.off", "battery", device=device, disabled=True)
    home.entity("sensor.voltage", "voltage", device=device)
    home.entity("sensor.renamed", device=device)
    er.async_get(hass).async_update_entity("sensor.renamed", device_class="battery")
    # Another part of the board, beside the sensor.
    home.entity("sensor.part", "battery", device=home.device("part", parent=parent))
    home.entity("binary_sensor.low", "battery", device=parent)
    home.entity("binary_sensor.mute", "battery", device=device)
    await home.setup()
    home.report("sensor.own", "80", "%")
    home.report("sensor.of_board", "60", "%")
    home.report("sensor.silent", "unavailable", "%")
    home.report("sensor.volts", "3", "V")
    home.report("sensor.off", "1", "%")
    home.report("sensor.voltage", "2", "%")
    home.report("sensor.renamed", "70", "%")
    home.report("sensor.part", "4", "%")
    home.report("binary_sensor.low", "on")
    home.report("binary_sensor.mute", "unknown")

    await home.cycle()

    snapshot = _sensor(home, "f1").snapshot
    assert snapshot is not None
    battery = snapshot.battery
    assert _levels(battery.percents) == [60.0, 70.0, 80.0]
    # The silent one and the one in volts have no reading.
    assert len(battery.percents) == 5
    assert sorted(battery.low_flags, key=str) == [None, True]


async def test_sensor_without_a_battery_entity_has_an_empty_battery(
    home: Home,
) -> None:
    """Also one without a device."""
    home.sensor("x1")
    home.sensor("x2", deviceless=True)
    await home.setup()

    await home.cycle()

    for device_id in ("x1", "x2"):
        snapshot = _sensor(home, device_id).snapshot
        assert snapshot is not None
        assert snapshot.battery == Battery()


@pytest.mark.parametrize(
    ("entity_id", "battery"),
    [
        ("sensor.battery", Battery(percents=(None,))),
        ("binary_sensor.battery", Battery(low_flags=(None,))),
    ],
)
async def test_battery_entity_without_a_state_does_not_cost_the_sensor_its_value(
    home: Home, entity_id: str, battery: Battery
) -> None:
    """An entity just added is a battery without a reading."""
    device = home.device("probe")
    first = _floor_of_one(home, device)
    home.entity(entity_id, "battery", device=device)
    await home.setup()
    home.report(first, "21", "°C")

    await home.cycle()

    assert _value(home) == 21.0
    snapshot = _sensor(home, "f1").snapshot
    assert snapshot is not None
    assert snapshot.battery == battery


async def test_battery_said_to_be_in_order_is_a_reading(home: Home) -> None:
    """Without it the issue about a low battery would never go."""
    device = home.device("probe")
    _floor_of_one(home, device)
    home.entity("binary_sensor.battery", "battery", device=device)
    await home.setup()
    home.report("binary_sensor.battery", "off")

    await home.cycle()

    snapshot = _sensor(home, "f1").snapshot
    assert snapshot is not None
    assert snapshot.battery == Battery(low_flags=(False,))


async def test_entity_the_administrator_gave_another_class_is_no_battery(
    hass: HomeAssistant, home: Home
) -> None:
    """The class of the administrator goes before that of the integration."""
    device = home.device("probe")
    _floor_of_one(home, device)
    home.entity("sensor.battery", "battery", device=device)
    er.async_get(hass).async_update_entity("sensor.battery", device_class="voltage")
    await home.setup()
    home.report("sensor.battery", "4", "%")

    await home.cycle()

    snapshot = _sensor(home, "f1").snapshot
    assert snapshot is not None
    assert snapshot.battery == Battery()


# --- What the cycle leaves alone ------------------------------------------------------


async def test_choosing_sources_creates_no_entity_and_no_state(
    hass: HomeAssistant, home: Home
) -> None:
    """Also after the source changed."""
    first, second = _floor_of_two(home)
    await home.setup()
    home.report(first, "21", "°C")
    home.report(second, "22", "°C")
    states = sorted(hass.states.async_entity_ids())
    registry = er.async_get(hass)
    entities = sorted(registry.entities)

    await home.cycle()
    home.report(first, "unavailable")
    await home.cycle()

    assert _chosen(home) == "f2"
    assert sorted(hass.states.async_entity_ids()) == states
    assert sorted(registry.entities) == entities
    assert er.async_entries_for_config_entry(registry, home.entry.entry_id) == []
    assert [key for key in ir.async_get(hass).issues if key[0] == DOMAIN] == []


# --- A failure of one element ---------------------------------------------------------


async def test_failure_of_one_sensor_leaves_the_others_evaluated(
    home: Home,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The failed sensor counts as without a value and keeps what was remembered."""
    first, second = _floor_of_two(home)
    await home.setup()
    home.report(first, "unavailable")
    home.report(second, "22", "°C")
    await home.cycle()
    since = _missing_since(home, "f1")
    assert since is not None
    home.report(first, "21", "°C")
    read = schema.sensor_snapshot

    def _broken(
        hass: HomeAssistant, entity_id: str, measure: inputs.Measure
    ) -> inputs.SensorSnapshot:
        if entity_id == first:
            raise RuntimeError("broken sensor")
        return read(hass, entity_id, measure)

    monkeypatch.setattr(schema, "sensor_snapshot", _broken)
    await home.cycle()

    failed = _sensor(home, "f1")
    assert (failed.snapshot, failed.reading) == (None, None)
    assert failed.missing_since == since
    assert _chosen(home) == "f2"
    assert "broken sensor" in caplog.text
    assert "sensor.f1" in caplog.text


async def test_failure_of_a_sensor_does_not_restart_its_time_without_a_number(
    home: Home, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next evaluation that works goes on counting."""
    first = _floor_of_one(home)
    await home.setup()
    home.report(first, "unavailable")
    await home.cycle()
    started = dt_util.utcnow()

    def _broken(*args: object) -> inputs.SensorSnapshot:
        raise RuntimeError("broken sensor")

    with monkeypatch.context() as patch:
        patch.setattr(schema, "sensor_snapshot", _broken)
        await home.cycle()
    assert _sensor(home, "f1").snapshot is None
    await home.cycle()

    assert _sensor(home, "f1").snapshot is not None
    assert _missing_since(home, "f1") == started


async def test_failure_of_one_input_leaves_the_others_evaluated(
    home: Home,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The failed input says no value."""
    floor = home.sensor("f1")
    water = home.sensor("w1")
    home.circuit("c1", "w1")
    home.zone("z1", "c1", "f1")
    await home.setup()
    home.report(floor, "21", "°C")
    home.report(water, "31", "°C")
    choose = inputs.select_source

    def _broken(readings: Sequence[Reading | None], *, threshold: float) -> Selection:
        if any(item is not None and item.value == 21.0 for item in readings):
            raise RuntimeError("broken input")
        return choose(readings, threshold=threshold)

    # The monitor calls the name it imported.
    monkeypatch.setattr(f"{monitor.__name__}.select_source", _broken)
    await home.cycle()

    assert _input(home, FLOOR) == NO_VALUE
    assert _value(home, WATER) == 31.0
    assert "broken input" in caplog.text
