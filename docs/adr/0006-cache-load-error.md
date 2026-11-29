# 6. One error for a saved cache that can't be loaded

Date: 2026-11-30

## Status

Accepted

## Context

`MemoryBackend.load()` let any exception from `pickle.load` reach the caller:
`UnpicklingError` or `EOFError` for a corrupt file, `ModuleNotFoundError` or
`AttributeError` for a renamed class, and `AttributeError` for less obvious
causes. Its docstring only listed `FileNotFoundError`.

Callers that want to recover can't list those exceptions, so they end up
catching `Exception`. Carton did that and logged a single warning before
starting with an empty cache. This hid a bug for weeks: every cache it saved
failed to load, and the only symptom was slow requests.

The bug itself is a limit of pickle. Carton's games keep their designers, and
each designer keeps its games in a set. The game's `__hash__` uses its
`bgg_id`. Pickle rebuilds the cycle by creating the game empty, then reaching
the designer's set, which hashes the game before its attributes are restored:
`AttributeError: 'BGGGame' object has no attribute 'bgg_id'`. Saving works;
only loading fails.

## Decision

**Every failure while decoding a saved cache raises `CacheLoadError`**, a
`ValueError` subclass exported from `cartucho.backends`.

- The original exception is kept as ``__cause__``, and the message names the
  file, the original exception and, when it is recognized, the likely cause:
  a class that was renamed, moved or removed, or a hashed object in a set
  inside a reference cycle.
- A missing class is detected by overriding `Unpickler.find_class`, the only
  place pickle looks classes up, and recording the class that failed in
  `CacheLoadError.missing_class`. Pickle's own messages are not parsed: their
  wording isn't part of its API and changed in Python 3.14.
- Errors opening or reading the file are not wrapped. `FileNotFoundError`,
  `PermissionError` and other `OSError` mean the file isn't available, not
  that its content is broken, and callers handle them differently (a missing
  file is usually a first run).
- Cartucho doesn't try to load such cycles. Callers fix their data: a list or
  a dict keyed by an id instead of the set, or no cycle.

## Alternatives considered

- **Document the pickle exceptions and keep them.** Rejected: the list can't
  be complete, it exposes pickle to callers, and it would change if the
  storage format changes ([ADR 3](0003-storage-format.md)).
- **A builtin exception (`ValueError`).** Rejected as the only type: catching
  `ValueError` around `load()` also catches unrelated errors. Subclassing it
  keeps that option for callers who prefer it.
- **Load cycles through sets** with a custom unpickler that fills sets after
  every object is restored. Rejected: it needs pickle's private pure-Python
  pickler, returns a `set` subclass, and only covers sets, not dict keys or
  frozensets.

## Consequences

- Callers catch `CacheLoadError` instead of `Exception`, so bugs in their own
  code are no longer hidden by that `except`.
- Callers catching the pickle exceptions directly must catch `CacheLoadError`
  instead. This is a breaking change, acceptable while cartucho is in alpha.
- `RedisBackend` still lets pickle's exceptions out when an entry can't be
  decoded. Whether it should raise `CacheLoadError` or treat the entry as a
  miss is not decided yet.
- The missing class hint is reliable. The reference cycle hint is a heuristic:
  any other `AttributeError` gets it. An unrecognized failure gets only the
  original error.
