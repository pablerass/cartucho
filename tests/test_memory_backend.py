import pickle

import pytest

from cartucho.backends import CacheLoadError, MemoryBackend
from cartucho.entry import CacheEntry
from cartucho.params import Params

P = Params([("game_id", 13)])


class Game:
    def __init__(self, game_id):
        self.game_id = game_id
        self.designers = []

    def __hash__(self):
        return hash(self.game_id)


class Designer:
    def __init__(self, games):
        self.games = games


def _save_designed_game(path, container):
    game = Game(13)
    game.designers.append(Designer(container([game])))
    backend = MemoryBackend()
    backend.set("games", CacheEntry(P, game))
    backend.save(path)


def test_save_and_load(tmp_path):
    path = tmp_path / "cache.pickle"
    _save_designed_game(path, list)

    entry = MemoryBackend.load(path).get("games", P)

    assert entry is not None
    game = entry.result

    assert game.designers[0].games[0] is game


def test_load_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        MemoryBackend.load(tmp_path / "missing.pickle")


def test_load_corrupt_file(tmp_path):
    path = tmp_path / "cache.pickle"
    path.write_bytes(b"not a pickle")

    with pytest.raises(CacheLoadError, match="Unable to load cache from .*cache.pickle: UnpicklingError") as info:
        MemoryBackend.load(path)

    assert isinstance(info.value.__cause__, pickle.UnpicklingError)
    assert info.value.path == path


def test_load_hashed_object_in_cycle(tmp_path):
    path = tmp_path / "cache.pickle"
    _save_designed_game(path, set)

    with pytest.raises(CacheLoadError, match="AttributeError.*reference cycle") as info:
        MemoryBackend.load(path)

    assert isinstance(info.value.__cause__, AttributeError)
    assert info.value.missing_class is None


def test_load_missing_class(tmp_path, monkeypatch):
    path = tmp_path / "cache.pickle"
    _save_designed_game(path, list)
    monkeypatch.delitem(globals(), "Game")

    with pytest.raises(CacheLoadError, match="renamed, moved or removed") as info:
        MemoryBackend.load(path)

    assert info.value.missing_class == f"{__name__}.Game"


def test_cache_load_error_is_value_error():
    assert issubclass(CacheLoadError, ValueError)
