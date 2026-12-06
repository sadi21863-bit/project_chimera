from __future__ import annotations

import asyncio

import chimera.game_master as game_master_module
from chimera.game_master import GameMaster
from chimera.models import (
    ActionType,
    DecideRequest,
    MemoryRecord,
    NpcAction,
    NpcContext,
)


class FakeMemory:
    """Stands in for MemoryStore and records what the GameMaster stores."""

    def __init__(self) -> None:
        self.records: list[tuple[str, str, dict]] = []
        self.relationship_updates: list[tuple[str, str, float]] = []

    def record(self, npc_id: str, text: str, metadata: dict | None = None) -> str:
        self.records.append((npc_id, text, metadata or {}))
        return f"doc-{len(self.records)}"

    def recall(self, npc_id: str, query: str, top_k: int = 5) -> list[str]:
        return []

    def update_relationship(self, from_npc: str, to_npc: str, delta: float) -> float:
        self.relationship_updates.append((from_npc, to_npc, delta))
        return delta


def _run_decide(monkeypatch, action: NpcAction) -> FakeMemory:
    memory = FakeMemory()
    master = GameMaster(memory=memory)

    async def fake_generate(_ctx, _memories):
        return action, "test"

    monkeypatch.setattr(game_master_module, "generate_action", fake_generate)

    request = DecideRequest(
        context=NpcContext(
            npc_id="alex",
            name="Alex",
            current_room="bedroom_1",
            schedule_goal="head to the kitchen",
        )
    )
    asyncio.run(master.decide(request))
    return memory


def test_move_decision_does_not_write_memory(monkeypatch):
    """A MOVE is a prediction; the client records the outcome after executing it.

    Writing it here as well stored every movement twice in SERVER mode.
    """
    memory = _run_decide(
        monkeypatch,
        NpcAction(action=ActionType.MOVE, target_room="kitchen", reason="breakfast"),
    )

    assert memory.records == []


def test_speak_decision_updates_relationship_without_writing_memory(monkeypatch):
    memory = _run_decide(
        monkeypatch,
        NpcAction(action=ActionType.SPEAK, target_npc="jordan", text="Morning."),
    )

    assert memory.records == []
    assert memory.relationship_updates == [("alex", "jordan", 0.05)]


def test_client_reported_outcome_is_stored_exactly_once():
    """The single ingestion point for an outcome is POST /memory/record."""
    memory = FakeMemory()
    master = GameMaster(memory=memory)

    master.record_memory(
        MemoryRecord(
            npc_id="alex",
            text="Moved to kitchen: breakfast",
            event_type="movement",
        )
    )

    assert len(memory.records) == 1
    assert memory.records[0][1] == "Moved to kitchen: breakfast"
