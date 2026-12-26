"""The rules of the sensors and of the source selection, without Home Assistant."""

import math
from datetime import UTC, datetime, timedelta

import pytest

from custom_components.predictive_regulator.inputs import (
    Battery,
    Measure,
    Reading,
    Selection,
    SensorSnapshot,
    SourceId,
    SourceKind,
    battery_issue,
    number_missing_since,
    select_source,
    sensor_reading,
    silence_issue,
)

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
LIMIT = timedelta(hours=2)
SECOND = timedelta(seconds=1)
NO_BATTERY = Battery()
SOURCE = SourceId(SourceKind.SENSOR, device_id="floor-1", entity_id="sensor.floor_1")


def _sensor(
    value: float | None = 21.5,
    *,
    measure: Measure = Measure.TEMPERATURE,
    reported: datetime | None = NOW,
    usable: bool = True,
    battery: Battery = NO_BATTERY,
) -> SensorSnapshot:
    return SensorSnapshot(
        measure=measure,
        value=value,
        last_report=reported,
        entity_usable=usable,
        battery=battery,
    )


def _read(
    sensor: SensorSnapshot, *, now: datetime = NOW, limit: timedelta = LIMIT
) -> Reading | None:
    return sensor_reading(sensor, SOURCE, now=now, silence_limit=limit)


# --- What a reading holds -------------------------------------------------------


def test_reading_holds_value_quality_time_of_the_last_report_and_source() -> None:
    """The time is the one of the last report of the device, not of the evaluation."""
    reported = NOW - timedelta(minutes=40)

    reading = _read(_sensor(21.5, reported=reported))

    assert reading == Reading(value=21.5, quality=1.0, read_at=reported, source=SOURCE)


@pytest.mark.parametrize(
    ("measure", "value"),
    [
        (Measure.TEMPERATURE, -60.0),
        (Measure.TEMPERATURE, 120.0),
        (Measure.HUMIDITY, 0.0),
        (Measure.HUMIDITY, 100.0),
        (Measure.IRRADIANCE, 0.0),
        (Measure.IRRADIANCE, 2000.0),
    ],
)
def test_number_on_a_physical_limit_is_a_value(measure: Measure, value: float) -> None:
    """The limits of a measure belong to it; a dark night gives 0 W/m²."""
    reading = _read(_sensor(value, measure=measure))

    assert reading is not None
    assert reading.value == value


@pytest.mark.parametrize(
    ("measure", "value"),
    [
        (Measure.TEMPERATURE, None),
        (Measure.TEMPERATURE, math.nan),
        (Measure.TEMPERATURE, math.inf),
        (Measure.TEMPERATURE, -math.inf),
        (Measure.TEMPERATURE, -127.0),
        (Measure.TEMPERATURE, -60.1),
        (Measure.TEMPERATURE, 120.1),
        (Measure.HUMIDITY, -0.1),
        (Measure.HUMIDITY, 100.1),
        (Measure.IRRADIANCE, -0.1),
        (Measure.IRRADIANCE, 2000.1),
    ],
)
def test_impossible_or_missing_number_is_no_reading(
    measure: Measure, value: float | None
) -> None:
    """There is no reading with empty fields: no value means no reading."""
    assert _read(_sensor(value, measure=measure)) is None


def test_sensor_with_a_gone_or_disabled_entity_has_no_reading() -> None:
    """The entity is skipped, whatever number is left of it."""
    assert _read(_sensor(21.5, usable=False)) is None


# --- Freshness ------------------------------------------------------------------


@pytest.mark.parametrize(
    "reported",
    [NOW, NOW - LIMIT, NOW + LIMIT + SECOND],
    ids=["now", "on-the-limit", "ahead-of-the-clock"],
)
def test_reading_is_valid_up_to_the_silence_limit(reported: datetime) -> None:
    """An age equal to the limit and a time ahead of the clock are fresh."""
    assert _read(_sensor(reported=reported)) is not None


