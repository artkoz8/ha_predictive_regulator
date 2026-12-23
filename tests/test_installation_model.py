"""Building the installation model without Home Assistant: settings and items."""

import json
from typing import cast

import pytest

from custom_components.predictive_regulator.const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_KIND,
    CONF_OFFSET_LOWER,
    CONF_OFFSET_UPPER,
    CONF_OPEN_STATE,
    CONF_SETPOINT,
    CONF_ZONE_A,
    CONF_ZONE_B,
    CONF_ZONE_ID,
    SETTING_STEP,
    SUBENTRY_CIRCUIT,
    SUBENTRY_COUPLING,
    SUBENTRY_DEVICE,
    SUBENTRY_ROOM,
    SUBENTRY_ZONE,
)
from custom_components.predictive_regulator.installation import (
    RegistryEntity,
    SubentryRecord,
    build_model,
)
from custom_components.predictive_regulator.models import (
    SETTINGS_ITEM_ID,
    Circuit,
    Coupling,
    Device,
    DeviceKind,
    Exclusion,
    ExclusionReason,
    InstallationModel,
    ItemKind,
    OpenState,
    Reference,
    RegulatorSettings,
    Room,
    Zone,
)
from custom_components.predictive_regulator.parameters import is_on_step

DEFAULTS = RegulatorSettings(setpoint=23.5, offset_lower=-1.0, offset_upper=1.0)
INVALID_SETTINGS = Exclusion(
    item_id=SETTINGS_ITEM_ID,
    kind=ItemKind.SETTINGS,
    reason=ExclusionReason.INVALID_SETTINGS,
)


def _build(options: dict[str, object]) -> InstallationModel:
    subentries: list[SubentryRecord] = []
    registry_view: dict[str, RegistryEntity] = {}
    return build_model(subentries, options, registry_view)


def _options(setpoint: object, lower: object, upper: object) -> dict[str, object]:
    return {CONF_SETPOINT: setpoint, CONF_OFFSET_LOWER: lower, CONF_OFFSET_UPPER: upper}


def test_entry_without_options_gets_defaults() -> None:
    """An entry stored before the settings existed takes 23.5, -1.0 and +1.0."""
    assert _build({}) == InstallationModel(settings=DEFAULTS)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({CONF_SETPOINT: 21.0}, RegulatorSettings(21.0, -1.0, 1.0)),
        ({CONF_OFFSET_LOWER: -0.5}, RegulatorSettings(23.5, -0.5, 1.0)),
        ({CONF_OFFSET_UPPER: 1.5}, RegulatorSettings(23.5, -1.0, 1.5)),
    ],
)
def test_missing_key_takes_its_own_default(
    options: dict[str, object], expected: RegulatorSettings
) -> None:
    """Each missing key takes its default; the stored one is kept, nothing excluded."""
    assert _build(options) == InstallationModel(settings=expected)


@pytest.mark.parametrize(
    ("setpoint", "lower", "upper", "expected"),
    [
        # Bounds of the setpoint range are inside it.
        (18.0, -1.0, 1.0, RegulatorSettings(18.0, -1.0, 1.0)),
        (26.0, -1.0, 1.0, RegulatorSettings(26.0, -1.0, 1.0)),
        # 23.3 % 0.1 is not 0, so a remainder check would refuse it.
        (23.3, -1.0, 1.0, RegulatorSettings(23.3, -1.0, 1.0)),
        # 18.1 + 0.1 == 18.200000000000003: times 10 it is not a whole number, so an
        # exact check would refuse it. It is stored rounded to the step.
        (18.1 + 0.1, -1.0, 1.0, RegulatorSettings(18.2, -1.0, 1.0)),
        # Both bounds 0 switch the comfort correction off.
        (23.5, 0.0, 0.0, RegulatorSettings(23.5, 0.0, 0.0)),
        # 0.1 + 0.2 == 0.30000000000000004.
        (23.5, -1.0, 0.1 + 0.2, RegulatorSettings(23.5, -1.0, 0.3)),
        # Asymmetric bounds stay as stored, not as one absolute value.
        (23.5, -0.5, 1.5, RegulatorSettings(23.5, -0.5, 1.5)),
        (23.5, -1.5, 1.5, RegulatorSettings(23.5, -1.5, 1.5)),
        # A whole number, as a hand-edited file may hold, is a valid temperature.
        (20, -1, 1, RegulatorSettings(20.0, -1.0, 1.0)),
    ],
)
def test_valid_settings_are_read(
    setpoint: float, lower: float, upper: float, expected: RegulatorSettings
) -> None:
    """Values in range and on the 0.1 step make the settings, with no exclusion."""
    model = _build(_options(setpoint, lower, upper))

    assert model == InstallationModel(settings=expected)


