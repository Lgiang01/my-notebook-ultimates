import pytest
from unittest.mock import patch
from typing import Any, Dict, List
import json

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import Checkpoint, CheckpointMetadata, CheckpointTuple

from my_notebook.database.checkpoint import SurrealDBSaver


class FakeSurrealStore:
    def __init__(self):
        self.checkpoints: Dict[str, Dict[str, Any]] = {}
        self.checkpoint_writes: Dict[str, Dict[str, Any]] = {}

    async def repo_query(self, query: str, variables: Dict[str, Any] = None, settings: Any = None) -> List[Dict[str, Any]]:
        variables = variables or {}
        query_upper = query.strip().upper()

        if "UPSERT" in query_upper:
            record_id = variables.get("id")
            if not record_id:
                raise ValueError("UPSERT query missing id parameter")
            
            # Map parameters to record dict
            record = dict(variables)
            # Remove self-created 'id' from params if we store it by key
            if record_id.startswith("checkpoint:"):
                self.checkpoints[record_id] = record
            elif record_id.startswith("checkpoint_write:"):
                self.checkpoint_writes[record_id] = record
            else:
                raise ValueError(f"Unknown target table in fake upsert id: {record_id}")
            return [record]

        elif "SELECT" in query_upper and "FROM CHECKPOINT_WRITE" in query_upper:
            # Filter writes
            thread_id = variables.get("thread_id")
            checkpoint_ns = variables.get("checkpoint_ns")
            checkpoint_id = variables.get("checkpoint_id")

            results = []
            for w in self.checkpoint_writes.values():
                if (w.get("thread_id") == thread_id and 
                        w.get("checkpoint_ns") == checkpoint_ns and 
                        w.get("checkpoint_id") == checkpoint_id):
                    results.append(w)
            
            # Sort by task_id ASC, idx ASC
            results.sort(key=lambda x: (x.get("task_id", ""), x.get("idx", 0)))
            return results

        elif "SELECT" in query_upper and "FROM CHECKPOINT" in query_upper:
            # Filter checkpoints
            thread_id = variables.get("thread_id")
            checkpoint_ns = variables.get("checkpoint_ns")
            checkpoint_id = variables.get("checkpoint_id")
            before_id = variables.get("before_id")

            results = []
            for cp in self.checkpoints.values():
                # thread_id check (if present in query)
                if "THREAD_ID = $THREAD_ID" in query_upper and cp.get("thread_id") != thread_id:
                    continue
                # checkpoint_ns check
                if "CHECKPOINT_NS = $CHECKPOINT_NS" in query_upper and cp.get("checkpoint_ns") != checkpoint_ns:
                    continue
                # checkpoint_id check
                if "CHECKPOINT_ID = $CHECKPOINT_ID" in query_upper and cp.get("checkpoint_id") != checkpoint_id:
                    continue
                # before check
                if "CHECKPOINT_ID < $BEFORE_ID" in query_upper and cp.get("checkpoint_id") >= before_id:
                    continue
                
                results.append(cp)

            # Sort DESC
            results.sort(key=lambda x: x.get("checkpoint_id", ""), reverse=True)

            # Limit
            if "LIMIT 1" in query_upper and len(results) > 0:
                results = results[:1]
            elif "LIMIT " in query_upper:
                # Basic limit extraction
                parts = query_upper.split("LIMIT")
                try:
                    limit_val = int(parts[-1].strip().split()[0])
                    results = results[:limit_val]
                except (ValueError, IndexError):
                    pass

            return results

        return []


@pytest.mark.asyncio
async def test_surreal_db_saver_round_trip():
    store = FakeSurrealStore()
    saver = SurrealDBSaver()

    with patch("my_notebook.database.checkpoint.repo_query", new=store.repo_query):
        # 1. Test aput & aget_tuple
        config: RunnableConfig = {
            "configurable": {
                "thread_id": "thread-1",
                "checkpoint_ns": "ns-1",
            }
        }
        checkpoint: Checkpoint = {
            "v": 1,
            "id": "checkpoint-1",
            "ts": "2026-06-19T12:00:00Z",
            "channel_values": {"key": "value"},
            "channel_versions": {"key": 1},
            "versions_seen": {},
            "pending_sends": []
        }
        metadata: CheckpointMetadata = {
            "source": "input",
            "step": 1,
            "writes": None,
        }

        # Put checkpoint
        res_config = await saver.aput(config, checkpoint, metadata, {})
        assert res_config["configurable"]["checkpoint_id"] == "checkpoint-1"

        # Get checkpoint tuple
        get_config: RunnableConfig = {
            "configurable": {
                "thread_id": "thread-1",
                "checkpoint_ns": "ns-1",
                "checkpoint_id": "checkpoint-1",
            }
        }
        cp_tuple = await saver.aget_tuple(get_config)
        assert cp_tuple is not None
        assert cp_tuple.checkpoint["id"] == "checkpoint-1"
        assert cp_tuple.metadata["source"] == "input"
        assert cp_tuple.parent_config is None

        # Get latest tuple (no checkpoint_id provided)
        latest_config: RunnableConfig = {
            "configurable": {
                "thread_id": "thread-1",
                "checkpoint_ns": "ns-1",
            }
        }
        cp_tuple_latest = await saver.aget_tuple(latest_config)
        assert cp_tuple_latest is not None
        assert cp_tuple_latest.checkpoint["id"] == "checkpoint-1"

        # 2. Test aput_writes & aget_tuple with writes
        writes = [("channel-1", "write-value")]
        await saver.aput_writes(get_config, writes, "task-1")

        cp_tuple_with_writes = await saver.aget_tuple(get_config)
        assert cp_tuple_with_writes is not None
        assert len(cp_tuple_with_writes.pending_writes) == 1
        assert cp_tuple_with_writes.pending_writes[0][0] == "task-1"
        assert cp_tuple_with_writes.pending_writes[0][1] == "channel-1"
        assert cp_tuple_with_writes.pending_writes[0][2] == "write-value"

        # 3. Test alist
        list_results = []
        async for item in saver.alist(latest_config):
            list_results.append(item)
        assert len(list_results) == 1
        assert list_results[0].checkpoint["id"] == "checkpoint-1"

        # Test filter
        filtered_results = []
        async for item in saver.alist(latest_config, filter={"source": "non-existent"}):
            filtered_results.append(item)
        assert len(filtered_results) == 0


def test_checkpoint_record_key_collision_safety():
    saver = SurrealDBSaver()
    # Test key collision safety: ("a:b", "c") must be different from ("a", "b:c")
    key1 = saver._checkpoint_record_key("a:b", "c")
    key2 = saver._checkpoint_record_key("a", "b:c")
    assert key1 != key2

    # Verify stable output
    key1_again = saver._checkpoint_record_key("a:b", "c")
    assert key1 == key1_again