def test_reading_older_than_the_silence_limit_is_no_reading() -> None:
    """One second over the limit the old number is not used any more."""
    assert _read(_sensor(reported=NOW - LIMIT - SECOND)) is None


def test_silence_limit_is_the_one_of_this_evaluation() -> None:
    """A shorter limit refuses a reading the default limit would take."""
    sensor = _sensor(reported=NOW - timedelta(minutes=20))

    assert _read(sensor) is not None
    assert _read(sensor, limit=timedelta(minutes=15)) is None


def test_sensor_without_a_report_of_its_device_has_no_reading() -> None:
    """A number without the time of a report is not known to be alive."""
    assert _read(_sensor(21.5, reported=None)) is None


# --- Choice of the source -------------------------------------------------------


def _from(
    kind: SourceKind, value: float = 20.0, *, quality: float = 1.0, device: str = "d"
) -> Reading:
    source = SourceId(kind, device_id=device, entity_id=f"sensor.{device}")
    return Reading(value=value, quality=quality, read_at=NOW, source=source)


def _first_and_second(first: SensorSnapshot, second: SensorSnapshot) -> Selection:
    """Choose from a list of two sensors, as one evaluation does."""
    sources = [
        SourceId(SourceKind.SENSOR, device_id=name, entity_id=f"sensor.{name}")
        for name in ("first", "second")
    ]
    readings = [
        sensor_reading(sensor, source, now=NOW, silence_limit=LIMIT)
        for sensor, source in zip((first, second), sources, strict=True)
    ]
    return select_source(readings, threshold=0.0)


GOOD_FIRST = _sensor(21.0)
GOOD_SECOND = _sensor(19.0)
SILENT = _sensor(21.0, reported=NOW - LIMIT - SECOND)


def test_first_source_of_the_list_wins() -> None:
    """The order of the list is the order of preference."""
    chosen = _first_and_second(GOOD_FIRST, GOOD_SECOND).value

    assert chosen is not None
    assert (chosen.value, chosen.source.device_id) == (21.0, "first")


@pytest.mark.parametrize(
    "first",
    [SILENT, _sensor(None), _sensor(-127.0), _sensor(21.0, usable=False)],
    ids=["silent", "no-number", "impossible-number", "entity-gone"],
)
def test_source_without_a_valid_reading_is_passed_over(first: SensorSnapshot) -> None:
    """The next source of the list takes over at once."""
    chosen = _first_and_second(first, GOOD_SECOND).value

    assert chosen is not None
    assert (chosen.value, chosen.source.device_id) == (19.0, "second")


def test_better_source_is_back_with_its_first_valid_reading() -> None:
    """No trial period: one valid reading is enough."""
    fallen_back = _first_and_second(SILENT, GOOD_SECOND).value
    returned = _first_and_second(GOOD_FIRST, GOOD_SECOND).value

    assert fallen_back is not None
    assert returned is not None
    assert fallen_back.source.device_id == "second"
    assert returned.source.device_id == "first"


@pytest.mark.parametrize(
    "readings",
    [[], [None], [None, None]],
    ids=["empty-list", "one-bad", "all-bad"],
)
def test_without_a_valid_reading_the_input_has_no_value(
    readings: list[Reading | None],
) -> None:
    """No old number is kept: the input says that there is no value."""
    assert select_source(readings, threshold=0.0) == Selection(None, None)


def test_old_number_is_not_kept_when_every_source_turns_bad() -> None:
    """The choice remembers nothing of the evaluation before."""
    assert _first_and_second(GOOD_FIRST, GOOD_SECOND).value is not None

    assert _first_and_second(SILENT, SILENT) == Selection(None, None)


