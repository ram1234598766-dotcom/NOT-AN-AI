"""Versioned, backward-compatible SQLite schema initialization."""
import time

SCHEMA_VERSION = 7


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
        connection.execute("CREATE TABLE IF NOT EXISTS saved_sources(id INTEGER PRIMARY KEY,title TEXT NOT NULL,url TEXT NOT NULL UNIQUE,excerpt TEXT NOT NULL DEFAULT '',created REAL NOT NULL)")
        source_columns = {row[1] for row in connection.execute("PRAGMA table_info(saved_sources)")}
        if "note" not in source_columns:
            connection.execute("ALTER TABLE saved_sources ADD COLUMN note TEXT NOT NULL DEFAULT ''")
        if "read_at" not in source_columns:
            connection.execute("ALTER TABLE saved_sources ADD COLUMN read_at REAL")
        if "provenance" not in source_columns:
            connection.execute("ALTER TABLE saved_sources ADD COLUMN provenance TEXT NOT NULL DEFAULT '{}' ")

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
        connection.execute("""CREATE TABLE IF NOT EXISTS research_collections(
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            description TEXT NOT NULL DEFAULT '',
            created REAL NOT NULL,
            updated REAL NOT NULL
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS collection_sources(
            collection_id INTEGER NOT NULL REFERENCES research_collections(id) ON DELETE CASCADE,
            source_id INTEGER NOT NULL REFERENCES saved_sources(id) ON DELETE CASCADE,
            added REAL NOT NULL,
            PRIMARY KEY(collection_id,source_id)
        )""")
        if version < 3:
            connection.execute("PRAGMA user_version=3")
        if version < 4:
            connection.execute("PRAGMA user_version=4")
        connection.execute("""CREATE TABLE IF NOT EXISTS saved_source_tags(
            source_id INTEGER NOT NULL REFERENCES saved_sources(id) ON DELETE CASCADE,
            tag TEXT NOT NULL COLLATE NOCASE,
            PRIMARY KEY(source_id,tag)
        )""")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_saved_source_tags_tag ON saved_source_tags(tag)")
        if version < 5:
            connection.execute("PRAGMA user_version=5")
        if version < 6:
            connection.execute("PRAGMA user_version=6")
        message_columns = {row[1] for row in connection.execute("PRAGMA table_info(chat_messages)")}
        if "comparisons" not in message_columns:
            connection.execute("ALTER TABLE chat_messages ADD COLUMN comparisons TEXT")
        if version < 7:
            connection.execute("PRAGMA user_version=7")
        connection.execute("RELEASE SAVEPOINT schema_init")
        if owned:
            connection.commit()
    except BaseException:
        connection.execute("ROLLBACK TO SAVEPOINT schema_init")
        connection.execute("RELEASE SAVEPOINT schema_init")
        if owned:
            connection.rollback()
        raise
