import sys
import os

# Add backend directory to path
sys.path.append(os.path.abspath("d:/agentic-ai-academic-assistant/backend"))

from utils.email_utils import send_email
from services.student_service import get_attendance
from models.database import SessionLocal, StudentProfile

def test_email_utility():
    print("\n--- Testing Email Utility ---")
    print("If SMTP is not configured, this should log to console.")
    send_email("test@example.com", "Test Subject", "<h1>Test Body</h1>")

def test_attendance_logic():
    print("\n--- Testing Attendance Logic for Alerts ---")
    db = SessionLocal()
    try:
        students = db.query(StudentProfile).all()
        print(f"Found {len(students)} students.")
        
        low_attendance_count = 0
        for student in students:
            attendance = get_attendance(db, student.student_id)
            if isinstance(attendance, dict) and "overall_percentage" in attendance:
                pct = attendance["overall_percentage"]
                print(f"Student {student.student_id}: {pct:.1f}%")
                if pct < 75:
                    low_attendance_count += 1
        
        print(f"Students with < 75% attendance: {low_attendance_count}")
        
    finally:
        db.close()

if __name__ == "__main__":
    test_email_utility()
    test_attendance_logic()
