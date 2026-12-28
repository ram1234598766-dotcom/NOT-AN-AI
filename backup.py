"""Consistent, atomic SQLite backups using the online backup API."""
import os
from pathlib import Path
import sqlite3
import tempfile


def backup_database(source_path, destination_path):
    """Create and integrity-check a consistent backup before replacing its destination."""
    source = Path(source_path).expanduser().resolve()
    destination = Path(destination_path).expanduser().resolve()
    if source == destination:
        raise ValueError("Backup destination must differ from the source database")
    if not source.is_file():
        raise FileNotFoundError("Source database does not exist")
    if not destination.parent.is_dir():
        raise FileNotFoundError("Backup destination directory does not exist")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=destination.name + ".", suffix=".tmp", dir=str(destination.parent)
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    source_connection = None
    backup_connection = None
    try:
        source_connection = sqlite3.connect(source, timeout=10)
        backup_connection = sqlite3.connect(temporary, timeout=10)
        source_connection.backup(backup_connection)
        result = backup_connection.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise sqlite3.DatabaseError("Backup integrity check failed")
        backup_connection.close()
        backup_connection = None
        source_connection.close()
        source_connection = None
        os.replace(temporary, destination)
        return destination
    finally:
        if backup_connection is not None:
            backup_connection.close()
        if source_connection is not None:
            source_connection.close()
        temporary.unlink(missing_ok=True)


def main(argv=None):
    """Create a local backup from the configured database."""
    import argparse
    from config import load_config

    parser = argparse.ArgumentParser(description="Create and verify a local NOT-AN-AI SQLite backup.")
    parser.add_argument("destination", help="destination SQLite file")
    arguments = parser.parse_args(argv)
    result = backup_database(load_config().database_path, arguments.destination)
    print("Verified backup created:", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
