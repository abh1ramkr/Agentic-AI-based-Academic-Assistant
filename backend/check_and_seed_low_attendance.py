from sqlalchemy.orm import Session
from models.database import SessionLocal, StudentProfile, Attendance, User, Subject
import random

def seed_low_attendance():
    db = SessionLocal()
    try:
        students = db.query(StudentProfile).all()
        if not students:
            print("No students found!")
            return

        print("Current Attendance Stats:")
        low_attendance_found = False
        
        for student in students:
            user = db.query(User).filter(User.id == student.user_id).first()
            records = db.query(Attendance).filter(Attendance.student_id == student.student_id).all()
            
            if not records:
                print(f"- {user.full_name}: No attendance records")
                continue
                
            total = sum(r.total_classes for r in records)
            attended = sum(r.attended_classes for r in records)
            pct = (attended / total * 100) if total > 0 else 0
            
            print(f"- {user.full_name}: {pct:.1f}% ({attended}/{total})")
            
            if pct < 75:
                low_attendance_found = True
                print(f"  -> Found existing low attendance case!")

        if not low_attendance_found:
            print("\nNo low attendance found. Creating one for testing...")
            target_student = students[0]
            user = db.query(User).filter(User.id == target_student.user_id).first()
            
            # Find a subject
            subject = db.query(Subject).filter(Subject.semester == target_student.semester).first()
            if not subject:
                subject_code = "CS101" # Fallback
            else:
                subject_code = subject.subject_code

            # Create/Update low attendance record
            att = db.query(Attendance).filter(Attendance.student_id == target_student.student_id, Attendance.subject_code == subject_code).first()
            if not att:
                att = Attendance(
                    student_id=target_student.student_id,
                    subject_code=subject_code,
                    total_classes=50,
                    attended_classes=20, # 40%
                    percentage=40.0
                )
                db.add(att)
            else:
                att.total_classes = 50
                att.attended_classes = 20
                att.percentage = 40.0
            
            db.commit()
            print(f"Updated {user.full_name} to have 40% attendance in {subject_code}.")
            
    finally:
        db.close()

if __name__ == "__main__":
    seed_low_attendance()
