import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "advocate_connect.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS advocates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT,
            latitude REAL,
            longitude REAL,
            contact_info TEXT,
            bio TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS advocate_connections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name TEXT,
            advocate_id INTEGER NOT NULL,
            message TEXT,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM advocates")
    if cursor.fetchone()[0] == 0:
        sample_advocates = [
            ("Adv. Ritu Sen", "Corporate & Contract Law", 22.5726, 88.3639, "ritu.sen@example.com", "10+ years in corporate contract disputes."),
            ("Adv. Farhan Ali", "Consumer & Cyber Law", 22.5958, 88.4497, "farhan.ali@example.com", "Specializes in online fraud and consumer rights cases."),
            ("Adv. Neha Kapoor", "Property & Civil Law", 22.5354, 88.3524, "neha.kapoor@example.com", "Handles property disputes and civil litigation."),
        ]
        for name, specialization, lat, lng, contact, bio in sample_advocates:
            cursor.execute(
                "INSERT INTO advocates (name, specialization, latitude, longitude, contact_info, bio) VALUES (?, ?, ?, ?, ?, ?)",
                (name, specialization, lat, lng, contact, bio)
            )

    conn.commit()
    conn.close()