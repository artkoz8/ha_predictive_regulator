"""History of the changes of the source of every logical input.

A change of the source can make the value of an input jump although nothing changed
in the home, so each one is kept: its time, the input, the source before and the one
after. The last source of every input is kept too, so that a restart records only a
difference. An input with no value has no source.

The history has a file of its own, written after every change. Nothing that file
holds, or fails to hold, stops the regulator. A damaged file is set aside under a
name of its own and the history starts empty.
"""

import asyncio
import logging
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, TypeIs

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import STORAGE_DIR

from . import schema
from .const import SOURCE_HISTORY_LIMIT, SOURCE_HISTORY_STORE_KEY
from .inputs import InputId, Quantity, SourceId, SourceKind
from .parameter_store import keep_as_corrupt

if TYPE_CHECKING:
    from collections.abc import Collection

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.storage import Store

    from . import PredictiveRegulatorConfigEntry

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SourceChange:
    """One change of the source of an input; None: no value."""

    time: datetime
    input_id: InputId
    old: SourceId | None
    new: SourceId | None


@dataclass(frozen=True, slots=True)
class HistoryState:
    """The last source of every input and the last changes, the oldest first."""

    # An input with no item has no source, or never had one.
    last: Mapping[InputId, SourceId] = field(default_factory=dict)
    changes: tuple[SourceChange, ...] = ()


def record_selection(
    state: HistoryState,
    selected: Mapping[InputId, SourceId | None],
    *,
    time: datetime,
) -> HistoryState:
    """Return the history after the inputs took these sources; None: no value.

    An input that is not in selected keeps its last source. The state itself comes
    back when no source differs from the last one.
    """
    changes = [
        SourceChange(time, input_id, state.last.get(input_id), source)
        for input_id, source in selected.items()
        if state.last.get(input_id) != source
    ]
    if not changes:
        return state
    last = dict(state.last)
    for change in changes:
        if change.new is None:
            del last[change.input_id]
        else:
            last[change.input_id] = change.new
    kept = (*state.changes, *changes)[-SOURCE_HISTORY_LIMIT:]
    return HistoryState(last, kept)


def forget_inputs(state: HistoryState, owner_ids: Collection[str]) -> HistoryState:
    """Drop the last source of the inputs of every item other than owner_ids.

    The inputs of the home stay, and so do the changes. The state itself comes back
    when nothing is dropped.
    """
    last = {
        input_id: source
        for input_id, source in state.last.items()
        if input_id.owner_id is None or input_id.owner_id in owner_ids
    }
    if len(last) == len(state.last):
        return state
    return replace(state, last=last)


# --- Reading the file -------------------------------------------------------------


def _is_mapping(value: object) -> TypeIs[Mapping[object, object]]:
    return isinstance(value, Mapping)


def _is_list(value: object) -> TypeIs[list[object]]:
    return isinstance(value, list)


# The errors name the type and not the value, which may be the whole file; the log
# would bury the name of the copy under it.


def _mapping(raw: object) -> Mapping[object, object]:
    if not _is_mapping(raw):
        raise ValueError(f"no object: {type(raw).__name__}")
    return raw


def _items(raw: object) -> list[object]:
    if not _is_list(raw):
        raise ValueError(f"no list: {type(raw).__name__}")
    return raw


