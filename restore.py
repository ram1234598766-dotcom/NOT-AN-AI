"""Validated, atomic restore of a local SQLite database backup."""
import os
from pathlib import Path
import sqlite3
import tempfile

from schema import SCHEMA_VERSION


REQUIRED_TABLES = {"conversations", "chat_messages", "cache_v2", "messages"}


def _validate_database(connection):
    result = connection.execute("PRAGMA integrity_check").fetchone()
    if not result or result[0] != "ok":
        raise sqlite3.DatabaseError("Database integrity check failed")
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise ValueError("Backup was created by a newer application version")
    tables = {
        row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    missing = REQUIRED_TABLES - tables
    if missing:
        raise ValueError("Backup is missing required application tables")


def restore_database(backup_path, destination_path):
    """Validate a backup, then atomically replace an inactive destination database."""
    source = Path(backup_path).expanduser().resolve()
    destination = Path(destination_path).expanduser().resolve()
    if source == destination:
        raise ValueError("Restore source and destination must differ")
    if not source.is_file():
        raise FileNotFoundError("Backup database does not exist")
    if not destination.parent.is_dir():
        raise FileNotFoundError("Restore destination directory does not exist")
    if Path(str(destination) + "-wal").exists() or Path(str(destination) + "-shm").exists():
        raise RuntimeError("Stop the application and close SQLite connections before restoring")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=destination.name + ".", suffix=".restore.tmp", dir=str(destination.parent)
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    source_connection = None
    target_connection = None
    try:
        source_connection = sqlite3.connect(source, timeout=10)
        _validate_database(source_connection)
        target_connection = sqlite3.connect(temporary, timeout=10)
        source_connection.backup(target_connection)
        _validate_database(target_connection)
        target_connection.close()
        target_connection = None
        source_connection.close()
        source_connection = None
        os.replace(temporary, destination)
        return destination
    finally:
        if target_connection is not None:
            target_connection.close()
        if source_connection is not None:
            source_connection.close()
        temporary.unlink(missing_ok=True)


def main(argv=None):
    """Restore a verified local backup to the configured database path."""
    import argparse
    from config import load_config

    parser = argparse.ArgumentParser(
        description="Restore a verified NOT-AN-AI SQLite backup. Stop the app first."
    )
    parser.add_argument("backup", help="backup SQLite file to restore")
    arguments = parser.parse_args(argv)
    result = restore_database(arguments.backup, load_config().database_path)
    print("Verified database restored:", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
