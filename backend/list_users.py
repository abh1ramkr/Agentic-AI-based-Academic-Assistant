import sys
import os
from models.database import SessionLocal, User

# Add backend directory to path
sys.path.append(os.path.abspath("d:/agentic-ai-academic-assistant/backend"))

def list_users():
    print("Listing all users...")
    db = SessionLocal()
    try:
        users = db.query(User).all()
        print(f"Total Users Found: {len(users)}")
        for user in users:
            print(f"ID: {user.id} | Username: {user.username} | Role: {user.role} | Pwd: {user.password}")
    except Exception as e:
        print(f"Error listing users: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    list_users()
