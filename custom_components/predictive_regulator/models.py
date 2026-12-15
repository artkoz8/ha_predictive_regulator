"""Typed model of the installation, free of Home Assistant types.

The model is built once per setup of the config entry and never changes while the
entry is loaded: every change of the configuration reloads the entry.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final


@dataclass(frozen=True, slots=True)
class RegulatorSettings:
    """Main setpoint and bounds of the comfort correction, in °C."""

    setpoint: float
    # Lowest correction below the setpoint, at most 0.
    offset_lower: float
    # Highest correction above the setpoint, at least 0.
    offset_upper: float


class ItemKind(StrEnum):
    """Kind of a configured item of the installation."""

    SETTINGS = "settings"


class ExclusionReason(StrEnum):
    """Why a configured item is left out of the model."""

    # A stored setting has a wrong type, is out of range or is off the step; the
    # defaults then replace all settings.
    INVALID_SETTINGS = "invalid_settings"


# Identifier of the regulator settings in exclusions; items use their subentry_id.
SETTINGS_ITEM_ID: Final = "settings"


@dataclass(frozen=True, slots=True)
class Exclusion:
    """A configured item left out of the model, with the reason."""

    # subentry_id of the item, or SETTINGS_ITEM_ID for the regulator settings.
    item_id: str
    kind: ItemKind
    reason: ExclusionReason


@dataclass(frozen=True, slots=True)
class InstallationModel:
    """The installation as the regulator uses it.

    Circuits, zones, rooms, devices and couplings are not configurable yet, so their
    tuples are always empty. Exclusions list every item left out, at most once each.
    """

    settings: RegulatorSettings
    circuits: tuple[()] = ()
    zones: tuple[()] = ()
    rooms: tuple[()] = ()
    devices: tuple[()] = ()
    couplings: tuple[()] = ()
    exclusions: tuple[Exclusion, ...] = ()
