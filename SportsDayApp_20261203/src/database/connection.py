import os
import sqlite3

def get_db_path():
    """Generates an absolute path to ensure DB is written in sportsday-desktop/data/."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_dir = os.path.join(base_dir, "data")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "sportsday.db")

def get_connection():
    """Establishes an active database session with foreign key limits enabled."""
    conn = sqlite3.connect(get_db_path())
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn
