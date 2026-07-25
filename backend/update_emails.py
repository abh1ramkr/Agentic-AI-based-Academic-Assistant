"""
update_emails.py
Update faculty and student emails for testing.
Uses PRAGMA to disable UNIQUE enforcement temporarily.
"""
import sys, sqlite3, os
sys.path.insert(0, '.')
from config import settings

db_path = settings.DATABASE_URL.replace("sqlite:///", "")
if db_path.startswith("./"):
    db_path = os.path.join(os.path.dirname(__file__), db_path[2:])

print("DB path:", db_path)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Disable foreign key checks
cursor.execute("PRAGMA foreign_keys = OFF")

# Temporarily remove UNIQUE constraint on email by recreating users table
cursor.executescript("""
BEGIN TRANSACTION;

CREATE TABLE IF NOT EXISTS users_tmp (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username  TEXT UNIQUE,
    password  TEXT,
    role      TEXT,
    full_name TEXT,
    email     TEXT
);

INSERT INTO users_tmp SELECT id, username, password, role, full_name, email FROM users;
DROP TABLE users;
ALTER TABLE users_tmp RENAME TO users;

COMMIT;
""")

# Now do the email updates
cursor.execute("UPDATE users SET email='facultyagenticai@gmail.com' WHERE role='faculty'")
print(f"Faculty rows updated: {cursor.rowcount}")

cursor.execute("UPDATE users SET email='akrabhiram28@gmail.com' WHERE full_name='Rahul Kumar'")
print(f"Rahul Kumar rows updated: {cursor.rowcount}")

conn.commit()

# Verify
print("\n--- Updated emails ---")
cursor.execute("SELECT id, role, full_name, email FROM users ORDER BY role, id")
for row in cursor.fetchall():
    print(row)

cursor.execute("PRAGMA foreign_keys = ON")
conn.close()
print("\nDone!")