@pytest.mark.parametrize(
    ("setpoint", "lower", "upper"),
    [
        # Out of range, just past each bound.
        (17.9, -1.0, 1.0),
        (26.1, -1.0, 1.0),
        (23.5, -1.6, 1.0),
        (23.5, 0.1, 1.0),
        (23.5, -1.0, -0.1),
        (23.5, -1.0, 1.6),
        # Off the 0.1 step.
        (23.25, -1.0, 1.0),
        (23.5, -0.55, 1.0),
        (23.5, -1.0, 0.05),
        # Wrong type: a bool is an int in Python, text is not a number.
        (True, -1.0, 1.0),
        (23.5, False, 1.0),
        ("23.5", -1.0, 1.0),
        (None, -1.0, 1.0),
        ([23.5], -1.0, 1.0),
        ({"value": 23.5}, -1.0, 1.0),
        # Damaged numbers.
        (float("nan"), -1.0, 1.0),
        (float("inf"), -1.0, 1.0),
        (23.5, float("-inf"), 1.0),
        # A whole number too large for a float.
        (10**400, -1.0, 1.0),
    ],
)
def test_invalid_stored_value_gives_defaults_and_exclusion(
    setpoint: object, lower: object, upper: object
) -> None:
    """Any invalid value replaces all settings by the defaults, without raising."""
    model = _build(_options(setpoint, lower, upper))

    assert model == InstallationModel(settings=DEFAULTS, exclusions=(INVALID_SETTINGS,))


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        # Finite, but the number of steps in it is not.
        1e308,
        pytest.param(10**400, id="whole number too large for a float"),
    ],
)
def test_value_without_a_number_of_steps_is_off_the_step(value: float) -> None:
    """The step check answers for any number instead of raising."""
    assert is_on_step(value, SETTING_STEP) is False


def test_one_invalid_value_drops_the_valid_ones_too() -> None:
    """The settings are left out as a whole: no valid value is kept beside defaults."""
    model = _build(_options(21.0, -0.5, 1.6))

    assert model.settings == DEFAULTS
    assert model.exclusions == (INVALID_SETTINGS,)


def _circuit(subentry_id: str, title: str = "Ground floor") -> SubentryRecord:
    data: dict[str, object] = {}
    return SubentryRecord(subentry_id, SUBENTRY_CIRCUIT, title, data)


def _zone(
    subentry_id: str, data: dict[str, object], title: str = "Day"
) -> SubentryRecord:
    return SubentryRecord(subentry_id, SUBENTRY_ZONE, title, data)


def _device(
    subentry_id: str,
    kind: object,
    entity_id: object,
    open_state: object = None,
    title: str = "Device",
) -> SubentryRecord:
    data: dict[str, object] = {CONF_KIND: kind, CONF_ENTITY_ID: entity_id}
    if open_state is not None:
        data[CONF_OPEN_STATE] = open_state
    return SubentryRecord(subentry_id, SUBENTRY_DEVICE, title, data)


SWITCH = RegistryEntity(domain="switch", device_class=None, disabled=False)
# Any class of a switch fits a valve switch.
OUTLET = RegistryEntity(domain="switch", device_class="outlet", disabled=False)
TEMPERATURE = RegistryEntity(
    domain="sensor", device_class="temperature", disabled=False
)
HUMIDITY = RegistryEntity(domain="sensor", device_class="humidity", disabled=False)

REGISTRY: dict[str, RegistryEntity] = {
    "switch.valve": SWITCH,
    "switch.outlet": OUTLET,
    "sensor.temperature": TEMPERATURE,
    "sensor.humidity": HUMIDITY,
}