@pytest.mark.parametrize(
    ("quality", "threshold", "taken"),
    [(0.0, 0.0, True), (0.5, 0.5, True), (0.45, 0.5, False)],
    ids=["off", "on-the-threshold", "below"],
)
def test_source_below_the_quality_threshold_is_passed_over(
    quality: float, threshold: float, taken: bool
) -> None:
    """A quality equal to the threshold is enough; the threshold 0 refuses nothing."""
    first = _from(SourceKind.VIRTUAL, quality=quality, device="first")
    second = _from(SourceKind.SENSOR, device="second")

    chosen = select_source([first, second], threshold=threshold).value

    assert chosen == (first if taken else second)


def test_highest_quality_threshold_still_takes_a_sensor() -> None:
    """No threshold the administrator can set refuses a measuring sensor."""
    reading = _read(_sensor())

    assert reading is not None
    assert select_source([reading], threshold=1.0).value == reading


def test_quality_threshold_does_not_apply_to_the_measurement() -> None:
    """The lockout gets the measured number also when control does not take it."""
    measured = _from(SourceKind.SENSOR, quality=0.4)

    selection = select_source([measured], threshold=0.5)

    assert selection == Selection(value=None, measurement=measured)


@pytest.mark.parametrize("kind", list(SourceKind))
def test_only_a_sensor_gives_a_measurement(kind: SourceKind) -> None:
    """Also a kind added later is not measured until the rule says so."""
    reading = _from(kind)

    selection = select_source([reading], threshold=0.0)

    assert selection.value == reading
    assert selection.measurement == (reading if kind is SourceKind.SENSOR else None)


def test_measurement_is_the_first_sensor_behind_a_chosen_other_source() -> None:
    """A virtual value on top of the list leaves the measurement to the sensor."""
    virtual = _from(SourceKind.VIRTUAL, 24.0, device="virtual")
    curve = _from(SourceKind.HEATING_CURVE, 30.0, device="curve")
    first = _from(SourceKind.SENSOR, 22.0, device="first")
    second = _from(SourceKind.SENSOR, 23.0, device="second")

    selection = select_source([virtual, curve, None, first, second], threshold=0.0)

    assert selection == Selection(value=virtual, measurement=first)


# --- Time without a correct number ----------------------------------------------

EARLIER = NOW - timedelta(hours=1)


@pytest.mark.parametrize(
    "sensor",
    [_sensor(None), _sensor(-127.0), _sensor(21.0, usable=False)],
    ids=["no-number", "impossible-number", "entity-gone"],
)
def test_time_without_a_number_runs_from_the_first_evaluation_that_finds_it(
    sensor: SensorSnapshot,
) -> None:
    """Later evaluations keep that moment, also when the wrong number changes."""
    first = number_missing_since(sensor, None, now=EARLIER)
    later = number_missing_since(sensor, first, now=NOW)

    assert first == EARLIER
    assert later == EARLIER


def test_correct_number_ends_the_time_without_one() -> None:
    """The count starts anew after a correct number, however old its report is."""
    found = number_missing_since(_sensor(None), None, now=EARLIER)
    cleared = number_missing_since(SILENT, found, now=NOW)
    again = number_missing_since(_sensor(None), cleared, now=NOW + SECOND)

    assert cleared is None
    assert again == NOW + SECOND


# --- Issue about silence --------------------------------------------------------


def _issue(
    sensor: SensorSnapshot,
    *,
    missing_since: datetime | None = None,
    active: bool = False,
) -> bool:
    return silence_issue(
        sensor,
        missing_since=missing_since,
        active=active,
        now=NOW,
        silence_limit=LIMIT,
    )


@pytest.mark.parametrize(
    ("silent_for", "issue"),
    [(LIMIT, False), (LIMIT + SECOND, True)],
    ids=["on-the-limit", "over-the-limit"],
)
def test_issue_appears_when_the_sensor_is_silent_over_the_limit(
    silent_for: timedelta, issue: bool
) -> None:
    """Silence is measured from the last report of the device."""
    assert _issue(_sensor(reported=NOW - silent_for)) is issue


