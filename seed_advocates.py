from advocate_connect.db import get_connection, init_db

init_db()

sample_advocates = [
    ("Adv. Ritu Sen", "Corporate & Contract Law", 22.5726, 88.3639, "ritu.sen@example.com", "10+ years in corporate contract disputes."),
    ("Adv. Farhan Ali", "Consumer & Cyber Law", 22.5958, 88.4497, "farhan.ali@example.com", "Specializes in online fraud and consumer rights cases."),
    ("Adv. Neha Kapoor", "Property & Civil Law", 22.5354, 88.3524, "neha.kapoor@example.com", "Handles property disputes and civil litigation."),
]

conn = get_connection()
cursor = conn.cursor()

for name, specialization, lat, lng, contact, bio in sample_advocates:
    cursor.execute(
        "INSERT INTO advocates (name, specialization, latitude, longitude, contact_info, bio) VALUES (?, ?, ?, ?, ?, ?)",
        (name, specialization, lat, lng, contact, bio)
    )

conn.commit()
conn.close()

print("Sample advocates added successfully.")
