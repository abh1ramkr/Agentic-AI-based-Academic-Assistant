import sys
import os
from sqlalchemy.orm import Session
from models.database import SessionLocal, User
from services.auth_service import authenticate_user

# Add backend directory to path
sys.path.append(os.path.abspath("d:/agentic-ai-academic-assistant/backend"))

def test_faculty_login():
    print("Testing Faculty Login...")
    db = SessionLocal()
    try:
        username = "hod_aids"
        password = "password123"
        
        print(f"Attempting login with: {username} / {password}")
        
        # Check if user exists first
        user = db.query(User).filter(User.username == username).first()
        if not user:
            print("[X] User 'faculty1' NOT FOUND in database!")
            return
            
        print(f"User found: {user.username}, Role: {user.role}")
        print(f"Stored Password (Hash/Plain): {user.password}")
        
        # Attempt Authentication
        auth_user = authenticate_user(db, username, password)
        
        if auth_user:
            print("[OK] Login SUCCESSFUL!")
            print(f"Authenticated as: {auth_user.full_name}")
        else:
            print("[X] Login FAILED (Incorrect Password)")
            
    except Exception as e:
        print(f"Error during login test: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    test_faculty_login()