@pytest.mark.parametrize(
    ("missing_for", "issue"),
    [
        (timedelta(minutes=1), False),
        (LIMIT, False),
        (LIMIT + SECOND, True),
    ],
    ids=["one-minute", "on-the-limit", "over-the-limit"],
)
def test_issue_appears_when_the_number_is_missing_over_the_limit(
    missing_for: timedelta, issue: bool
) -> None:
    """A device that keeps reporting does not hide a sensor without a number."""
    assert _issue(_sensor(None), missing_since=NOW - missing_for) is issue


@pytest.mark.parametrize(
    "value", [None, -127.0], ids=["no-number", "impossible-number"]
)
@pytest.mark.parametrize(
    ("missing_for", "issue"),
    [
        (timedelta(minutes=1), False),
        (LIMIT, False),
        (LIMIT + SECOND, True),
    ],
    ids=["one-minute", "on-the-limit", "over-the-limit"],
)
def test_silence_of_the_device_does_not_count_without_a_number(
    value: float | None, missing_for: timedelta, issue: bool
) -> None:
    """Only the time without a number counts, however old the last report is."""
    sensor = _sensor(value, reported=NOW - timedelta(days=3))

    assert _issue(sensor, missing_since=NOW - missing_for) is issue


def test_sensor_without_any_report_gets_the_issue_after_the_limit() -> None:
    """With no state at all only the time without a number counts."""
    sensor = _sensor(None, reported=None)

    assert not _issue(sensor, missing_since=NOW - LIMIT)
    assert _issue(sensor, missing_since=NOW - LIMIT - SECOND)


def test_changing_impossible_numbers_do_not_start_the_count_again() -> None:
    """-127 and then -126 are one time without a correct number."""
    start = NOW - LIMIT - SECOND
    since = number_missing_since(_sensor(-127.0, reported=start), None, now=start)
    since = number_missing_since(_sensor(-126.0), since, now=NOW)

    assert _issue(_sensor(-126.0), missing_since=since)


def test_issue_appears_at_once_when_the_entity_is_gone_or_disabled() -> None:
    """Nothing will come from it, so there is nothing to wait for."""
    assert _issue(_sensor(None, usable=False), missing_since=NOW)


@pytest.mark.parametrize(
    "sensor",
    [_sensor(None), _sensor(-127.0), _sensor(21.0, reported=None), SILENT],
    ids=["unavailable", "impossible-number", "no-report", "old-number"],
)
def test_existing_issue_stays_until_a_valid_reading(sensor: SensorSnapshot) -> None:
    """Turning unavailable, or a fresh state without a number, does not end it."""
    missing_since = number_missing_since(sensor, None, now=NOW - timedelta(minutes=1))

    assert _issue(sensor, missing_since=missing_since, active=True)


@pytest.mark.parametrize("active", [False, True])
def test_valid_fresh_reading_has_no_issue(active: bool) -> None:
    """An existing issue goes with the first valid reading."""
    assert not _issue(_sensor(reported=NOW - LIMIT), active=active)


# --- Issue about the battery ----------------------------------------------------


@pytest.mark.parametrize(
    ("battery", "issue"),
    [
        (Battery(percents=(5.0,)), False),
        (Battery(percents=(4.9,)), True),
        (Battery(percents=(0.0,)), True),
        (Battery(percents=(6.0,)), False),
        (Battery(low_flags=(True,)), True),
        (Battery(low_flags=(False,)), False),
        (Battery(low_flags=(False, True)), True),
        (Battery(percents=(50.0,), low_flags=(True,)), False),
        (Battery(percents=(90.0, 3.0)), True),
        (Battery(), False),
    ],
    ids=[
        "exactly-5",
        "below-5",
        "empty",
        "above-5",
        "low-state-only",
        "fine-state-only",
        "one-of-two-states-low",
        "percent-before-low-state",
        "lowest-of-two-counts",
        "no-battery-entity",
    ],
)
def test_issue_appears_below_5_percent_or_on_the_low_state(
    battery: Battery, issue: bool
) -> None:
    """Percents decide; the low state speaks only when there are none."""
    assert battery_issue(battery, active=False) is issue