def test_items_are_built_with_their_references() -> None:
    """Zones refer to circuits by subentry_id; devices carry their role."""
    records = [
        _zone("z1", {CONF_CIRCUIT_ID: "c1"}),
        _circuit("c1"),
        _device("d1", "valve_switch", "switch.valve", "off", title="Valve"),
        _device("d2", "temperature_sensor", "sensor.temperature", title="Air"),
        _device("d3", "humidity_sensor", "sensor.humidity", title="Damp"),
        _device("d4", "valve_switch", "switch.outlet", "on", title="Plug"),
    ]

    model = build_model(records, {}, REGISTRY)

    assert model == InstallationModel(
        settings=DEFAULTS,
        circuits=(Circuit("c1", "Ground floor"),),
        zones=(Zone("z1", "Day", "c1"),),
        devices=(
            Device(
                "d1", "Valve", DeviceKind.VALVE_SWITCH, "switch.valve", OpenState.OFF
            ),
            Device(
                "d2",
                "Air",
                DeviceKind.TEMPERATURE_SENSOR,
                "sensor.temperature",
                None,
            ),
            Device("d3", "Damp", DeviceKind.HUMIDITY_SENSOR, "sensor.humidity", None),
            Device(
                "d4", "Plug", DeviceKind.VALVE_SWITCH, "switch.outlet", OpenState.ON
            ),
        ),
    )


def test_duplicate_titles_do_not_exclude() -> None:
    """Only the forms require unique names: references go by subentry_id."""
    records = [
        _circuit("c1", "Parter"),
        _circuit("c2", "Parter"),
        _zone("z1", {CONF_CIRCUIT_ID: "c1"}, "Parter"),
        _zone("z2", {CONF_CIRCUIT_ID: "c2"}, "Parter"),
    ]

    model = build_model(records, {}, {})

    assert [circuit.subentry_id for circuit in model.circuits] == ["c1", "c2"]
    assert model.zones == (Zone("z1", "Parter", "c1"), Zone("z2", "Parter", "c2"))
    assert model.exclusions == ()


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ({}, ExclusionReason.INVALID_DATA),
        ({CONF_CIRCUIT_ID: None}, ExclusionReason.INVALID_DATA),
        ({CONF_CIRCUIT_ID: ["c1"]}, ExclusionReason.INVALID_DATA),
        ({CONF_CIRCUIT_ID: "gone"}, ExclusionReason.MISSING_CIRCUIT),
        # The id of an item that is not a circuit.
        ({CONF_CIRCUIT_ID: "z1"}, ExclusionReason.MISSING_CIRCUIT),
    ],
)
def test_zone_without_its_circuit_is_left_out(
    data: dict[str, object], reason: ExclusionReason
) -> None:
    """The other items stay."""
    records = [_circuit("c1"), _zone("z1", data)]

    model = build_model(records, {}, {})

    assert model.circuits == (Circuit("c1", "Ground floor"),)
    assert model.zones == ()
    # A circuit is never left out, so a missing one has no name.
    references = (
        (Reference(reason),) if reason is ExclusionReason.MISSING_CIRCUIT else ()
    )
    assert model.exclusions == (Exclusion("z1", ItemKind.ZONE, reason, references),)


@pytest.mark.parametrize(
    ("kind", "entity_id", "open_state", "reason"),
    [
        (None, "switch.valve", "on", ExclusionReason.INVALID_DATA),
        ("pump", "switch.valve", "on", ExclusionReason.INVALID_DATA),
        (["valve_switch"], "switch.valve", "on", ExclusionReason.INVALID_DATA),
        ("valve_switch", None, "on", ExclusionReason.INVALID_DATA),
        ("valve_switch", ["switch.valve"], "on", ExclusionReason.INVALID_DATA),
        ("valve_switch", "switch.valve", None, ExclusionReason.INVALID_DATA),
        ("valve_switch", "switch.valve", "open", ExclusionReason.INVALID_DATA),
        ("valve_switch", "switch.valve", True, ExclusionReason.INVALID_DATA),
        ("valve_switch", "switch.gone", "on", ExclusionReason.MISSING_ENTITY),
        ("valve_switch", "sensor.humidity", "on", ExclusionReason.ENTITY_MISMATCH),
        (
            "temperature_sensor",
            "sensor.humidity",
            None,
            ExclusionReason.ENTITY_MISMATCH,
        ),
        (
            "humidity_sensor",
            "sensor.temperature",
            None,
            ExclusionReason.ENTITY_MISMATCH,
        ),
        (
            "temperature_sensor",
            "switch.valve",
            None,
            ExclusionReason.ENTITY_MISMATCH,
        ),
    ],
)
def test_invalid_device_is_left_out(
    kind: object, entity_id: object, open_state: object, reason: ExclusionReason
) -> None:
    """Damaged data and an entity that does not fit give a reason, not a default."""
    record = _device("d1", kind, entity_id, open_state)

    model = build_model([record], {}, REGISTRY)

    assert model.devices == ()
    # A device with damaged data names no entity; any other names its own.
    references = (
        (Reference(reason, str(entity_id)),)
        if reason is not ExclusionReason.INVALID_DATA
        else ()
    )
    assert model.exclusions == (Exclusion("d1", ItemKind.DEVICE, reason, references),)


