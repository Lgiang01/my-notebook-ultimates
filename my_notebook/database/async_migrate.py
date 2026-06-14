from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from my_notebook.config import Settings, get_settings
from my_notebook.database.repository import repo_query

DEFAULT_MIGRATIONS_DIR = Path(__file__).with_name("migrations")
MIGRATION_RE = re.compile(r"^(?P<version>\d+).*\.surrealql$")


@dataclass(frozen=True)
class MigrationFile:
    version: int
    name: str
    path: Path
    checksum: str

    @classmethod
    def from_path(cls, path: Path) -> "MigrationFile":
        match = MIGRATION_RE.match(path.name)
        if match is None:
            raise ValueError(f"Invalid migration filename: {path.name}")
        content = path.read_bytes()
        return cls(
            version=int(match.group("version")),
            name=path.name,
            path=path,
            checksum=hashlib.sha256(content).hexdigest(),
        )

    @property
    def sql(self) -> str:
        return self.path.read_text(encoding="utf-8")


class MigrationManager:
    def __init__(
        self,
        migrations_dir: Path | str = DEFAULT_MIGRATIONS_DIR,
        settings: Settings | None = None,
    ) -> None:
        self.migrations_dir = Path(migrations_dir)
        self.settings = settings or get_settings()

    def list_up_migrations(self) -> list[MigrationFile]:
        migrations = [
            MigrationFile.from_path(path)
            for path in self.migrations_dir.glob("*.surrealql")
            if "_down" not in path.stem
        ]
        seen_versions = set()
        for migration in migrations:
            if migration.version in seen_versions:
                raise RuntimeError(f"Duplicate migration version found: {migration.version}")
            seen_versions.add(migration.version)
        return sorted(migrations, key=lambda migration: migration.version)

    async def ensure_schema_migrations_table(self) -> None:
        await repo_query(
            """
            DEFINE TABLE IF NOT EXISTS schema_migrations SCHEMAFULL;
            DEFINE FIELD IF NOT EXISTS version ON TABLE schema_migrations TYPE int;
            DEFINE FIELD IF NOT EXISTS applied_at ON TABLE schema_migrations TYPE datetime DEFAULT time::now();
            DEFINE FIELD IF NOT EXISTS checksum ON TABLE schema_migrations TYPE string;
            DEFINE INDEX IF NOT EXISTS idx_schema_migrations_version ON TABLE schema_migrations COLUMNS version UNIQUE;
            """,
            settings=self.settings,
        )

    async def applied_versions(self) -> dict[int, str]:
        await self.ensure_schema_migrations_table()
        result = await repo_query(
            "SELECT version, checksum FROM schema_migrations;",
            settings=self.settings,
        )
        records = _flatten_query_records(result)
        return {
            int(record["version"]): str(record.get("checksum", ""))
            for record in records
            if "version" in record
        }

    async def apply_pending(self) -> list[MigrationFile]:
        applied = await self.applied_versions()
        applied_now: list[MigrationFile] = []

        for migration in self.list_up_migrations():
            existing_checksum = applied.get(migration.version)
            if existing_checksum == migration.checksum:
                continue
            if existing_checksum and existing_checksum != migration.checksum:
                raise RuntimeError(
                    f"Migration {migration.name} checksum changed after apply."
                )

            logger.info("Applying migration {}", migration.name)
            sql_content = migration.sql.strip()
            if sql_content and not sql_content.endswith(";"):
                sql_content += ";"

            # Run migration SQL directly without a transaction, as SurrealDB DDL (DEFINE TABLE/FIELD/INDEX)
            # is not supported inside transaction blocks.
            await repo_query(sql_content, settings=self.settings)

            # Record that the migration was successfully applied
            await repo_query(
                "CREATE type::thing('schema_migrations', $version) SET version = $version, applied_at = time::now(), checksum = $checksum;",
                {"version": migration.version, "checksum": migration.checksum},
                settings=self.settings,
            )
            applied_now.append(migration)

        return applied_now


def _flatten_query_records(result: Any) -> list[dict[str, Any]]:
    if isinstance(result, list):
        if result and isinstance(result[0], dict) and "result" in result[0]:
            nested = result[0]["result"]
            return nested if isinstance(nested, list) else []
        return [item for item in result if isinstance(item, dict)]
    return []

