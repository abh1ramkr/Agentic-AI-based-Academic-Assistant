import sys
import os

# Add backend directory to path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from models.database import SessionLocal, User, FacultyProfile
from agents.agent_executor import handle_query

def run_cli():
    print("🎓 Academic Agent CLI (Faculty Mode)")
    print("-----------------------------------")
    print("You can now ask questions or give commands.")
    print("Try: 'Update attendance for AIML001 CS501 45/50'")
    print("Type 'exit' to quit.\n")

    db = SessionLocal()
    
    # Simulate logged-in faculty
    # We'll pick the first faculty found in DB or default to a mock
    faculty_user = db.query(User).filter(User.role == "faculty").first()
    if not faculty_user:
        print("❌ No faculty user found in DB. Please run seed_db.py first.")
        return

    faculty_profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == faculty_user.id).first()
    if not faculty_profile:
        print("❌ No faculty profile found.")
        return

    user_id = faculty_user.id
    profile_id = faculty_profile.faculty_id
    role = "faculty"
    
    print(f"Logged in as: {faculty_user.full_name} ({role})")

    try:
        while True:
            query = input("\nQuery: ").strip()
            if query.lower() in ['exit', 'quit']:
                break
            
            if not query:
                continue
                
            response = handle_query(db, user_id, query, role, profile_id)
            print(f"Agent: {response}")
            
    except KeyboardInterrupt:
        print("\nExiting...")
    finally:
        db.close()

if __name__ == "__main__":
    run_cli()