def test_disabled_entity_leaves_its_device_out() -> None:
    """A disabled entity never has a state."""
    view = {
        "switch.valve": RegistryEntity(
            domain="switch", device_class=None, disabled=True
        )
    }

    model = build_model([_device("d1", "valve_switch", "switch.valve", "on")], {}, view)

    assert model.devices == ()
    reason = ExclusionReason.ENTITY_DISABLED
    assert model.exclusions == (
        Exclusion("d1", ItemKind.DEVICE, reason, (Reference(reason, "switch.valve"),)),
    )


def test_first_device_of_an_entity_stays() -> None:
    """An entity makes one device, also when two are stored."""
    records = [
        _device("d1", "valve_switch", "switch.valve", "on", title="First"),
        _device("d2", "valve_switch", "switch.valve", "off", title="Second"),
    ]

    model = build_model(records, {}, REGISTRY)

    assert [device.subentry_id for device in model.devices] == ["d1"]
    reason = ExclusionReason.DUPLICATE_ENTITY
    held = Reference(reason, "switch.valve", ("First",))
    assert model.exclusions == (Exclusion("d2", ItemKind.DEVICE, reason, (held,)),)


def test_left_out_device_does_not_claim_its_entity() -> None:
    """A device of the wrong kind does not take the entity from a fitting one."""
    records = [
        _device("d1", "temperature_sensor", "sensor.humidity"),
        _device("d2", "humidity_sensor", "sensor.humidity"),
    ]

    model = build_model(records, {}, REGISTRY)

    assert [device.subentry_id for device in model.devices] == ["d2"]
    reason = ExclusionReason.ENTITY_MISMATCH
    assert model.exclusions == (
        Exclusion(
            "d1", ItemKind.DEVICE, reason, (Reference(reason, "sensor.humidity"),)
        ),
    )


def test_stored_state_of_a_sensor_is_not_read() -> None:
    """A sensor has no state that means open."""
    record = _device("d1", "temperature_sensor", "sensor.temperature", "on")

    model = build_model([record], {}, REGISTRY)

    assert [device.open_state for device in model.devices] == [None]
    assert model.exclusions == ()


def test_damaged_settings_keep_the_items() -> None:
    """Invalid settings exclude only the settings; items are built as usual."""
    records = [_circuit("c1"), _zone("z1", {})]

    model = build_model(records, _options(99.0, -1.0, 1.0), {})

    assert model.settings == DEFAULTS
    assert model.circuits == (Circuit("c1", "Ground floor"),)
    assert model.exclusions == (
        INVALID_SETTINGS,
        Exclusion("z1", ItemKind.ZONE, ExclusionReason.INVALID_DATA, ()),
    )


def test_options_read_back_from_json_build_the_same_model() -> None:
    """Options stored as JSON by Home Assistant give the same settings read back."""
    text = json.dumps(_options(18.1 + 0.1, -0.5, 1.5))
    stored = cast("dict[str, object]", json.loads(text))

    assert _build(stored) == InstallationModel(
        settings=RegulatorSettings(18.2, -0.5, 1.5)
    )


# --- Rooms (rule N6) --------------------------------------------------------------


def _room(
    subentry_id: str, data: dict[str, object], title: str = "Room"
) -> SubentryRecord:
    return SubentryRecord(subentry_id, SUBENTRY_ROOM, title, data)


def _room_of(subentry_id: str, zone_id: str, *device_ids: str) -> SubentryRecord:
    return _room(
        subentry_id, {CONF_ZONE_ID: zone_id, CONF_DEVICE_IDS: list(device_ids)}
    )


def _coupling(
    subentry_id: str, data: dict[str, object], title: str = "Pair"
) -> SubentryRecord:
    return SubentryRecord(subentry_id, SUBENTRY_COUPLING, title, data)


