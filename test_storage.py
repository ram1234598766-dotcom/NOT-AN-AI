import sqlite3
import tempfile
import unittest
from pathlib import Path

from storage import open_database


class StorageLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "storage.sqlite3"

    def tearDown(self):
        self.tmp.cleanup()

    def test_connection_is_closed_after_success(self):
        with open_database(self.path) as connection:
            connection.execute(
                "INSERT INTO chat_messages(conversation,role,content,created) VALUES(1,'user','saved',1)"
            )
        with self.assertRaises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")
        with open_database(self.path) as reopened:
            self.assertEqual(
                reopened.execute("SELECT content FROM chat_messages").fetchall(),
                [("saved",)],
            )

    def test_connection_is_closed_and_transaction_rolled_back_after_failure(self):
        with self.assertRaisesRegex(RuntimeError, "force rollback"):
            with open_database(self.path) as connection:
                connection.execute(
                    "INSERT INTO chat_messages(conversation,role,content,created) VALUES(1,'user','temporary',1)"
                )
                raise RuntimeError("force rollback")
        with self.assertRaises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")
        with open_database(self.path) as reopened:
            self.assertEqual(
                reopened.execute("SELECT content FROM chat_messages").fetchall(),
                [],
            )


if __name__ == "__main__":
    unittest.main()
