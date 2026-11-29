"""`MemoryBackend`: keeps entries in a dict inside the current process."""
from __future__ import annotations

import pickle
from collections.abc import Iterator
from pathlib import Path
from typing import Self

from ..entry import CacheEntry
from ..params import Params
from .base import Backend, CacheLoadError


class MemoryBackend(Backend):
    """In-process backend, and the default of `ReturnCache`.

    It is the fastest option, but entries are neither shared with other
    processes nor kept after the process exits, unless you `save` them and
    `load` them later. Arguments and results only need to be picklable if
    you `save`.
    """

    def __init__(self) -> None:
        self._scopes: dict[str, dict[Params, CacheEntry]] = {}

    def get(self, scope: str, params: Params) -> CacheEntry | None:
        """See `Backend.get`."""
        entry = self._scopes.get(scope, {}).get(params)
        if entry is not None:
            entry.touch()
        return entry

    def set(self, scope: str, entry: CacheEntry) -> None:
        """See `Backend.set`."""
        self._scopes.setdefault(scope, {})[entry.params] = entry

    def delete(self, scope: str, params: Params) -> CacheEntry | None:
        """See `Backend.delete`."""
        return self._scopes.get(scope, {}).pop(params, None)

    def has(self, scope: str, params: Params) -> bool:
        """See `Backend.has`."""
        return params in self._scopes.get(scope, {})

    def entries(self, scope: str | None = None) -> Iterator[CacheEntry]:
        """See `Backend.entries`."""
        stores = self._scopes.values() if scope is None else [self._scopes.get(scope, {})]
        for store in stores:
            yield from store.values()

    def clear(self, scope: str | None = None) -> None:
        """See `Backend.clear`."""
        if scope is None:
            self._scopes.clear()
        else:
            self._scopes.pop(scope, None)

    def __len__(self) -> int:
        return sum(len(store) for store in self._scopes.values())

    def save(self, path: str | Path) -> None:
        """Pickle every entry to a file.

        Missing parent directories are created and an existing file is
        overwritten.

        Args:
            path: File to write.

        Raises:
            pickle.PicklingError: When an argument or result can't be pickled.
        """

        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("wb") as f:
            pickle.dump(self._scopes, f, protocol=pickle.HIGHEST_PROTOCOL)

    @classmethod
    def load(cls, path: str | Path) -> Self:
        """Create a backend with the entries written by `save`.

        Warning:
            Loading unpickles the file, which can run arbitrary code. Only
            load files you trust.

        Args:
            path: File previously written by `save`.

        Returns:
            A new backend holding the saved entries.

        Raises:
            FileNotFoundError: When ``path`` doesn't exist.
            OSError: When ``path`` can't be opened or read, e.g.
                `PermissionError`.
            CacheLoadError: When the file's content can't be loaded, whatever
                the cause (corrupt file, renamed class, a hashed object in a
                reference cycle...). The message names the original error and
                the likely cause, and the original error is its ``__cause__``.
                Its ``missing_class`` names the class that couldn't be found,
                if that was the cause.
        """

        backend = cls()
        with Path(path).open("rb") as f:
            unpickler = _Unpickler(f)
            try:
                backend._scopes = unpickler.load()
            except OSError:
                raise
            except Exception as error:  # unpickling can raise almost anything
                raise CacheLoadError(path, error, missing_class=unpickler.missing_class) from error
        return backend


class _Unpickler(pickle.Unpickler):
    """Unpickler that records the class it couldn't find, if any."""

    missing_class: str | None = None

    def find_class(self, module: str, name: str) -> object:
        try:
            return super().find_class(module, name)
        except (ImportError, AttributeError):
            self.missing_class = f"{module}.{name}"
            raise


__all__ = ["MemoryBackend"]
