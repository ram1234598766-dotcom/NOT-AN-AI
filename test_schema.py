import sqlite3
import unittest
from schema import initialize, SCHEMA_VERSION

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("PRAGMA foreign_keys=ON")

    def tearDown(self):
        self.db.close()

    def test_new_database(self):
        initialize(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        self.assertEqual(self.db.execute("SELECT count(*) FROM conversations").fetchone()[0], 1)

    def test_legacy_history_is_preserved(self):
        self.db.execute("CREATE TABLE messages(role TEXT,content TEXT)")
        self.db.execute("INSERT INTO messages VALUES('user','hello')")
        initialize(self.db)
        initialize(self.db)
        self.assertEqual(self.db.execute("SELECT content FROM chat_messages").fetchall(), [('hello',)])
        self.assertEqual(self.db.execute("SELECT content FROM messages").fetchall(), [('hello',)])

    def test_unknown_newer_version_is_rejected(self):
        self.db.execute("PRAGMA user_version=999")
        with self.assertRaises(RuntimeError):
            initialize(self.db)
        self.assertIsNone(self.db.execute("SELECT name FROM sqlite_master WHERE name='conversations'").fetchone())

    def test_existing_conversation_is_not_overwritten(self):
        initialize(self.db)
        self.db.execute("UPDATE conversations SET title='Existing' WHERE id=1")
        initialize(self.db)
        self.assertEqual(self.db.execute("SELECT title FROM conversations WHERE id=1").fetchone()[0], 'Existing')

if __name__ == "__main__":
    unittest.main()
