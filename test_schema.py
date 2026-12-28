import sqlite3
import tempfile
import threading
from pathlib import Path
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

    def test_version_one_database_migrates_saved_sources_without_losing_history(self):
        self.db.execute("CREATE TABLE conversations(id INTEGER PRIMARY KEY,title TEXT NOT NULL,created REAL NOT NULL)")
        self.db.execute("CREATE TABLE chat_messages(id INTEGER PRIMARY KEY,conversation INTEGER NOT NULL,role TEXT NOT NULL,content TEXT NOT NULL,mode TEXT,sources TEXT,created REAL NOT NULL)")
        self.db.execute("CREATE TABLE cache_v2(q TEXT PRIMARY KEY,data TEXT,saved REAL)")
        self.db.execute("CREATE TABLE messages(role TEXT,content TEXT)")
        self.db.execute("INSERT INTO conversations VALUES(1,'Existing',1)")
        self.db.execute("INSERT INTO chat_messages(conversation,role,content,created) VALUES(1,'user','keep this',1)")
        self.db.execute("PRAGMA user_version=1")
        initialize(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        self.assertEqual(self.db.execute("SELECT content FROM chat_messages").fetchall(), [('keep this',)])
        self.assertIsNotNone(self.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='saved_sources'").fetchone())
        self.assertIsNotNone(self.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='saved_source_tags'").fetchone())

    def test_version_four_database_migrates_saved_source_tags(self):
        initialize(self.db)
        self.db.execute("DROP TABLE saved_source_tags")
        self.db.execute("PRAGMA user_version=4")
        initialize(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        self.assertIsNotNone(self.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='saved_source_tags'").fetchone())

    def test_version_five_database_migrates_source_provenance_without_data_loss(self):
        initialize(self.db)
        self.db.execute(
            "INSERT INTO saved_sources(title,url,excerpt,created) VALUES(?,?,?,?)",
            ("Existing source", "https://example.org/existing", "Keep this excerpt", 123.0),
        )
        self.db.execute("PRAGMA user_version=5")
        self.db.execute("ALTER TABLE saved_sources DROP COLUMN provenance")
        initialize(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        row = self.db.execute(
            "SELECT title,url,excerpt,created,provenance FROM saved_sources"
        ).fetchone()
        self.assertEqual(row, ("Existing source", "https://example.org/existing", "Keep this excerpt", 123.0, "{}"))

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

    def test_failed_migration_rolls_back_schema_and_version(self):
        self.db.execute("CREATE TABLE messages(wrong_column TEXT)")
        with self.assertRaises(sqlite3.OperationalError):
            initialize(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 0)
        tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(tables, {"messages"})
        self.assertFalse(self.db.in_transaction)

    def test_nested_migration_preserves_caller_transaction(self):
        self.db.execute("CREATE TABLE messages(role TEXT,content TEXT)")
        self.db.execute("INSERT INTO messages VALUES('user','pending')")
        initialize(self.db)
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 0)
        tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(tables, {"messages"})

    def test_existing_conversation_is_not_overwritten(self):
        initialize(self.db)
        self.db.execute("UPDATE conversations SET title='Existing' WHERE id=1")
        initialize(self.db)
        self.assertEqual(self.db.execute("SELECT title FROM conversations WHERE id=1").fetchone()[0], 'Existing')

    def test_parallel_initialization_preserves_single_legacy_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.db'
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE messages(role TEXT,content TEXT)")
                db.execute("INSERT INTO messages VALUES('user','legacy')")
            barrier = threading.Barrier(4)
            errors = []
            def worker():
                try:
                    with sqlite3.connect(path, timeout=10) as db:
                        db.execute("PRAGMA foreign_keys=ON")
                        barrier.wait(timeout=5)
                        initialize(db)
                except Exception as exc:
                    errors.append(exc)
            threads = [threading.Thread(target=worker) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=15)
            self.assertFalse(any(thread.is_alive() for thread in threads))
            self.assertEqual(errors, [])
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute("SELECT content FROM chat_messages").fetchall(), [('legacy',)])

if __name__ == "__main__":
    unittest.main()
