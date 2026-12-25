"""Building the installation model without Home Assistant: settings and items."""

import json
from typing import cast

import pytest

from custom_components.predictive_regulator.const import (
    CONF_CIRCUIT_ID,
    CONF_DEVICE_IDS,
    CONF_ENTITY_ID,
    CONF_KIND,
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
from custom_components.predictive_regulator.inputs import (
    InputId,
    Quantity,
    SourceId,
    SourceKind,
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
    LogicalInput,
    OpenState,
    Reference,
    RegulatorSettings,
    Room,
    Zone,
)
from custom_components.predictive_regulator.parameters import is_on_step

DEFAULTS = RegulatorSettings(setpoint=23.5)
INVALID_SETTINGS = Exclusion(
    item_id=SETTINGS_ITEM_ID,
    kind=ItemKind.SETTINGS,
    reason=ExclusionReason.INVALID_SETTINGS,
)


def _build(options: dict[str, object]) -> InstallationModel:
    subentries: list[SubentryRecord] = []
    registry_view: dict[str, RegistryEntity] = {}
    return build_model(subentries, options, registry_view)


def _options(setpoint: object) -> dict[str, object]:
    return {CONF_SETPOINT: setpoint}


def test_entry_without_options_gets_defaults() -> None:
    """An entry stored before the settings existed takes 23.5."""
    assert _build({}) == InstallationModel(settings=DEFAULTS)


@pytest.mark.parametrize(
    ("setpoint", "expected"),
    [
        # Bounds of the setpoint range are inside it.
        (18.0, RegulatorSettings(18.0)),
        (26.0, RegulatorSettings(26.0)),
        # 23.3 % 0.1 is not 0, so a remainder check would refuse it.
        (23.3, RegulatorSettings(23.3)),
        # 18.1 + 0.1 == 18.200000000000003: times 10 it is not a whole number, so an
        # exact check would refuse it. It is stored rounded to the step.
        (18.1 + 0.1, RegulatorSettings(18.2)),
        # A whole number, as a hand-edited file may hold, is a valid temperature.
        (20, RegulatorSettings(20.0)),
    ],
)
def test_valid_setpoint_is_read(setpoint: float, expected: RegulatorSettings) -> None:
    """A value in range and on the 0.1 step makes the settings, with no exclusion."""
    model = _build(_options(setpoint))

    assert model == InstallationModel(settings=expected)


@pytest.mark.parametrize(
    "setpoint",
    [
        # Out of range, just past each bound.
        17.9,
        26.1,
        # Off the 0.1 step.
        23.25,
        # Wrong type: a bool is an int in Python, text is not a number.
        True,
        "23.5",
        None,
        [23.5],
        {"value": 23.5},
        # Damaged numbers.
        float("nan"),
        float("inf"),
        # A whole number too large for a float.
        pytest.param(10**400, id="whole number too large for a float"),
    ],
)
def test_invalid_stored_setpoint_gives_the_default_and_exclusion(
    setpoint: object,
) -> None:
    """An invalid value gives way to the default setpoint, without raising."""
    model = _build(_options(setpoint))

    assert model == InstallationModel(settings=DEFAULTS, exclusions=(INVALID_SETTINGS,))


@pytest.mark.parametrize(
    "offsets",
    [
        {"offset_lower": -0.5, "offset_upper": 1.5},
        {"offset_lower": 9.0, "offset_upper": "warm"},
    ],
)
def test_offset_of_the_options_does_not_reach_the_model(
    offsets: dict[str, object],
) -> None:
    """The offset lives in the parameter registry: the model neither reads it nor
    reports a damaged one.
    """
    model = _build({CONF_SETPOINT: 21.0} | offsets)

    assert model == InstallationModel(settings=RegulatorSettings(21.0))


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
        inputs=tuple(
            LogicalInput(InputId(quantity, owner_id))
            for quantity, owner_id in (
                (Quantity.FLOOR_TEMPERATURE, "z1"),
                (Quantity.WATER_TEMPERATURE, "c1"),
                (Quantity.OUTDOOR_TEMPERATURE, None),
                (Quantity.SOLAR_IRRADIANCE, None),
            )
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

    model = build_model(records, _options(99.0), {})

    assert model.settings == DEFAULTS
    assert model.circuits == (Circuit("c1", "Ground floor"),)
    assert model.exclusions == (
        INVALID_SETTINGS,
        Exclusion("z1", ItemKind.ZONE, ExclusionReason.INVALID_DATA, ()),
    )


def test_options_read_back_from_json_build_the_same_model() -> None:
    """Options stored as JSON by Home Assistant give the same settings read back."""
    text = json.dumps(_options(18.1 + 0.1))
    stored = cast("dict[str, object]", json.loads(text))

    assert _build(stored) == InstallationModel(settings=RegulatorSettings(18.2))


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


# --- Source lists of the logical inputs -------------------------------------------

IRRADIANCE = RegistryEntity(domain="sensor", device_class="irradiance", disabled=False)
LIST_REGISTRY: dict[str, RegistryEntity] = (
    REGISTRY
    | {f"sensor.t{number}": TEMPERATURE for number in range(1, 7)}
    | {
        "sensor.sun": IRRADIANCE,
        "sensor.off": RegistryEntity(
            domain="sensor", device_class="temperature", disabled=True
        ),
    }
)
OUTDOOR = InputId(Quantity.OUTDOOR_TEMPERATURE)
SOLAR = InputId(Quantity.SOLAR_IRRADIANCE)


def _floor(zone_id: str) -> InputId:
    return InputId(Quantity.FLOOR_TEMPERATURE, zone_id)


def _water(circuit_id: str) -> InputId:
    return InputId(Quantity.WATER_TEMPERATURE, circuit_id)


def _listed(*device_ids: str) -> list[object]:
    """Return a source list of sensors in the stored form, the best first."""
    return [{"kind": "sensor", "device_id": item} for item in device_ids]


def _probes(*numbers: int) -> list[SubentryRecord]:
    """Return temperature sensors t<number>, titled "Probe <number>"."""
    return [
        _device(f"t{n}", "temperature_sensor", f"sensor.t{n}", title=f"Probe {n}")
        for n in numbers
    ]


def _circuit_with(subentry_id: str, sources: object) -> SubentryRecord:
    data: dict[str, object] = {"water_sources": sources}
    return SubentryRecord(subentry_id, SUBENTRY_CIRCUIT, "Ground floor", data)


def _zone_with(
    subentry_id: str, circuit_id: str, sources: object, title: str = "Day"
) -> SubentryRecord:
    data: dict[str, object] = {CONF_CIRCUIT_ID: circuit_id, "floor_sources": sources}
    return _zone(subentry_id, data, title)


def _lists(model: InstallationModel) -> dict[InputId, tuple[str, ...]]:
    """Return the devices of the sources of every input of the model, in order."""
    return {
        item.input_id: tuple(source.device_id for source in item.sources)
        for item in model.inputs
    }


def _list_exclusion(
    item_id: str,
    kind: ItemKind,
    quantity: Quantity,
    *references: Reference,
) -> Exclusion:
    reason = references[0].reason if references else ExclusionReason.INVALID_DATA
    return Exclusion(item_id, kind, reason, references, quantity)


@pytest.mark.parametrize(
    ("device_class", "accepted"),
    [
        ("irradiance", True),
        # Lux are not W/m².
        ("illuminance", False),
        ("temperature", False),
        (None, False),
    ],
)
def test_solar_sensor_takes_an_irradiance_entity_only(
    device_class: str | None, accepted: bool
) -> None:
    """A light sensor is no source of the solar irradiance."""
    view = {
        "sensor.sun": RegistryEntity(
            domain="sensor", device_class=device_class, disabled=False
        )
    }

    model = build_model([_device("s1", "solar_sensor", "sensor.sun")], {}, view)

    assert [device.kind for device in model.devices] == (
        [DeviceKind.SOLAR_SENSOR] if accepted else []
    )
    assert [item.reason for item in model.exclusions] == (
        [] if accepted else [ExclusionReason.ENTITY_MISMATCH]
    )


def test_every_zone_circuit_and_the_home_have_an_input_with_a_list_of_their_own() -> (
    None
):
    """The order of a list is the chosen one, whatever the order of the devices."""
    records = [
        *_probes(1, 2, 3, 4, 5, 6),
        _device("s1", "solar_sensor", "sensor.sun"),
        _circuit_with("c1", _listed("t4", "t3")),
        _circuit_with("c2", _listed("t3")),
        _zone_with("z1", "c1", _listed("t2", "t1")),
        _zone_with("z2", "c2", _listed(), "Night"),
    ]
    options: dict[str, object] = {
        "outdoor_sources": _listed("t6", "t5"),
        "solar_sources": _listed("s1"),
    }

    model = build_model(records, options, LIST_REGISTRY)

    assert _lists(model) == {
        _floor("z1"): ("t2", "t1"),
        _floor("z2"): (),
        _water("c1"): ("t4", "t3"),
        _water("c2"): ("t3",),
        OUTDOOR: ("t6", "t5"),
        SOLAR: ("s1",),
    }
    assert model.inputs[0].sources[0] == SourceId(SourceKind.SENSOR, "t2", "sensor.t2")
    assert model.exclusions == ()


def test_configuration_stored_without_lists_gives_empty_inputs_and_no_issue() -> None:
    """An entry, a zone and a circuit stored before the lists existed stay valid."""
    records = [*_probes(1), _circuit("c1"), _zone("z1", {CONF_CIRCUIT_ID: "c1"})]

    model = build_model(records, _options(21.0), LIST_REGISTRY)

    assert _lists(model) == {_floor("z1"): (), _water("c1"): (), OUTDOOR: (), SOLAR: ()}
    assert model.exclusions == ()
    assert _lists(_build({})) == {OUTDOOR: (), SOLAR: ()}


def test_removed_circuit_takes_its_water_input_with_it() -> None:
    """A zone left out with it has no floor input, and its list holds no sensor."""
    records = [
        *_probes(1),
        _circuit_with("c1", _listed("t1")),
        _zone("z1", {CONF_CIRCUIT_ID: "c1"}),
        _zone_with("z2", "removed", _listed("t1"), "Night"),
    ]

    model = build_model(records, {}, LIST_REGISTRY)

    assert _lists(model) == {
        _floor("z1"): (),
        _water("c1"): ("t1",),
        OUTDOOR: (),
        SOLAR: (),
    }
    assert [device.subentry_id for device in model.devices] == ["t1"]
    assert [(item.item_id, item.reason) for item in model.exclusions] == [
        ("z2", ExclusionReason.MISSING_CIRCUIT)
    ]


@pytest.mark.parametrize(
    ("entry", "reason", "name"),
    [
        pytest.param(
            {"kind": "sensor", "device_id": "gone"},
            ExclusionReason.MISSING_DEVICE,
            None,
            id="removed sensor",
        ),
        pytest.param(
            {"kind": "sensor", "device_id": "z1"},
            ExclusionReason.MISSING_DEVICE,
            None,
            id="id of an item that is no device",
        ),
        pytest.param(
            {"kind": "sensor", "device_id": "off"},
            ExclusionReason.MISSING_DEVICE,
            "Off",
            id="sensor left out of the model",
        ),
        pytest.param(
            {"kind": "sensor", "device_id": "h1"},
            ExclusionReason.ENTITY_MISMATCH,
            "Damp",
            id="humidity sensor",
        ),
        pytest.param(
            {"kind": "sensor", "device_id": "w1"},
            ExclusionReason.ENTITY_MISMATCH,
            "Valve",
            id="valve switch",
        ),
        pytest.param(
            {"kind": "sensor", "device_id": "s1"},
            ExclusionReason.ENTITY_MISMATCH,
            "Sun",
            id="solar sensor",
        ),
        pytest.param(
            {"kind": "weather_service", "device_id": "t1"},
            ExclusionReason.INVALID_DATA,
            None,
            id="kind of source no list takes yet",
        ),
        pytest.param(
            {"kind": "pump", "device_id": "t1"},
            ExclusionReason.INVALID_DATA,
            None,
            id="unknown kind of source",
        ),
        pytest.param(
            {"device_id": "t1"}, ExclusionReason.INVALID_DATA, None, id="no kind"
        ),
        pytest.param(
            {"kind": "sensor"}, ExclusionReason.INVALID_DATA, None, id="no device"
        ),
        pytest.param(
            {"kind": "sensor", "device_id": ["t1"]},
            ExclusionReason.INVALID_DATA,
            None,
            id="device that is no id",
        ),
        pytest.param("t1", ExclusionReason.INVALID_DATA, None, id="bare id"),
        pytest.param(None, ExclusionReason.INVALID_DATA, None, id="nothing"),
    ],
)
def test_entry_a_list_cannot_use_is_dropped_and_the_rest_works(
    entry: object, reason: ExclusionReason, name: str | None
) -> None:
    """The holder of the list has an exclusion that names what was dropped."""
    records = [
        *_probes(1, 2),
        _device("off", "temperature_sensor", "sensor.off", title="Off"),
        _device("h1", "humidity_sensor", "sensor.humidity", title="Damp"),
        _device("w1", "valve_switch", "switch.valve", "on", title="Valve"),
        _device("s1", "solar_sensor", "sensor.sun", title="Sun"),
        _circuit("c1"),
        _zone_with("z1", "c1", [entry, *_listed("t2")]),
    ]

    model = build_model(records, {}, LIST_REGISTRY)

    assert _lists(model)[_floor("z1")] == ("t2",)
    assert [item for item in model.exclusions if item.item_id == "z1"] == [
        _list_exclusion(
            "z1", ItemKind.ZONE, Quantity.FLOOR_TEMPERATURE, Reference(reason, name)
        )
    ]


def test_one_exclusion_lists_every_dropped_entry_of_a_list_once() -> None:
    """A repeated sensor is used once, and no issue says so."""
    records = [
        *_probes(1, 2),
        _device("h1", "humidity_sensor", "sensor.humidity", title="Damp"),
        _circuit_with("c1", _listed("t1", "gone", "t1", "h1", "gone", "t2", "h1")),
        _zone_with("z1", "c1", []),
    ]

    model = build_model(records, {}, LIST_REGISTRY)

    assert _lists(model)[_water("c1")] == ("t1", "t2")
    assert model.exclusions == (
        _list_exclusion(
            "c1",
            ItemKind.CIRCUIT,
            Quantity.WATER_TEMPERATURE,
            Reference(ExclusionReason.MISSING_DEVICE),
            Reference(ExclusionReason.ENTITY_MISMATCH, "Damp"),
        ),
    )


@pytest.mark.parametrize(
    "stored",
    [None, "t1", 5, {"kind": "sensor", "device_id": "t1"}],
    ids=["nothing", "text", "number", "one entry without a list"],
)
def test_list_that_cannot_be_read_is_empty_and_reported(stored: object) -> None:
    """Each of the four lists on its own; none of them stops the model."""
    records = [
        *_probes(1),
        _circuit_with("c1", stored),
        _zone_with("z1", "c1", stored),
    ]
    options: dict[str, object] = {"outdoor_sources": stored, "solar_sources": stored}

    model = build_model(records, options, LIST_REGISTRY)

    assert _lists(model) == {_floor("z1"): (), _water("c1"): (), OUTDOOR: (), SOLAR: ()}
    assert model.exclusions == (
        _list_exclusion("z1", ItemKind.ZONE, Quantity.FLOOR_TEMPERATURE),
        _list_exclusion("c1", ItemKind.CIRCUIT, Quantity.WATER_TEMPERATURE),
        _list_exclusion("outdoor_sources", ItemKind.HOME, Quantity.OUTDOOR_TEMPERATURE),
        _list_exclusion("solar_sources", ItemKind.HOME, Quantity.SOLAR_IRRADIANCE),
    )


def test_sensor_of_a_room_is_on_no_list() -> None:
    """The room wins, also a room the model leaves out until its zone is back."""
    records = [
        *_probes(1, 2, 3),
        _circuit_with("c1", _listed("t1", "t3")),
        _zone_with("z1", "c1", _listed("t2")),
        _room("r1", {CONF_ZONE_ID: "z1", CONF_DEVICE_IDS: ["t1"]}, "Living"),
        _room("r2", {CONF_ZONE_ID: "removed", CONF_DEVICE_IDS: ["t2"]}, "Attic"),
    ]
    options: dict[str, object] = {"outdoor_sources": _listed("t1")}

    model = build_model(records, options, LIST_REGISTRY)

    assert [room.device_ids for room in model.rooms] == [("t1",)]
    assert _lists(model) == {
        _floor("z1"): (),
        _water("c1"): ("t3",),
        OUTDOOR: (),
        SOLAR: (),
    }
    in_room = ExclusionReason.SENSOR_IN_ROOM
    assert model.exclusions[1:] == (
        _list_exclusion(
            "z1",
            ItemKind.ZONE,
            Quantity.FLOOR_TEMPERATURE,
            Reference(in_room, "Probe 2", ("Attic",)),
        ),
        _list_exclusion(
            "c1",
            ItemKind.CIRCUIT,
            Quantity.WATER_TEMPERATURE,
            Reference(in_room, "Probe 1", ("Living",)),
        ),
        _list_exclusion(
            "outdoor_sources",
            ItemKind.HOME,
            Quantity.OUTDOOR_TEMPERATURE,
            Reference(in_room, "Probe 1", ("Living",)),
        ),
    )


def test_of_two_quantities_the_floor_wins_then_the_water() -> None:
    """A sensor is on the lists of one quantity only."""
    records = [
        *_probes(1, 2),
        _circuit_with("c1", _listed("t1", "t2")),
        _zone_with("z1", "c1", _listed("t1")),
    ]
    options: dict[str, object] = {"outdoor_sources": _listed("t2", "t1")}

    model = build_model(records, options, LIST_REGISTRY)

    assert _lists(model) == {
        _floor("z1"): ("t1",),
        _water("c1"): ("t2",),
        OUTDOOR: (),
        SOLAR: (),
    }
    other = ExclusionReason.SENSOR_OF_OTHER_QUANTITY
    assert model.exclusions == (
        _list_exclusion(
            "c1",
            ItemKind.CIRCUIT,
            Quantity.WATER_TEMPERATURE,
            Reference(other, "Probe 1"),
        ),
        _list_exclusion(
            "outdoor_sources",
            ItemKind.HOME,
            Quantity.OUTDOOR_TEMPERATURE,
            Reference(other, "Probe 2"),
            Reference(other, "Probe 1"),
        ),
    )


def test_zones_and_circuits_may_share_a_sensor_of_their_quantity() -> None:
    """One probe can stand for the floor of two zones, or the water of two circuits."""
    records = [
        *_probes(1, 2),
        _circuit_with("c1", _listed("t2")),
        _circuit_with("c2", _listed("t2")),
        _zone_with("z1", "c1", _listed("t1")),
        _zone_with("z2", "c2", _listed("t1"), "Night"),
    ]

    model = build_model(records, {}, LIST_REGISTRY)

    assert _lists(model) == {
        _floor("z1"): ("t1",),
        _floor("z2"): ("t1",),
        _water("c1"): ("t2",),
        _water("c2"): ("t2",),
        OUTDOOR: (),
        SOLAR: (),
    }
    assert model.exclusions == ()


def test_room_does_not_take_a_solar_sensor() -> None:
    """A solar sensor is a source of the home, so the list keeps it."""
    records = [
        *_probes(1),
        _device("s1", "solar_sensor", "sensor.sun", title="Sun"),
        _circuit("c1"),
        _zone("z1", {CONF_CIRCUIT_ID: "c1"}),
        _room_of("r1", "z1", "s1", "t1"),
    ]
    options: dict[str, object] = {"solar_sources": _listed("s1")}

    model = build_model(records, options, LIST_REGISTRY)

    assert model.rooms == (Room("r1", "Room", "z1", ("t1",)),)
    assert model.zones[0].excluded_device_ids == ("s1",)
    assert _lists(model)[SOLAR] == ("s1",)
    reason = ExclusionReason.SOLAR_SENSOR_IN_ROOM
    assert model.exclusions == (
        Exclusion("r1", ItemKind.ROOM, reason, (Reference(reason, "Sun"),)),
    )
