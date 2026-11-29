"""The `Backend` interface every cache backend implements."""
from __future__ import annotations

import pathlib
from abc import ABC, abstractmethod
from collections.abc import Iterator

from ..entry import CacheEntry
from ..params import Params


class Backend(ABC):
    """Where a `ReturnCache` keeps its entries.

    Entries are grouped by ``scope`` (one per cached function or method) and
    identified inside it by their `Params`. Implementations only have to
    store and find `CacheEntry` objects; `ReturnCache` does the rest.

    Subclasses must implement every abstract method. ``__len__`` has a generic
    implementation based on `entries` that subclasses can override with a
    faster one.
    """

    @abstractmethod
    def get(self, scope: str, params: Params) -> CacheEntry | None:
        """Return the entry for ``params`` in ``scope``.

        Implementations should call `CacheEntry.touch` on the entry found.

        Args:
            scope: Scope of the entry.
            params: Parameters identifying the entry.

        Returns:
            The entry, or ``None`` if there is none.
        """

    @abstractmethod
    def set(self, scope: str, entry: CacheEntry) -> None:
        """Store ``entry`` in ``scope``, replacing any entry with the same params.

        Args:
            scope: Scope of the entry.
            entry: Entry to store. Its ``params`` identify it.
        """

    @abstractmethod
    def delete(self, scope: str, params: Params) -> CacheEntry | None:
        """Remove the entry for ``params`` in ``scope``.

        Args:
            scope: Scope of the entry.
            params: Parameters identifying the entry.

        Returns:
            The removed entry, or ``None`` if there was none.
        """

    def discard(self, scope: str, params: Params) -> None:
        """Remove the entry for ``params`` in ``scope`` without reading it.

        Unlike `delete`, it doesn't return the entry, so backends that
        serialize entries can skip loading it. The default implementation
        calls `delete`; override it when deleting without reading is cheaper.

        Args:
            scope: Scope of the entry.
            params: Parameters identifying the entry.
        """
        self.delete(scope, params)

    @abstractmethod
    def has(self, scope: str, params: Params) -> bool:
        """Return whether ``scope`` holds an entry for ``params``.

        Args:
            scope: Scope of the entry.
            params: Parameters identifying the entry.

        Returns:
            ``True`` if the entry exists.
        """

    @abstractmethod
    def entries(self, scope: str | None = None) -> Iterator[CacheEntry]:
        """Iterate over stored entries.

        Args:
            scope: Scope to list, or ``None`` for every scope.

        Yields:
            CacheEntry: Each entry, in no particular order.
        """

    @abstractmethod
    def clear(self, scope: str | None = None) -> None:
        """Remove entries.

        Args:
            scope: Scope to empty, or ``None`` to remove every entry.
        """

    def __len__(self) -> int:
        """Return the number of entries in every scope."""
        return sum(1 for _ in self.entries())


class CacheLoadError(ValueError):
    """A saved cache exists but its content can't be loaded.

    Raised for every failure while decoding the content, whatever the
    underlying cause, so callers can catch a single exception. The original
    exception is kept as ``__cause__``. Errors opening or reading the file,
    such as `FileNotFoundError` or `PermissionError`, are not wrapped: they
    are `OSError` as usual.

    The message names the file, the original error and, when it is
    recognized, the likely cause:

    - A class of a stored value was renamed, moved or removed, so it can't be
      imported.
    - An object whose ``__hash__`` uses its own attributes is in a set, or is
      a dict key, inside a reference cycle (e.g. a game in the set of games of
      one of its designers). Pickle hashes it before restoring those
      attributes, so loading fails with `AttributeError`. Use a list or a dict
      keyed by an id instead, or break the cycle.

    Args:
        path: The file that couldn't be loaded.
        error: The original exception.
        missing_class: Dotted name of the class that couldn't be found, when
            that was the cause.

    Attributes:
        path: The file that couldn't be loaded.
        missing_class: Dotted name of the class that couldn't be found, or
            ``None`` if the failure had another cause.
    """

    def __init__(
        self, path: str | pathlib.Path, error: BaseException, missing_class: str | None = None
    ) -> None:
        message = f"Unable to load cache from {path}: {type(error).__name__}: {error}"
        if hint := _load_error_hint(error, missing_class):
            message += f". {hint}"
        super().__init__(message)
        self.path = pathlib.Path(path)
        self.missing_class = missing_class


def _load_error_hint(error: BaseException, missing_class: str | None) -> str | None:
    """Return the likely cause of an unpickling ``error``, if recognized."""
    if missing_class:
        return f"Class {missing_class} can't be found: it was probably renamed, moved or removed"
    if isinstance(error, AttributeError):
        return (
            "This usually means an object whose __hash__ uses its attributes is in a set, or is a dict key, "
            "inside a reference cycle: pickle hashes it before restoring its attributes. "
            "Use a list or a dict keyed by an id instead, or break the cycle"
        )
    return None


__all__ = ["Backend", "CacheLoadError"]
