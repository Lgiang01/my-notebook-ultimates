from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union, TypeVar

from loguru import logger
from surrealdb import AsyncSurreal, RecordID  # type: ignore

from my_notebook.config import Settings, get_settings
from my_notebook.exceptions import DatabaseUnavailableError

T = TypeVar("T", Dict[str, Any], List[Dict[str, Any]])


def parse_record_ids(obj: Any) -> Any:
    """Recursively parse and convert RecordIDs into strings."""
    if isinstance(obj, dict):
        return {k: parse_record_ids(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [parse_record_ids(item) for item in obj]
    elif isinstance(obj, RecordID):
        return str(obj)
    return obj


def ensure_record_id(value: Union[str, RecordID]) -> RecordID:
    """Ensure a value is a RecordID."""
    if isinstance(value, RecordID):
        return value
    if isinstance(value, str):
        import urllib.parse
        value = urllib.parse.unquote(value)
    return RecordID.parse(value)


_db_client: Any = None
_db_settings_hash: Optional[tuple] = None
_db_lock = asyncio.Lock()
_db_operation_lock = asyncio.Lock()


@asynccontextmanager
async def db_connection(settings: Settings | None = None):
    global _db_client, _db_settings_hash, _db_lock
    active_settings = settings or get_settings()
    current_hash = (
        active_settings.surreal_url,
        active_settings.surreal_user,
        active_settings.surreal_password,
        active_settings.surreal_namespace,
        active_settings.surreal_database,
    )

    try:
        from surrealdb import AsyncSurreal  # type: ignore
    except ImportError as exc:
        raise DatabaseUnavailableError("SurrealDB client is not installed.") from exc

    await _db_operation_lock.acquire()
    async with _db_lock:
        need_connect = False
        if _db_client is None or _db_settings_hash != current_hash:
            need_connect = True
        else:
            # Check if websocket connection is closed
            socket = getattr(_db_client, "socket", None)
            if socket is not None and getattr(socket, "closed", True):
                need_connect = True
            else:
                # Quick check to ensure the connection is active
                try:
                    await _db_client.query("RETURN true;")
                except Exception:
                    need_connect = True

        if need_connect:
            if _db_client is not None:
                try:
                    await _db_client.close()
                except Exception:
                    pass
            _db_client = AsyncSurreal(active_settings.surreal_url)
            try:
                await _db_client.signin(
                    {
                        "username": active_settings.surreal_user,
                        "password": active_settings.surreal_password,
                    }
                )
                await _db_client.use(
                    active_settings.surreal_namespace,
                    active_settings.surreal_database,
                )
                _db_settings_hash = current_hash
            except Exception as exc:
                _db_client = None
                _db_settings_hash = None
                logger.debug("SurrealDB connection failed: {}", exc.__class__.__name__)
                _db_operation_lock.release()
                raise DatabaseUnavailableError("SurrealDB is unavailable.") from exc

    try:
        yield _db_client
    except Exception:
        # Reset global client if socket got closed or something went wrong with the connection
        async with _db_lock:
            if _db_client is not None:
                socket = getattr(_db_client, "socket", None)
                if socket is None or getattr(socket, "closed", True):
                    _db_client = None
                    _db_settings_hash = None
        raise
    finally:
        _db_operation_lock.release()


async def repo_query(
    query: str,
    variables: dict[str, Any] | None = None,
    settings: Settings | None = None,
) -> Any:
    """Execute a SurrealQL query and return the results"""
    async with db_connection(settings=settings) as connection:
        try:
            result = parse_record_ids(await connection.query(query, variables))
            if isinstance(result, str):
                raise RuntimeError(result)
            return result
        except RuntimeError as e:
            # RuntimeError is raised for retriable transaction conflicts - log at debug to avoid noise
            logger.debug(str(e))
            raise
        except Exception as e:
            logger.exception(e)
            raise


async def repo_create(
    table: str,
    data: Dict[str, Any],
    settings: Settings | None = None,
) -> Dict[str, Any]:
    """Create a new record in the specified table"""
    data.pop("id", None)
    data["created"] = datetime.now(timezone.utc)
    data["updated"] = datetime.now(timezone.utc)
    try:
        async with db_connection(settings=settings) as connection:
            result = parse_record_ids(await connection.insert(table, data))
            if isinstance(result, str):
                raise RuntimeError(result)
            # If it's a list, return the first element
            if isinstance(result, list) and len(result) > 0:
                return result[0]
            return result
    except RuntimeError as e:
        logger.error(str(e))
        raise
    except Exception as e:
        logger.exception(e)
        raise RuntimeError("Failed to create record")


async def repo_relate(
    source: str,
    relationship: str,
    target: str,
    data: Optional[Dict[str, Any]] = None,
    settings: Settings | None = None,
) -> List[Dict[str, Any]]:
    """Create a relationship between two records with optional data"""
    if data is None:
        data = {}
    source_id = str(ensure_record_id(source))
    target_id = str(ensure_record_id(target))
    query = f"RELATE {source_id}->{relationship}->{target_id} CONTENT $data;"
    variables = {
        "data": data,
    }
    return await repo_query(query, variables, settings=settings)


async def repo_upsert(
    table: str,
    id: Optional[str],
    data: Dict[str, Any],
    add_timestamp: bool = False,
    settings: Settings | None = None,
) -> List[Dict[str, Any]]:
    """Create or update a record in the specified table"""
    data.pop("id", None)
    if add_timestamp:
        data["updated"] = datetime.now(timezone.utc)
    
    if id:
        if isinstance(id, RecordID) or ":" in str(id):
            target = ensure_record_id(id)
        else:
            target = ensure_record_id(f"{table}:{id}")
    else:
        target = table

    query = "UPSERT $target MERGE $data;"
    variables = {
        "target": target,
        "data": data,
    }
    return await repo_query(query, variables, settings=settings)


async def repo_update(
    table: str,
    id: str,
    data: Dict[str, Any],
    settings: Settings | None = None,
) -> List[Dict[str, Any]]:
    """Update an existing record by table and id"""
    try:
        if isinstance(id, RecordID) or ":" in str(id):
            record_id = id
        else:
            record_id = f"{table}:{id}"
        data.pop("id", None)
        if "created" in data and isinstance(data["created"], str):
            data["created"] = datetime.fromisoformat(data["created"])
        data["updated"] = datetime.now(timezone.utc)
        
        query = "UPDATE $record_id MERGE $data;"
        variables = {
            "record_id": ensure_record_id(record_id),
            "data": data,
        }
        result = await repo_query(query, variables, settings=settings)
        return parse_record_ids(result)
    except Exception as e:
        raise RuntimeError(f"Failed to update record: {str(e)}")


async def repo_delete(
    record_id: Union[str, RecordID],
    settings: Settings | None = None,
) -> Any:
    """Delete a record by record id"""
    try:
        async with db_connection(settings=settings) as connection:
            return await connection.delete(ensure_record_id(record_id))
    except Exception as e:
        logger.exception(e)
        raise RuntimeError(f"Failed to delete record: {str(e)}")


async def repo_insert(
    table: str,
    data: List[Dict[str, Any]],
    ignore_duplicates: bool = False,
    settings: Settings | None = None,
) -> List[Dict[str, Any]]:
    """Create new records in the specified table"""
    try:
        async with db_connection(settings=settings) as connection:
            result = parse_record_ids(await connection.insert(table, data))
            if isinstance(result, str):
                raise RuntimeError(result)
            return result
    except RuntimeError as e:
        if ignore_duplicates and "already contains" in str(e):
            return []
        error_str = str(e).lower()
        if "transaction" in error_str or "conflict" in error_str:
            logger.debug(str(e))
        else:
            logger.error(str(e))
        raise
    except Exception as e:
        if ignore_duplicates and "already contains" in str(e):
            return []
        logger.exception(e)
        raise RuntimeError("Failed to create record")


async def check_database_connection(settings: Settings) -> None:
    async with db_connection(settings=settings) as connection:
        await connection.query("RETURN true;")