def _coupling_of(subentry_id: str, zone_a: object, zone_b: object) -> SubentryRecord:
    return _coupling(subentry_id, {CONF_ZONE_A: zone_a, CONF_ZONE_B: zone_b})


def _installation(*extra: SubentryRecord) -> list[SubentryRecord]:
    """Two zones, a valve switch (w1), a sensor (t1) and the extra items."""
    return [
        _circuit("c1"),
        _zone("z1", {CONF_CIRCUIT_ID: "c1"}),
        _zone("z2", {CONF_CIRCUIT_ID: "c1"}, "Night"),
        _device("w1", "valve_switch", "switch.valve", "on"),
        _device("t1", "temperature_sensor", "sensor.temperature"),
        *extra,
    ]


def test_rooms_and_couplings_are_built_whatever_the_order() -> None:
    """A room or a coupling may be stored before the items it refers to."""
    records = [
        _coupling_of("p1", "z1", "z2"),
        _room_of("r1", "z1", "t1", "h1", "w1"),
        _device("h1", "humidity_sensor", "sensor.humidity"),
        *_installation(),
    ]

    model = build_model(records, {}, REGISTRY)

    assert model.rooms == (Room("r1", "Room", "z1", ("t1", "h1", "w1")),)
    assert model.couplings == (Coupling("p1", "z1", "z2"),)
    assert model.zones == (
        Zone("z1", "Day", "c1", ("w1",), ("t1",), ("h1",)),
        Zone("z2", "Night", "c1"),
    )
    assert model.exclusions == ()


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ({}, ExclusionReason.INVALID_DATA),
        ({CONF_DEVICE_IDS: []}, ExclusionReason.INVALID_DATA),
        ({CONF_ZONE_ID: ["z1"], CONF_DEVICE_IDS: []}, ExclusionReason.INVALID_DATA),
        ({CONF_ZONE_ID: "z1"}, ExclusionReason.INVALID_DATA),
        ({CONF_ZONE_ID: "z1", CONF_DEVICE_IDS: "w1"}, ExclusionReason.INVALID_DATA),
        ({CONF_ZONE_ID: "z1", CONF_DEVICE_IDS: [1]}, ExclusionReason.INVALID_DATA),
        ({CONF_ZONE_ID: "gone", CONF_DEVICE_IDS: []}, ExclusionReason.MISSING_ZONE),
        # The id of an item that is not a zone.
        ({CONF_ZONE_ID: "c1", CONF_DEVICE_IDS: []}, ExclusionReason.MISSING_ZONE),
    ],
)
def test_room_without_its_zone_or_with_damaged_data_is_left_out(
    data: dict[str, object], reason: ExclusionReason
) -> None:
    """The other items stay."""
    model = build_model(_installation(_room("r1", data)), {}, REGISTRY)

    assert model.rooms == ()
    assert len(model.zones) == 2
    # No stored zone has the id, so there is no name to give.
    references = (Reference(reason),) if reason is ExclusionReason.MISSING_ZONE else ()
    assert model.exclusions == (Exclusion("r1", ItemKind.ROOM, reason, references),)


def test_room_and_coupling_of_a_left_out_zone_are_left_out() -> None:
    """A zone that is not in the model has no rooms and no couplings."""
    records = [
        _circuit("c1"),
        _zone("z1", {CONF_CIRCUIT_ID: "c1"}),
        _zone("z2", {CONF_CIRCUIT_ID: "gone"}, "Night"),
        _room_of("r1", "z2"),
        _coupling_of("p1", "z1", "z2"),
    ]

    model = build_model(records, {}, {})

    assert model.rooms == ()
    assert model.couplings == ()
    no_circuit = ExclusionReason.MISSING_CIRCUIT
    no_zone = ExclusionReason.MISSING_ZONE
    # The left out zone still has a name; only its own reference has none.
    night = (Reference(no_zone, "Night"),)
    assert model.exclusions == (
        Exclusion("z2", ItemKind.ZONE, no_circuit, (Reference(no_circuit),)),
        Exclusion("r1", ItemKind.ROOM, no_zone, night),
        Exclusion("p1", ItemKind.COUPLING, no_zone, night),
    )


