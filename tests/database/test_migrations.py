from pathlib import Path

from my_notebook.database.async_migrate import MigrationManager


def test_migration_manager_orders_up_migrations_by_numeric_prefix(tmp_path: Path) -> None:
    (tmp_path / "002_second.surrealql").write_text("RETURN 2;", encoding="utf-8")
    (tmp_path / "001_first.surrealql").write_text("RETURN 1;", encoding="utf-8")
    (tmp_path / "001_first_down.surrealql").write_text("RETURN 0;", encoding="utf-8")

    manager = MigrationManager(migrations_dir=tmp_path)

    migrations = manager.list_up_migrations()

    assert [migration.version for migration in migrations] == [1, 2]
    assert [migration.name for migration in migrations] == [
        "001_first.surrealql",
        "002_second.surrealql",
    ]


def test_migration_checksum_changes_with_file_content(tmp_path: Path) -> None:
    migration_path = tmp_path / "001_schema.surrealql"
    migration_path.write_text("RETURN 1;", encoding="utf-8")

    manager = MigrationManager(migrations_dir=tmp_path)
    first_checksum = manager.list_up_migrations()[0].checksum

    migration_path.write_text("RETURN 2;", encoding="utf-8")
    second_checksum = manager.list_up_migrations()[0].checksum

    assert first_checksum != second_checksum


def test_migration_manager_throws_on_duplicate_version(tmp_path: Path) -> None:
    import pytest
    (tmp_path / "001_first.surrealql").write_text("RETURN 1;", encoding="utf-8")
    (tmp_path / "001_duplicate.surrealql").write_text("RETURN 2;", encoding="utf-8")

    manager = MigrationManager(migrations_dir=tmp_path)
    with pytest.raises(RuntimeError, match="Duplicate migration version found: 1"):
        manager.list_up_migrations()
