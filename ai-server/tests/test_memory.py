from __future__ import annotations

from chimera.memory import MemoryStore


def test_record_and_recall(tmp_path):
    store = MemoryStore(persist_dir=tmp_path / "chroma")
    store.record("alex", "Had breakfast with Jordan in the kitchen.")
    results = store.recall("alex", "breakfast kitchen", top_k=3)
    assert results
    assert "breakfast" in results[0].lower()


def test_record_ids_are_unique_after_delete(tmp_path):
    """A deleted memory's id must not be reused by the next record().

    The previous implementation built ids from collection.count(), so deleting the
    only memory reset the count to 0 and the next write reused the same id, which
    Chroma rejects as a duplicate - losing the memory.
    """
    store = MemoryStore(persist_dir=tmp_path / "chroma")
    first = store.record("alex", "First memory.")
    store._collection("alex").delete(ids=[first])

    second = store.record("alex", "Second memory.")

    assert second != first
    assert store._collection("alex").count() == 1


class _NoCountCollection:
    """Delegates add() but fails loudly if record() ever reads count()."""

    def __init__(self, inner) -> None:
        self._inner = inner

    def count(self) -> int:
        raise AssertionError("record() must not derive ids from collection.count()")

    def add(self, documents, metadatas, ids):
        return self._inner.add(documents=documents, metadatas=metadatas, ids=ids)


def test_record_does_not_depend_on_collection_count(tmp_path, monkeypatch):
    """This is the concurrent-writer case: ids must not come from the count.

    Reading count() then writing is a race - two writers see the same value and
    produce the same id, which Chroma rejects.
    """
    store = MemoryStore(persist_dir=tmp_path / "chroma")
    inner = store._collection("alex")
    monkeypatch.setattr(store, "_collection", lambda _npc: _NoCountCollection(inner))

    first = store.record("alex", "Writer one.")
    second = store.record("alex", "Writer two.")

    assert first != second
    assert inner.count() == 2


def test_record_does_not_mutate_caller_metadata(tmp_path):
    store = MemoryStore(persist_dir=tmp_path / "chroma")
    metadata = {"event_type": "movement"}

    store.record("alex", "Moved to the kitchen.", metadata)

    assert metadata == {"event_type": "movement"}


def test_recall_empty_collection_returns_empty_list(tmp_path):
    store = MemoryStore(persist_dir=tmp_path / "chroma")
    assert store.recall("alex", "anything") == []


def test_get_relationships_labels(tmp_path):
    store = MemoryStore(persist_dir=tmp_path / "chroma")
    entries = {
        (e["from_npc"], e["to_npc"]): e for e in store.get_relationships()
    }
    alex_jordan = entries.get(("alex", "jordan")) or entries.get(("jordan", "alex"))
    assert alex_jordan is not None
    assert alex_jordan["label"] == "friend"  # seeded score 0.6 > 0.5


def test_update_relationship_persists_across_instances(tmp_path):
    persist_dir = tmp_path / "chroma"
    store = MemoryStore(persist_dir=persist_dir)
    new_score = store.update_relationship("alex", "casey", 0.9)
    assert -1.0 <= new_score <= 1.0

    reloaded = MemoryStore(persist_dir=persist_dir)
    entries = {
        (e["from_npc"], e["to_npc"]): e["score"] for e in reloaded.get_relationships()
    }
    score = entries.get(("alex", "casey"))
    if score is None:
        score = entries.get(("casey", "alex"))
    assert score == new_score
