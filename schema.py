"""Versioned, backward-compatible SQLite schema initialization."""
import time

SCHEMA_VERSION = 1


def initialize(connection):
    """Initialize atomically without committing an existing caller transaction."""
    owned = not connection.in_transaction
    if owned:
        connection.execute("BEGIN IMMEDIATE")
    connection.execute("SAVEPOINT schema_init")
    try:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError("Database schema is newer than this application")
        connection.execute("CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY,title TEXT NOT NULL,created REAL NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS chat_messages(id INTEGER PRIMARY KEY,conversation INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,role TEXT NOT NULL,content TEXT NOT NULL,mode TEXT,sources TEXT,created REAL NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS cache_v2(q TEXT PRIMARY KEY,data TEXT,saved REAL)")
        connection.execute("CREATE TABLE IF NOT EXISTS messages(role TEXT,content TEXT)")
        inserted = connection.execute(
            "INSERT OR IGNORE INTO conversations VALUES(1,?,?)",
            ("New conversation", time.time()),
        ).rowcount
        if inserted:
            connection.execute(
                "INSERT INTO chat_messages(conversation,role,content,created) "
                "SELECT 1,role,content,? FROM messages ORDER BY rowid", (time.time(),)
            )
        if version == 0:
            connection.execute("PRAGMA user_version=1")
        connection.execute("RELEASE SAVEPOINT schema_init")
        if owned:
            connection.commit()
    except BaseException:
        connection.execute("ROLLBACK TO SAVEPOINT schema_init")
        connection.execute("RELEASE SAVEPOINT schema_init")
        if owned:
            connection.rollback()
        raise
