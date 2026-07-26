from collections.abc import AsyncIterator, Iterator
from typing import Any, Optional, Sequence, cast
import json
import base64
import hashlib

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    ChannelVersions,
    get_checkpoint_id,
)
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from my_notebook.database.repository import repo_query


class SurrealDBSaver(BaseCheckpointSaver):
    def __init__(self, *, serde=None):
        super().__init__(serde=serde)

    def _checkpoint_record_key(self, *parts: str) -> str:
        # Stable SHA-256 hash from JSON array of parts to prevent key collision
        serialized = json.dumps(parts)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = str(checkpoint["id"])
        parent_checkpoint_id = config["configurable"].get("checkpoint_id")
        if parent_checkpoint_id:
            parent_checkpoint_id = str(parent_checkpoint_id)

        type_, serialized_checkpoint = self.serde.dumps_typed(checkpoint)
        if isinstance(serialized_checkpoint, bytes):
            checkpoint_str = base64.b64encode(serialized_checkpoint).decode("ascii")
            checkpoint_b64 = True
        else:
            checkpoint_str = serialized_checkpoint
            checkpoint_b64 = False

        from langgraph.checkpoint.base import get_checkpoint_metadata
        metadata_payload = get_checkpoint_metadata(config, metadata)
        serialized_metadata = json.dumps(metadata_payload, ensure_ascii=False)

        safe_id = self._checkpoint_record_key(thread_id, checkpoint_ns, checkpoint_id)

        query = """
        UPSERT type::thing($id) CONTENT {
            thread_id: $thread_id,
            checkpoint_ns: $checkpoint_ns,
            checkpoint_id: $checkpoint_id,
            parent_checkpoint_id: $parent_checkpoint_id,
            type: $type,
            checkpoint: $checkpoint,
            checkpoint_b64: $checkpoint_b64,
            metadata: $metadata
        };
        """
        params = {
            "id": f"checkpoint:{safe_id}",
            "thread_id": thread_id,
            "checkpoint_ns": checkpoint_ns,
            "checkpoint_id": checkpoint_id,
            "parent_checkpoint_id": parent_checkpoint_id,
            "type": type_,
            "checkpoint": checkpoint_str,
            "checkpoint_b64": checkpoint_b64,
            "metadata": serialized_metadata,
        }
        await repo_query(query, params)

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    async def aget_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = get_checkpoint_id(config)

        if checkpoint_id:
            query = """
            SELECT * FROM checkpoint 
            WHERE thread_id = $thread_id AND checkpoint_ns = $checkpoint_ns AND checkpoint_id = $checkpoint_id 
            LIMIT 1;
            """
            params = {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": str(checkpoint_id),
            }
        else:
            query = """
            SELECT * FROM checkpoint 
            WHERE thread_id = $thread_id AND checkpoint_ns = $checkpoint_ns 
            ORDER BY checkpoint_id DESC 
            LIMIT 1;
            """
            params = {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
            }

        results = await repo_query(query, params)
        if not results:
            return None

        row = results[0]

        # Fetch writes
        writes_query = """
        SELECT task_id, idx, channel, type, value, value_b64 FROM checkpoint_write 
        WHERE thread_id = $thread_id AND checkpoint_ns = $checkpoint_ns AND checkpoint_id = $checkpoint_id 
        ORDER BY task_id ASC, idx ASC;
        """
        writes_params = {
            "thread_id": row["thread_id"],
            "checkpoint_ns": row["checkpoint_ns"],
            "checkpoint_id": row["checkpoint_id"],
        }
        writes_results = await repo_query(writes_query, writes_params)

        final_config = {
            "configurable": {
                "thread_id": row["thread_id"],
                "checkpoint_ns": row["checkpoint_ns"],
                "checkpoint_id": row["checkpoint_id"],
            }
        }

        checkpoint_val = row["checkpoint"]
        if row.get("checkpoint_b64"):
            checkpoint_bytes = base64.b64decode(checkpoint_val.encode("ascii"))
        else:
            checkpoint_bytes = checkpoint_val.encode("utf-8") if isinstance(checkpoint_val, str) else checkpoint_val

        metadata_val = row["metadata"]
        metadata_dict = json.loads(metadata_val) if isinstance(metadata_val, str) else (metadata_val or {})

        parent_config = None
        if row.get("parent_checkpoint_id"):
            parent_config = {
                "configurable": {
                    "thread_id": row["thread_id"],
                    "checkpoint_ns": row["checkpoint_ns"],
                    "checkpoint_id": row["parent_checkpoint_id"],
                }
            }

        writes = []
        for w in writes_results:
            w_val = w["value"]
            if w.get("value_b64"):
                w_bytes = base64.b64decode(w_val.encode("ascii"))
            else:
                w_bytes = w_val.encode("utf-8") if isinstance(w_val, str) else w_val
            writes.append((
                w["task_id"],
                w["channel"],
                self.serde.loads_typed((w["type"], w_bytes))
            ))

        return CheckpointTuple(
            final_config,
            self.serde.loads_typed((row["type"], checkpoint_bytes)),
            cast(CheckpointMetadata, metadata_dict),
            parent_config,
            writes,
        )

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        # task_path is not utilized currently but kept for interface signature compliance
        thread_id = str(config["configurable"]["thread_id"])
        checkpoint_ns = str(config["configurable"].get("checkpoint_ns", ""))
        checkpoint_id = str(config["configurable"]["checkpoint_id"])

        for idx, (channel, value) in enumerate(writes):
            type_, val_serialized = self.serde.dumps_typed(value)
            if isinstance(val_serialized, bytes):
                val_str = base64.b64encode(val_serialized).decode("ascii")
                val_b64 = True
            else:
                val_str = val_serialized
                val_b64 = False

            safe_id = self._checkpoint_record_key(thread_id, checkpoint_ns, checkpoint_id, task_id, str(idx))

            query = """
            UPSERT type::thing($id) CONTENT {
                thread_id: $thread_id,
                checkpoint_ns: $checkpoint_ns,
                checkpoint_id: $checkpoint_id,
                task_id: $task_id,
                idx: $idx,
                channel: $channel,
                type: $type,
                value: $value,
                value_b64: $value_b64
            };
            """
            params = {
                "id": f"checkpoint_write:{safe_id}",
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
                "task_id": task_id,
                "idx": idx,
                "channel": channel,
                "type": type_,
                "value": val_str,
                "value_b64": val_b64,
            }
            await repo_query(query, params)

    async def alist(
        self,
        config: Optional[RunnableConfig],
        *,
        filter: Optional[dict[str, Any]] = None,
        before: Optional[RunnableConfig] = None,
        limit: Optional[int] = None,
    ) -> AsyncIterator[CheckpointTuple]:
        conditions = []
        params = {}

        if config:
            conditions.append("thread_id = $thread_id")
            params["thread_id"] = str(config["configurable"]["thread_id"])
            if config["configurable"].get("checkpoint_ns") is not None:
                conditions.append("checkpoint_ns = $checkpoint_ns")
                params["checkpoint_ns"] = str(config["configurable"]["checkpoint_ns"])

        if before:
            conditions.append("checkpoint_id < $before_id")
            params["before_id"] = str(before["configurable"]["checkpoint_id"])

        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        query = f"SELECT * FROM checkpoint {where_clause} ORDER BY checkpoint_id DESC"
        if limit is not None:
            query += f" LIMIT {limit}"

        results = await repo_query(query, params)

        for row in results:
            writes_query = """
            SELECT task_id, idx, channel, type, value, value_b64 FROM checkpoint_write 
            WHERE thread_id = $thread_id AND checkpoint_ns = $checkpoint_ns AND checkpoint_id = $checkpoint_id 
            ORDER BY task_id ASC, idx ASC;
            """
            writes_params = {
                "thread_id": row["thread_id"],
                "checkpoint_ns": row["checkpoint_ns"],
                "checkpoint_id": row["checkpoint_id"],
            }
            writes_results = await repo_query(writes_query, writes_params)

            final_config = {
                "configurable": {
                    "thread_id": row["thread_id"],
                    "checkpoint_ns": row["checkpoint_ns"],
                    "checkpoint_id": row["checkpoint_id"],
                }
            }

            checkpoint_val = row["checkpoint"]
            if row.get("checkpoint_b64"):
                checkpoint_bytes = base64.b64decode(checkpoint_val.encode("ascii"))
            else:
                checkpoint_bytes = checkpoint_val.encode("utf-8") if isinstance(checkpoint_val, str) else checkpoint_val

            metadata_val = row["metadata"]
            metadata_dict = json.loads(metadata_val) if isinstance(metadata_val, str) else (metadata_val or {})

            parent_config = None
            if row.get("parent_checkpoint_id"):
                parent_config = {
                    "configurable": {
                        "thread_id": row["thread_id"],
                        "checkpoint_ns": row["checkpoint_ns"],
                        "checkpoint_id": row["parent_checkpoint_id"],
                    }
                }

            writes = []
            for w in writes_results:
                w_val = w["value"]
                if w.get("value_b64"):
                    w_bytes = base64.b64decode(w_val.encode("ascii"))
                else:
                    w_bytes = w_val.encode("utf-8") if isinstance(w_val, str) else w_val
                writes.append((
                    w["task_id"],
                    w["channel"],
                    self.serde.loads_typed((w["type"], w_bytes))
                ))

            if filter:
                match = True
                for k, v in filter.items():
                    if metadata_dict.get(k) != v:
                        match = False
                        break
                if not match:
                    continue

            yield CheckpointTuple(
                final_config,
                self.serde.loads_typed((row["type"], checkpoint_bytes)),
                cast(CheckpointMetadata, metadata_dict),
                parent_config,
                writes,
            )

    # Sync compatibility wrappers
    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.aput(config, checkpoint, metadata, new_versions))

        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            return pool.submit(
                lambda: asyncio.run(self.aput(config, checkpoint, metadata, new_versions))
            ).result()

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.aget_tuple(config))

        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            return pool.submit(
                lambda: asyncio.run(self.aget_tuple(config))
            ).result()

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(self.aput_writes(config, writes, task_id, task_path))
            return

        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            pool.submit(
                lambda: asyncio.run(self.aput_writes(config, writes, task_id, task_path))
            ).result()


    def list(
        self,
        config: Optional[RunnableConfig],
        *,
        filter: Optional[dict[str, Any]] = None,
        before: Optional[RunnableConfig] = None,
        limit: Optional[int] = None,
    ) -> Iterator[CheckpointTuple]:
        import asyncio
        async def _collect():
            res = []
            async for x in self.alist(config, filter=filter, before=before, limit=limit):
                res.append(x)
            return res

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            results = asyncio.run(_collect())
            return iter(results)

        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            results = pool.submit(lambda: asyncio.run(_collect())).result()
            return iter(results)
