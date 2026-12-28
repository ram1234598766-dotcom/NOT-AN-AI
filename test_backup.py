import sqlite3
import tempfile
import unittest
from pathlib import Path

from backup import backup_database
from storage import open_database


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.sqlite3"
        self.destination = self.root / "backups" / "daily.sqlite3"
        (self.root / "backups").mkdir()
        with open_database(self.source) as connection:
            connection.execute(
                "INSERT INTO chat_messages(conversation,role,content,created) VALUES(1,'user','backup me',1)"
            )

    def tearDown(self):
        self.tmp.cleanup()

    def test_backup_is_consistent_and_restorable(self):
        result = backup_database(self.source, self.destination)
        self.assertEqual(result, self.destination.resolve())
        with sqlite3.connect(self.destination) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                connection.execute("SELECT content FROM chat_messages").fetchall(),
                [("backup me",)],
            )

    def test_existing_backup_is_replaced_only_after_success(self):
        self.destination.write_bytes(b"previous valid backup placeholder")
        result = backup_database(self.source, self.destination)
        self.assertEqual(result, self.destination.resolve())
        with sqlite3.connect(self.destination) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_rejects_same_source_and_destination(self):
        with self.assertRaisesRegex(ValueError, "differ from the source"):
            backup_database(self.source, self.source)

    def test_missing_source_does_not_create_destination(self):
        missing = self.root / "missing.sqlite3"
        with self.assertRaises(FileNotFoundError):
            backup_database(missing, self.destination)
        self.assertFalse(self.destination.exists())

    def test_failed_backup_preserves_existing_destination(self):
        invalid_source = self.root / "invalid.sqlite3"
        invalid_source.write_bytes(b"not a sqlite database")
        previous = b"keep the prior destination untouched"
        self.destination.write_bytes(previous)
        with self.assertRaises(sqlite3.DatabaseError):
            backup_database(invalid_source, self.destination)
        self.assertEqual(self.destination.read_bytes(), previous)
        self.assertEqual(
            list(self.destination.parent.glob(self.destination.name + ".*.tmp")),
            [],
        )

    def test_missing_destination_directory_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            backup_database(self.source, self.root / "missing" / "backup.sqlite3")


if __name__ == "__main__":
    unittest.main()
