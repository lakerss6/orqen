import pytest

from orqen import InMemoryStore, Message, SessionConflict, SQLiteStore, ToolCall


@pytest.mark.parametrize("backend", [InMemoryStore, SQLiteStore])
def test_session_versions_prevent_lost_updates(backend, tmp_path):
    store = backend() if backend is InMemoryStore else backend(tmp_path / "state.sqlite3")
    version, initial = store.load("a")
    assert initial == []
    saved = [
        Message("assistant", calls=(ToolCall("1", "add", "{}"),)),
        Message("tool", "result", tool_call_id="1"),
    ]
    store.save("a", version, saved)
    with pytest.raises(SessionConflict):
        store.save("a", version, [])
    assert store.load("a") == (version + 1, saved)
    saved.clear()
    assert len(store.load("a")[1]) == 2


def test_sqlite_memory_survives_reopen(tmp_path):
    path = tmp_path / "state.sqlite3"
    first = SQLiteStore(path)
    first.remember("one", "preferences", {"theme": "dark"})
    first.remember("one", "preferences", {"theme": "light"})
    second = SQLiteStore(path)
    assert second.recall("one", "preferences") == {"theme": "light"}
    assert second.recall("two", "preferences", []) == []