def _text(raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError(f"no text: {type(raw).__name__}")
    return raw


def _read_input(item: Mapping[object, object]) -> InputId:
    owner_id = item.get("owner_id")
    return InputId(
        Quantity(_text(item.get("quantity"))),
        None if owner_id is None else _text(owner_id),
    )


def _read_source(raw: object) -> SourceId:
    item = _mapping(raw)
    return SourceId(
        SourceKind(_text(item.get("kind"))),
        _text(item.get("device_id")),
        _text(item.get("entity_id")),
    )


def _read_change(raw: object) -> SourceChange:
    item = _mapping(raw)
    time = datetime.fromisoformat(_text(item.get("time")))
    if time.tzinfo is None:
        raise ValueError(f"a time without a zone: {time}")
    old = item.get("old")
    new = item.get("new")
    return SourceChange(
        time,
        _read_input(item),
        None if old is None else _read_source(old),
        None if new is None else _read_source(new),
    )


def read_history(raw: object) -> HistoryState:
    """Return the history of the data of a file; raise ValueError when it is none."""
    data = _mapping(raw)
    last = {
        _read_input(item): _read_source(item.get("source"))
        for item in map(_mapping, _items(data.get("last")))
    }
    changes = tuple(map(_read_change, _items(data.get("changes"))))
    return HistoryState(last, changes)


# --- The history of a loaded entry ------------------------------------------------


class SourceHistory:
    """The history of a loaded entry and the file that keeps it."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: PredictiveRegulatorConfigEntry,
        store: Store[schema.StoredSourceHistory] | None,
        state: HistoryState,
    ) -> None:
        """Take over what was read; store None: nothing is saved in this run."""
        self._hass = hass
        self._entry = entry
        self._store = store
        self._state = state
        self._writes: set[asyncio.Task[None]] = set()

    @property
    def state(self) -> HistoryState:
        """Return the last sources and the changes."""
        return self._state

    def async_record(
        self, selected: Mapping[InputId, SourceId | None], *, time: datetime
    ) -> None:
        """Record the inputs whose source changed and save the history."""
        self._async_replace(record_selection(self._state, selected, time=time))

    def async_forget_inputs(self, owner_ids: Collection[str]) -> None:
        """Forget the last source of the inputs of removed zones and circuits."""
        self._async_replace(forget_inputs(self._state, owner_ids))

    async def async_wait_for_writes(self) -> None:
        """Wait until no write is in progress, however long the disk takes.

        The next start reads the file, or the removal of the entry deletes it;
        neither may happen while an older write is still on its way.
        """
        while self._writes:
            await asyncio.wait(self._writes)

    def _async_replace(self, state: HistoryState) -> None:
        # The rules return the state itself when they change nothing.
        if state is self._state:
            return
        self._state = state
        self.async_save()

    def async_save(self) -> None:
        """Start a write of the file; nothing when this run saves nothing."""
        if self._store is None:
            return
        # A task of the entry: neither the cycle nor the start waits for the disk.
        write = self._entry.async_create_task(
            self._hass,
            self._store.async_save(schema.stored_source_history(self._state)),
            "write of the source history file",
        )
        self._writes.add(write)
        write.add_done_callback(self._writes.discard)


async def async_load_history(
    hass: HomeAssistant, entry: PredictiveRegulatorConfigEntry
) -> SourceHistory:
    """Return the history of the file, an empty one when there is none to read.

    Nothing raises. A damaged file is kept under a name of its own and an empty
    history is written in its place. A file of a newer version of the integration,
    one the disk does not give and a damaged one the disk does not set aside stay as
    they are, and nothing is saved until the next start.
    """
    store = schema.source_history_store(hass)
    path = Path(hass.config.path(STORAGE_DIR, SOURCE_HISTORY_STORE_KEY))
    try:
        try:
            raw = await schema.async_load_stored_history(store)
            # No file, or Home Assistant moved one that is no JSON aside and reported
            # it. It answers None for some damaged files too, which are still there.
            if raw is None and not await hass.async_add_executor_job(path.exists):
                return SourceHistory(hass, entry, store, HistoryState())
            return SourceHistory(hass, entry, store, read_history(raw))
        except (KeyError, TypeError, ValueError, NotImplementedError) as err:
            # The first, second and last are what Home Assistant raises for JSON
            # that is no file of its storage.
            target = await hass.async_add_executor_job(keep_as_corrupt, path)
            _LOGGER.warning(
                "%s holds no history of the sources (%r); the file is kept as %s and "
                "the history of the sources starts empty",
                path,
                err,
                target,
            )
    except (HomeAssistantError, OSError) as err:
        # A newer version, or a failure of the disk.
        _LOGGER.error(
            "Cannot read or set aside %s, so the history of the sources is not saved "
            "until the next start: %s",
            path,
            err,
        )
        return SourceHistory(hass, entry, None, HistoryState())
    history = SourceHistory(hass, entry, store, HistoryState())
    # Now, not at the next change: the damaged file would otherwise be found, and
    # copied again, by every start until a source changes.
    history.async_save()
    return history
