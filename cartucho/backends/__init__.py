"""Cache backends for `ReturnCache`.

- `MemoryBackend`: in-process dict (default).
- `RedisBackend`: shared Redis server (``pip install cartucho[redis]``).

New backends subclass `Backend`. `CacheLoadError` is raised when a saved
cache can't be loaded.
"""
from .base import Backend, CacheLoadError
from .memory import MemoryBackend
from .redis import RedisBackend

__all__ = ["Backend", "CacheLoadError", "MemoryBackend", "RedisBackend"]
