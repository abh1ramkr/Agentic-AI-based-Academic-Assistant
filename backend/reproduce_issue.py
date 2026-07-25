from sqlalchemy.orm import Session
from models.database import SessionLocal, User, StudentProfile
from agents.agent_executor import handle_attendance_update

def reproduce():
    db = SessionLocal()
    try:
        print("--- Testing Query: 'make the attendance of rahul 30%' (Failed before) ---")
        response = handle_attendance_update(db, "make the attendance of rahul 30%")
        print(f"Response 1:\n{response}\n")
        
        print("--- Testing Query: 'update attendance for Rahul CS101 30%' (Should success) ---")
        response = handle_attendance_update(db, "update attendance for Rahul CS101 30%")
        print(f"Response 2:\n{response}")
        
    finally:
        db.close()

if __name__ == "__main__":
    reproduce()
