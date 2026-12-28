"""SQLite connection lifecycle helpers for the local assistant."""
from contextlib import contextmanager
import sqlite3

from schema import initialize


@contextmanager
def open_database(path, timeout=10):
    """Yield an initialized connection and always close it after transaction handling."""
    connection = sqlite3.connect(path, timeout=timeout)
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        initialize(connection)
        try:
            yield connection
        except BaseException:
            if connection.in_transaction:
                connection.rollback()
            raise
        else:
            if connection.in_transaction:
                connection.commit()
    finally:
        connection.close()