@pytest.mark.parametrize(
    ("device_id", "name"),
    [
        ("gone", None),
        # The id of an item that is not a device.
        ("z1", None),
        # A stored device the model leaves out keeps its name.
        ("broken", "Broken"),
    ],
)
def test_dead_device_of_a_room_drops_only_that_reference(
    device_id: str, name: str | None
) -> None:
    """The room stays with its other devices and has an exclusion."""
    records = _installation(
        _device("broken", "valve_switch", "switch.gone", "on", title="Broken"),
        _room_of("r1", "z1", device_id, "w1"),
    )

    model = build_model(records, {}, REGISTRY)

    assert model.rooms == (Room("r1", "Room", "z1", ("w1",)),)
    assert model.zones[0].switch_ids == ("w1",)
    assert model.zones[0].excluded_device_ids == (device_id,)
    assert model.zones[1].excluded_device_ids == ()
    reason = ExclusionReason.MISSING_DEVICE
    assert model.exclusions[-1] == Exclusion(
        "r1", ItemKind.ROOM, reason, (Reference(reason, name),)
    )


def test_zone_remembers_a_left_out_device_of_two_rooms_once() -> None:
    """The zone that lost a device lists it, the other zone lists nothing."""
    records = _installation(_room_of("r1", "z1", "gone"), _room_of("r2", "z1", "gone"))

    model = build_model(records, {}, REGISTRY)

    day, night = model.zones
    assert (day.controlled, day.excluded_device_ids) == (False, ("gone",))
    assert (night.controlled, night.excluded_device_ids) == (False, ())


def test_stored_switch_of_two_zones_stays_in_the_first_room() -> None:
    """The model never gives one switch to two zones."""
    records = _installation(
        _room_of("r1", "z2", "w1"),
        _room_of("r2", "z1", "w1", "t1"),
        _room_of("r3", "z2", "w1"),
    )

    model = build_model(records, {}, REGISTRY)

    assert [room.device_ids for room in model.rooms] == [("w1",), ("t1",), ("w1",)]
    assert model.zones[0].switch_ids == ()
    assert model.zones[0].temperature_sensor_ids == ("t1",)
    assert model.zones[0].excluded_device_ids == ("w1",)
    assert model.zones[1].switch_ids == ("w1",)
    assert model.zones[1].excluded_device_ids == ()
    reason = ExclusionReason.SWITCH_IN_OTHER_ZONE
    # Only the room before it holds the switch at this point.
    held = Reference(reason, "Device", ("Room",))
    assert model.exclusions == (Exclusion("r2", ItemKind.ROOM, reason, (held,)),)


@pytest.mark.parametrize("second_zone", ["z1", "z2"])
def test_stored_sensor_of_two_rooms_stays_in_the_first_one(second_zone: str) -> None:
    """A sensor is in one room, also when both rooms share a zone."""
    records = _installation(
        _room_of("r1", "z1", "t1"), _room_of("r2", second_zone, "t1")
    )

    model = build_model(records, {}, REGISTRY)

    assert [room.device_ids for room in model.rooms] == [("t1",), ()]
    assert model.zones[0].temperature_sensor_ids == ("t1",)
    assert model.zones[1].temperature_sensor_ids == ()
    # A zone that gets the sensor from another room has not lost it.
    assert model.zones[0].excluded_device_ids == ()
    assert model.zones[1].excluded_device_ids == (
        () if second_zone == "z1" else ("t1",)
    )
    reason = ExclusionReason.SENSOR_IN_OTHER_ROOM
    held = Reference(reason, "Device", ("Room",))
    assert model.exclusions == (Exclusion("r2", ItemKind.ROOM, reason, (held,)),)


def test_left_out_room_does_not_hold_its_devices() -> None:
    """A room of a gone zone takes no sensor and no switch from another room."""
    records = _installation(
        _room_of("r1", "gone", "w1", "t1"), _room_of("r2", "z1", "w1", "t1")
    )

    model = build_model(records, {}, REGISTRY)

    assert model.rooms == (Room("r2", "Room", "z1", ("w1", "t1")),)
    reason = ExclusionReason.MISSING_ZONE
    assert model.exclusions == (
        Exclusion("r1", ItemKind.ROOM, reason, (Reference(reason),)),
    )


