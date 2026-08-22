import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "survivor.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Evidence photos/files linked to a timeline_id
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS timeline_evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timeline_id TEXT NOT NULL,
            file_url TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            filename TEXT,
            content_type TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Legal statute translations linked to a timeline_id
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS timeline_legal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timeline_id TEXT NOT NULL,
            legal_statute TEXT NOT NULL,
            source_text TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Lawyers available in the system
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lawyers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT,
            latitude REAL,
            longitude REAL,
            contact_info TEXT
        )
    """)

    # Connects a timeline_id to a specific lawyer once matched
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS timeline_lawyer_link (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timeline_id TEXT NOT NULL,
            lawyer_id INTEGER NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Documents a lawyer has requested from the user
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS document_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timeline_id TEXT NOT NULL,
            requested_by_lawyer_id INTEGER NOT NULL,
            document_description TEXT NOT NULL,
            fulfilled INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()