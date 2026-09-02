import asyncio
import os
import uuid

import pytest
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import Checkpoint, CheckpointMetadata

from my_notebook.database.checkpoint import SurrealDBSaver
from my_notebook.database.repository import repo_query


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_SURREAL_INTEGRATION") != "1",
    reason="Set RUN_SURREAL_INTEGRATION=1 with local SurrealDB running",
)


@pytest.mark.asyncio
async def test_checkpoint_round_trip_resume_and_concurrent_writes_real_surrealdb() -> None:
    thread_id = f"integration-{uuid.uuid4()}"
    config: RunnableConfig = {
        "configurable": {"thread_id": thread_id, "checkpoint_ns": "agent"}
    }
    checkpoint: Checkpoint = {
        "v": 1,
        "id": "00000000-0000-7000-8000-000000000001",
        "ts": "2026-06-21T00:00:00Z",
        "channel_values": {"messages": ["hello"]},
        "channel_versions": {"messages": 1},
        "versions_seen": {},
        "pending_sends": [],
    }
    metadata: CheckpointMetadata = {
        "source": "input",
        "step": 1,
        "writes": None,
    }

    try:
        saver = SurrealDBSaver()
        saved_config = await saver.aput(config, checkpoint, metadata, {})
        await asyncio.gather(
            saver.aput_writes(saved_config, [("research", "evidence")], "task-a"),
            saver.aput_writes(saved_config, [("critique", "review")], "task-b"),
        )

        resumed = await SurrealDBSaver().aget_tuple(config)

        assert resumed is not None
        assert resumed.checkpoint["channel_values"] == {"messages": ["hello"]}
        assert {(write[0], write[1], write[2]) for write in resumed.pending_writes} == {
            ("task-a", "research", "evidence"),
            ("task-b", "critique", "review"),
        }
    finally:
        await repo_query(
            "DELETE checkpoint WHERE thread_id = $thread_id; "
            "DELETE checkpoint_write WHERE thread_id = $thread_id;",
            {"thread_id": thread_id},
        )