@pytest.mark.parametrize(
    ("battery", "issue"),
    [
        (Battery(percents=(None,)), False),
        (Battery(percents=(-1.0,)), False),
        (Battery(percents=(101.0,)), False),
        (Battery(percents=(math.nan,)), False),
        (Battery(low_flags=(None,)), False),
        (Battery(percents=(3.0, None)), True),
        (Battery(percents=(None,), low_flags=(True,)), True),
        (Battery(percents=(101.0,), low_flags=(True,)), True),
        (Battery(percents=(90.0, None)), False),
    ],
    ids=[
        "unavailable",
        "below-zero",
        "over-100",
        "nan",
        "state-unavailable",
        "low-next-to-unread",
        "unread-percent-and-low-state",
        "impossible-percent-and-low-state",
        "full-next-to-unread",
    ],
)
def test_entities_with_a_reading_decide_whether_the_issue_appears(
    battery: Battery, issue: bool
) -> None:
    """An entity without a reading raises nothing and hides nothing."""
    assert battery_issue(battery, active=False) is issue


@pytest.mark.parametrize(
    ("battery", "issue"),
    [
        (Battery(percents=(6.0,)), True),
        (Battery(percents=(19.9,)), True),
        (Battery(percents=(20.0,)), False),
        (Battery(percents=(100.0, 19.0)), True),
        (Battery(low_flags=(False,)), False),
        (Battery(low_flags=(True,)), True),
        (Battery(low_flags=(False, True)), True),
        (Battery(percents=(90.0,), low_flags=(True,)), False),
    ],
    ids=[
        "just-above-5",
        "just-below-20",
        "exactly-20",
        "lowest-still-low",
        "fine-state-only",
        "low-state-only",
        "one-of-two-states-low",
        "percent-before-low-state",
    ],
)
def test_existing_issue_goes_only_from_20_percent_or_on_the_fine_state(
    battery: Battery, issue: bool
) -> None:
    """A level moving around 5% does not make the issue blink."""
    assert battery_issue(battery, active=True) is issue


@pytest.mark.parametrize(
    "battery",
    [
        Battery(percents=(None,)),
        Battery(percents=(101.0,)),
        Battery(percents=(-1.0,)),
        Battery(percents=(None, 90.0)),
        Battery(percents=(None,), low_flags=(False,)),
        Battery(percents=(90.0,), low_flags=(None,)),
        Battery(low_flags=(None, False)),
    ],
    ids=[
        "no-reading-at-all",
        "over-100",
        "below-zero",
        "weak-one-silent-other-full",
        "percent-silent-state-fine",
        "state-silent",
        "one-of-two-states-silent",
    ],
)
def test_existing_issue_stays_while_any_entity_is_without_a_reading(
    battery: Battery,
) -> None:
    """A missing reading may be the dying battery itself."""
    assert battery_issue(battery, active=True)


def test_existing_issue_goes_once_the_silent_entity_is_disabled() -> None:
    """A disabled entity is none of the sensor, so the other one decides alone."""
    with_the_silent_one = Battery(percents=(None, 90.0))
    without_it = Battery(percents=(90.0,))

    assert battery_issue(with_the_silent_one, active=True)
    assert not battery_issue(without_it, active=True)


def test_existing_issue_goes_when_no_battery_entity_is_left() -> None:
    """A sensor without a battery entity, such as one on mains, has no battery."""
    assert not battery_issue(Battery(), active=True)


def test_sensor_with_a_low_battery_is_still_read() -> None:
    """Only silence takes a sensor out of use."""
    sensor = _sensor(21.5, battery=Battery(percents=(3.0,)))

    assert battery_issue(sensor.battery, active=False)
    assert _read(sensor) is not None