def test_room_has_one_exclusion_with_every_left_out_device() -> None:
    """The reason is that of the first; a repeated device is listed once."""
    records = _installation(
        _room_of("r1", "z1", "t1"),
        _room_of("r2", "z2", "w1", "t1", "gone", "w1"),
    )

    model = build_model(records, {}, REGISTRY)

    assert model.rooms[1] == Room("r2", "Room", "z2", ("w1",))
    assert model.zones[1].switch_ids == ("w1",)
    assert model.zones[1].excluded_device_ids == ("t1", "gone")
    taken = ExclusionReason.SENSOR_IN_OTHER_ROOM
    references = (
        Reference(taken, "Device", ("Room",)),
        Reference(ExclusionReason.MISSING_DEVICE),
    )
    assert model.exclusions == (Exclusion("r2", ItemKind.ROOM, taken, references),)


def test_switch_of_another_zone_names_every_room_that_holds_it() -> None:
    """The switch has to be taken off all of them, so all are named."""
    records = _installation(
        _room("r1", {CONF_ZONE_ID: "z1", CONF_DEVICE_IDS: ["w1"]}, "Living"),
        _room("r2", {CONF_ZONE_ID: "z1", CONF_DEVICE_IDS: ["w1"]}, "Kitchen"),
        _room("r3", {CONF_ZONE_ID: "z2", CONF_DEVICE_IDS: ["w1"]}, "Bedroom"),
    )

    model = build_model(records, {}, REGISTRY)

    reason = ExclusionReason.SWITCH_IN_OTHER_ZONE
    held = Reference(reason, "Device", ("Living", "Kitchen"))
    assert model.exclusions == (Exclusion("r3", ItemKind.ROOM, reason, (held,)),)


# --- Couplings (rule N3) ----------------------------------------------------------


NO_ZONE = ExclusionReason.MISSING_ZONE
ONE_ZONE = ExclusionReason.SAME_ZONE


@pytest.mark.parametrize(
    ("data", "reason", "references"),
    [
        ({}, ExclusionReason.INVALID_DATA, ()),
        ({CONF_ZONE_A: "z1"}, ExclusionReason.INVALID_DATA, ()),
        ({CONF_ZONE_A: "z1", CONF_ZONE_B: ["z2"]}, ExclusionReason.INVALID_DATA, ()),
        ({CONF_ZONE_A: ["z1"], CONF_ZONE_B: "z2"}, ExclusionReason.INVALID_DATA, ()),
        ({CONF_ZONE_A: "z1", CONF_ZONE_B: "gone"}, NO_ZONE, (Reference(NO_ZONE),)),
        ({CONF_ZONE_A: "c1", CONF_ZONE_B: "z2"}, NO_ZONE, (Reference(NO_ZONE),)),
        (
            {CONF_ZONE_A: "gone", CONF_ZONE_B: "lost"},
            NO_ZONE,
            (Reference(NO_ZONE), Reference(NO_ZONE)),
        ),
        ({CONF_ZONE_A: "gone", CONF_ZONE_B: "gone"}, NO_ZONE, (Reference(NO_ZONE),)),
        (
            {CONF_ZONE_A: "z1", CONF_ZONE_B: "z1"},
            ONE_ZONE,
            (Reference(ONE_ZONE, "Day"),),
        ),
    ],
)
def test_coupling_that_joins_no_two_zones_is_left_out(
    data: dict[str, object],
    reason: ExclusionReason,
    references: tuple[Reference, ...],
) -> None:
    """The other items stay."""
    model = build_model(_installation(_coupling("p1", data)), {}, REGISTRY)

    assert model.couplings == ()
    assert len(model.zones) == 2
    assert model.exclusions == (Exclusion("p1", ItemKind.COUPLING, reason, references),)


def test_stored_coupling_is_a_pair_without_direction() -> None:
    """A reversed pair is read in the stored order; a second one is left out."""
    records = _installation(
        _coupling("p1", {CONF_ZONE_A: "z2", CONF_ZONE_B: "z1"}, "First"),
        _coupling("p2", {CONF_ZONE_A: "z1", CONF_ZONE_B: "z2"}, "Second"),
    )

    model = build_model(records, {}, REGISTRY)

    assert model.couplings == (Coupling("p1", "z1", "z2"),)
    reason = ExclusionReason.DUPLICATE_COUPLING
    held = Reference(reason, holders=("First",))
    assert model.exclusions == (Exclusion("p2", ItemKind.COUPLING, reason, (held,)),)
