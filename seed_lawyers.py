from survivor.utils.db import get_connection, init_db

init_db()

# Sample lawyers with real-ish coordinates (adjust city coords as needed)
sample_lawyers = [
    ("Adv. Meera Iyer", "Domestic Violence Law", 22.5726, 88.3639, "meera.iyer@example.com"),
    ("Adv. Karan Pathak", "Family & Criminal Law", 22.5958, 88.4497, "karan.pathak@example.com"),
    ("Adv. Ananya Roy", "Women's Rights & DV Law", 22.5354, 88.3524, "ananya.roy@example.com"),
]

conn = get_connection()
cursor = conn.cursor()

for name, specialization, lat, lng, contact in sample_lawyers:
    cursor.execute(
        "INSERT INTO lawyers (name, specialization, latitude, longitude, contact_info) VALUES (?, ?, ?, ?, ?)",
        (name, specialization, lat, lng, contact)
    )

conn.commit()
conn.close()

print("Sample lawyers added successfully.")
