"""Versioned, backward-compatible SQLite schema initialization."""
import sqlite3
import time

SCHEMA_VERSION = 1

def initialize(connection):
    """Initialize legacy-compatible tables and reject unknown newer schemas."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise RuntimeError("Database schema is newer than this application")
    with connection:
        connection.execute("CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY,title TEXT NOT NULL,created REAL NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS chat_messages(id INTEGER PRIMARY KEY,conversation INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,role TEXT NOT NULL,content TEXT NOT NULL,mode TEXT,sources TEXT,created REAL NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS cache_v2(q TEXT PRIMARY KEY,data TEXT,saved REAL)")
        connection.execute("CREATE TABLE IF NOT EXISTS messages(role TEXT,content TEXT)")
        if not connection.execute("SELECT 1 FROM conversations WHERE id=1").fetchone():
            connection.execute("INSERT INTO conversations VALUES(1,?,?)", ("New conversation", time.time()))
            connection.execute("INSERT INTO chat_messages(conversation,role,content,created) SELECT 1,role,content,? FROM messages ORDER BY rowid", (time.time(),))
        if version == 0:
            connection.execute("PRAGMA user_version=1")
