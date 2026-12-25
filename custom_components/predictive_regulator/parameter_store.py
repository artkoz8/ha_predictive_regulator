"""The parameter registry of a loaded entry and the file that keeps it.

The rules are in registry.py. This module holds the current state, writes the file
after every change and tells the listeners. A change reads the state and replaces it
without an await in between, so two changes never lose one another.

Next to the state the file holds two things the rules do not know: the list of the
stored positions that could not be read, and the name of a file that was set aside
because it held no registry.
"""

import asyncio
import errno
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, TypeIs
from uuid import uuid4

from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import (
    ConfigEntryError,
    ConfigEntryNotReady,
    HomeAssistantError,
    UnsupportedStorageVersionError,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import STORAGE_DIR
from homeassistant.util import dt as dt_util

from . import schema
from .const import (
    DOMAIN,
    ERROR_NEWER_PARAMETER_FILE,
    ERROR_PARAMETER_FILE,
    ERROR_SETPOINT_NOT_BELOW_LIMIT,
    ERROR_SETPOINT_NOT_BELOW_ZONE_LIMIT,
    ISSUE_ID_DAMAGED,
    ISSUE_ID_REBUILT,
    PARAMETERS_STORE_KEY,
)
from .parameters import PARAMETERS
from .registry import (
    Rejection,
    SkippedPosition,
    Source,
    change_by_administrator,
    change_learned,
    empty_state,
    read_state,
    record_skipped,
    remove_zones,
    setpoint_conflict,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Sequence

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.storage import Store

    from . import PredictiveRegulatorConfigEntry
    from .registry import ParameterEdit, RegistryState

_LOGGER = logging.getLogger(__name__)

# What a file system without hard links answers. Any other error is one of the disk.
_NO_HARD_LINKS = (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS)


class ParameterRegistry:
    """Parameters of a loaded entry; every change is in force at once and saved."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: PredictiveRegulatorConfigEntry,
        store: Store[schema.StoredRegistry],
        state: RegistryState,
        *,
        skipped: tuple[SkippedPosition, ...] = (),
        rebuilt_from: str | None = None,
    ) -> None:
        """Take over what was read from the file, or a new state."""
        self._hass = hass
        self._entry = entry
        self._store = store
        self._state = state
        self._skipped = skipped
        self._rebuilt_from = rebuilt_from
        self._listeners: list[Callable[[], None]] = []
        self._writes: set[asyncio.Task[None]] = set()

    @property
    def state(self) -> RegistryState:
        """Return the current values, ranges, version and history."""
        return self._state

    @property
    def skipped(self) -> tuple[SkippedPosition, ...]:
        """Return the damaged positions the administrator has not approved yet."""
        return self._skipped

    @property
    def rebuilt_from(self) -> str | None:
        """Return the name of the damaged file the registry replaced.

        None when it replaced none, or the administrator has approved the home since.
        """
        return self._rebuilt_from

    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call the listener after every change; return the function that stops it."""
        self._listeners.append(listener)

        def _remove() -> None:
            self._listeners.remove(listener)

        return _remove

    async def async_change_by_administrator(
        self,
        edits: Sequence[ParameterEdit],
        *,
        zone_id: str | None,
        setpoint: float,
        zone_ids: Collection[str],
        confirmed: Collection[str] = (),
        source: Source = Source.ADMINISTRATOR,
    ) -> Rejection | None:
        """Write the edited fields of one place, or return why they are refused.

        confirmed holds the parameters of the group the administrator submitted,
        changed or not; it stays empty when nobody approved anything. A write that
        passes takes their damaged positions off the list, and any of them of the
        home ends the report of a rebuilt file.
        """
        result = change_by_administrator(
            self._state,
            edits,
            zone_id=zone_id,
            setpoint=setpoint,
            zone_ids=zone_ids,
            time=dt_util.utcnow(),
            source=source,
        )
        if isinstance(result, Rejection):
            return result
        skipped = self._skipped
        rebuilt_from = self._rebuilt_from
        if confirmed:
            # A zone lost as a whole has no key: any group of the zone approves it.
            skipped = tuple(
                item
                for item in skipped
                if item.zone_id != zone_id
                or (item.key is not None and item.key not in confirmed)
            )
            if zone_id is None:
                rebuilt_from = None
        await self._async_replace(result, skipped, rebuilt_from)
        return None

    async def async_change_learned(
        self,
        key: str,
        target: object,
        *,
        zone_id: str | None,
        setpoint: float,
        zone_ids: Collection[str],
    ) -> Rejection | None:
        """Move a learned value toward the target, or return why it is refused."""
        result = change_learned(
            self._state,
            key,
            target,
            zone_id=zone_id,
            setpoint=setpoint,
            zone_ids=zone_ids,
            time=dt_util.utcnow(),
        )
        if isinstance(result, Rejection):
            return result
        await self._async_replace(result, self._skipped, self._rebuilt_from)
        return None

    async def async_remove_zones(self, zone_ids: Collection[str]) -> None:
        """Drop everything kept for zones other than zone_ids."""
        state = remove_zones(self._state, zone_ids, time=dt_util.utcnow())
        skipped = tuple(
            item
            for item in self._skipped
            if item.zone_id is None or item.zone_id in zone_ids
        )
        await self._async_replace(state, skipped, self._rebuilt_from)

    async def async_save(self) -> None:
        """Write the file; Home Assistant only logs a write that fails.

        The write is a task of its own. Home Assistant cancels a request when the
        browser drops its connection, and the change is already in force by then.
        """
        write = self._entry.async_create_task(
            self._hass,
            self._store.async_save(
                schema.stored_registry(self._state, self._skipped, self._rebuilt_from)
            ),
            "write of the parameter file",
        )
        self._writes.add(write)
        write.add_done_callback(self._writes.discard)
        try:
            await asyncio.shield(write)
        except asyncio.CancelledError:
            if self._entry.state is ConfigEntryState.SETUP_IN_PROGRESS:
                # An entry that has not started is not unloaded before its removal,
                # so its cancelled setup has to outlast the write.
                await self.async_wait_for_writes()
            raise

    async def async_save_verified(self) -> None:
        """Write the file and read it back; raise when it does not hold the content.

        For a caller that drops its own copy of the values afterwards: Home Assistant
        only logs a write that fails. Raises ConfigEntryNotReady.
        """
        await self.async_save()
        written = schema.stored_registry(self._state, self._skipped, self._rebuilt_from)
        path = _parameter_path(self._hass)
        try:
            # A new Store reads the file; the one that wrote may answer from memory.
            stored = await schema.async_load_stored(schema.parameter_store(self._hass))
        except (
            HomeAssistantError,
            OSError,
            KeyError,
            TypeError,
            NotImplementedError,
        ) as err:
            raise _file_not_ready(path, str(err)) from err
        if stored != written:
            raise _file_not_ready(path, "the file does not hold what was written")

    async def async_wait_for_writes(self) -> None:
        """Wait until no write is in progress, however long the disk takes.

        The next registry reads the file, or the removal of the entry deletes it;
        neither may happen while an older write is still on its way.
        """
        while self._writes:
            await asyncio.wait(self._writes)

    async def _async_replace(
        self,
        state: RegistryState,
        skipped: tuple[SkippedPosition, ...],
        rebuilt_from: str | None,
    ) -> None:
        """Take the new content, tell the listeners and save; nothing if no change.

        A listener that fails is logged: the change is in force, so the others hear
        of it and the file gets it.
        """
        # The rules return the state itself when a write alters nothing.
        if (
            state is self._state
            and skipped == self._skipped
            and rebuilt_from == self._rebuilt_from
        ):
            return
        self._state = state
        self._skipped = skipped
        self._rebuilt_from = rebuilt_from
        for listener in tuple(self._listeners):
            try:
                listener()
            except Exception:
                _LOGGER.exception("Error in a listener of the parameter registry")
        await self.async_save()


@dataclass(frozen=True, slots=True)
class SetpointRefusal:
    """Why a setpoint cannot be stored: a translation key and its placeholders."""

    key: str
    placeholders: dict[str, str]


def setpoint_refusal(
    state: RegistryState, setpoint: float, zone_titles: Mapping[str, str]
) -> SetpointRefusal | None:
    """Return why the setpoint is refused by a safety limit, None when it is not.

    zone_titles maps the subentry_id of every zone to its title. The form of the
    setpoint and the action show the same message.
    """
    conflict = setpoint_conflict(state, setpoint, zone_titles)
    if conflict is None:
        return None
    placeholders = {"limit": f"{conflict.value:g}"}
    if conflict.zone_id is None:
        return SetpointRefusal(ERROR_SETPOINT_NOT_BELOW_LIMIT, placeholders)
    placeholders["zone"] = zone_titles[conflict.zone_id]
    return SetpointRefusal(ERROR_SETPOINT_NOT_BELOW_ZONE_LIMIT, placeholders)


def _parameter_path(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(STORAGE_DIR, PARAMETERS_STORE_KEY))


def _file_not_ready(path: Path, error: str) -> ConfigEntryNotReady:
    """Return the error that makes Home Assistant try the entry again."""
    # A variable: ConfigEntryNotReady takes it as **kwargs: Any.
    placeholders: dict[str, str] = {"file": str(path), "error": error}
    return ConfigEntryNotReady(
        translation_domain=DOMAIN,
        translation_key=ERROR_PARAMETER_FILE,
        translation_placeholders=placeholders,
    )


def _is_mapping(value: object) -> TypeIs[Mapping[object, object]]:
    return isinstance(value, Mapping)


def _is_list(value: object) -> TypeIs[list[object]]:
    return isinstance(value, list)


def _read_skipped(raw: object) -> SkippedPosition | None:
    """Return a stored entry of the list, or None when no form could take it off."""
    if not _is_mapping(raw):
        return None
    key = raw.get("key")
    zone_id = raw.get("zone_id")
    if zone_id is not None and not isinstance(zone_id, str):
        return None
    if key is None:
        if zone_id is None:
            return None
        return SkippedPosition(None, zone_id, raw.get("raw"))
    if not isinstance(key, str) or (definition := PARAMETERS.get(key)) is None:
        return None
    if zone_id is not None and definition.home_only:
        return None
    return SkippedPosition(key, zone_id, raw.get("raw"))


def _read_kept(raw: object) -> tuple[tuple[SkippedPosition, ...], str | None]:
    """Return the list of damaged positions and the name of a replaced file."""
    if not _is_mapping(raw):
        return (), None
    rebuilt_from = raw.get("rebuilt_from")
    stored = raw.get("skipped")
    items = stored if _is_list(stored) else []
    skipped = tuple(
        item for entry in items if (item := _read_skipped(entry)) is not None
    )
    if len(skipped) != len(items) or (stored is not None and not _is_list(stored)):
        _LOGGER.warning("Ignoring damaged entries of the list of damaged parameters")
    return skipped, rebuilt_from if isinstance(rebuilt_from, str) else None


def keep_as_corrupt(path: Path) -> Path:
    """Give the file the name Home Assistant gives a corrupt one; return the new path.

    The file also stays under its own name until the write of a new one replaces it.
    Without hard links it is renamed instead. Raises OSError; call in the executor.
    """
    target = path.with_name(f"{path.name}.corrupt.{dt_util.utcnow().isoformat()}")
    try:
        target.hardlink_to(path)
    except OSError as err:
        if err.errno not in _NO_HARD_LINKS:
            raise
        path.rename(target)
    return target


def _set_aside(path: Path) -> str:
    """Keep the damaged parameter file under a name of its own; return that name.

    When the write of the new file fails, the next start finds the damage and reports
    it again. Without hard links a failed write loses the report.
    """
    target = keep_as_corrupt(path)
    _LOGGER.error(
        "%s holds no parameter registry; the file is kept as %s and every parameter "
        "has its default",
        path,
        target,
    )
    return target.name


async def _async_read(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry, path: Path
) -> ParameterRegistry:
    """Read the file into a registry, saving what the reading itself changed.

    Damage this reading finds is new: the saved file lists the known one. So it deletes
    the issue of that damage, and with it an earlier "ignore"; the setup of the entry
    creates it again. It does so before the save, which may fail.
    """
    store = schema.parameter_store(hass)
    try:
        raw = await schema.async_load_stored(store)
    except (KeyError, TypeError, NotImplementedError) as err:
        # What Home Assistant raises for JSON that is no file of its storage.
        _LOGGER.warning("Home Assistant cannot read %s: %r", path, err)
        raw = None

    if raw is None and not await hass.async_add_executor_job(path.exists):
        # No file, or Home Assistant moved one that is no JSON aside and reported it.
        registry = ParameterRegistry(hass, entry, store, empty_state(uuid4().hex))
        await registry.async_save()
        return registry

    result = read_state(raw, uuid4().hex)
    if result.rebuilt:
        name = await hass.async_add_executor_job(_set_aside, path)
        registry = ParameterRegistry(
            hass, entry, store, result.state, rebuilt_from=name
        )
        ir.async_delete_issue(hass, DOMAIN, ISSUE_ID_REBUILT)
        await registry.async_save()
        return registry

    skipped, rebuilt_from = _read_kept(raw)
    state = result.state
    if result.skipped:
        state = record_skipped(state, result.skipped, time=dt_util.utcnow())
        # One entry per position: a new damage replaces the one not approved yet.
        entries = {(i.key, i.zone_id): i for i in (*skipped, *result.skipped)}
        skipped = tuple(entries.values())
    registry = ParameterRegistry(
        hass, entry, store, state, skipped=skipped, rebuilt_from=rebuilt_from
    )
    if result.skipped:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_ID_DAMAGED)
        # The file then has neither the damaged positions nor a reason for a version.
        await registry.async_save()
    return registry


async def async_load_registry(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> ParameterRegistry:
    """Return the registry of the file, a new one when there is none to read.

    Damaged data does not raise. A file of a newer version of the integration stays
    as it is and stops the setup; a failure of the disk makes Home Assistant retry.
    """
    path = _parameter_path(hass)
    try:
        return await _async_read(hass, entry, path)
    except UnsupportedStorageVersionError as err:
        # Before HomeAssistantError, its base class: a retry would change nothing.
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key=ERROR_NEWER_PARAMETER_FILE,
            translation_placeholders={
                "file": str(path),
                "found": str(err.found_version),
                "supported": str(err.max_supported_version),
            },
        ) from err
    except (HomeAssistantError, OSError) as err:
        raise _file_not_ready(path, str(err)) from err
