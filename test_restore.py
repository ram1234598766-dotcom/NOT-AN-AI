import sqlite3
import tempfile
import unittest
from pathlib import Path

from backup import backup_database
from restore import restore_database
from storage import open_database


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.sqlite3"
        self.backup = self.root / "backup.sqlite3"
        self.destination = self.root / "restored.sqlite3"
        with open_database(self.source) as connection:
            connection.execute(
                "INSERT INTO chat_messages(conversation,role,content,created) VALUES(1,'user','from backup',1)"
            )
        backup_database(self.source, self.backup)
        with open_database(self.destination) as connection:
            connection.execute(
                "INSERT INTO chat_messages(conversation,role,content,created) VALUES(1,'user','old data',1)"
            )

    def tearDown(self):
        self.tmp.cleanup()

    def test_restore_replaces_database_with_verified_backup(self):
        result = restore_database(self.backup, self.destination)
        self.assertEqual(result, self.destination.resolve())
        with sqlite3.connect(self.destination) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                connection.execute("SELECT content FROM chat_messages").fetchall(),
                [("from backup",)],
            )

    def test_invalid_backup_preserves_existing_database(self):
        invalid = self.root / "invalid.sqlite3"
        invalid.write_bytes(b"not a database")
        with self.assertRaises(sqlite3.DatabaseError):
            restore_database(invalid, self.destination)
        with sqlite3.connect(self.destination) as connection:
            self.assertEqual(
                connection.execute("SELECT content FROM chat_messages").fetchall(),
                [("old data",)],
            )
        self.assertEqual(list(self.root.glob("restored.sqlite3.*.restore.tmp")), [])

    def test_rejects_backup_from_newer_schema(self):
        newer = self.root / "newer.sqlite3"
        with sqlite3.connect(self.backup) as connection:
            connection.execute("PRAGMA user_version=999")
        with self.assertRaisesRegex(ValueError, "newer application"):
            restore_database(self.backup, self.destination)
        with sqlite3.connect(self.destination) as connection:
            self.assertEqual(
                connection.execute("SELECT content FROM chat_messages").fetchall(),
                [("old data",)],
            )

    def test_refuses_destination_with_wal_sidecar(self):
        Path(str(self.destination) + "-wal").write_bytes(b"")
        with self.assertRaisesRegex(RuntimeError, "Stop the application"):
            restore_database(self.backup, self.destination)

    def test_rejects_same_source_and_destination(self):
        with self.assertRaisesRegex(ValueError, "must differ"):
            restore_database(self.backup, self.backup)

    def test_missing_backup_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            restore_database(self.root / "missing.sqlite3", self.destination)


if __name__ == "__main__":
    unittest.main()
