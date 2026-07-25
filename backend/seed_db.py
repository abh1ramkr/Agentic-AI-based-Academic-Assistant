"""
Database initialization script with sample data.
Run this script to populate the database with test data.
"""

from models.database import SessionLocal, init_db
from models.database import User, StudentProfile, FacultyProfile, Subject, Attendance, ExamResult
from datetime import datetime

def seed_database():
    """Populate database with sample data"""
    
    # Initialize database tables
    init_db()
    
    db = SessionLocal()
    
    try:
        # Check if data already exists
        existing_users = db.query(User).count()
        if existing_users > 0:
            print("Database already contains data. Skipping seed.")
            return
        
        print("Seeding database with sample data...")
        
        # Create sample students
        student1 = User(
            username="student1",
            password="password123",  # In production, hash this!
            role="student",
            full_name="Rahul Kumar",
            email="rahul@college.edu"
        )
        student2 = User(
            username="student2",
            password="password123",
            role="student",
            full_name="Priya Sharma",
            email="priya@college.edu"
        )
        
        # Create sample faculty
        faculty1 = User(
            username="faculty1",
            password="password123",
            role="faculty",
            full_name="Dr. Amit Patel",
            email="amit.patel@college.edu"
        )
        
        db.add_all([student1, student2, faculty1])
        db.commit()
        
        # Create student profiles
        student1_profile = StudentProfile(
            user_id=student1.id,
            student_id="S001",
            department="Computer Science",
            semester=5,
            year=2024
        )
        student2_profile = StudentProfile(
            user_id=student2.id,
            student_id="S002",
            department="Computer Science",
            semester=5,
            year=2024
        )
        
        # Create faculty profile
        faculty1_profile = FacultyProfile(
            user_id=faculty1.id,
            faculty_id="F001",
            department="Computer Science",
            designation="Associate Professor"
        )
        
        db.add_all([student1_profile, student2_profile, faculty1_profile])
        db.commit()
        
        # Create subjects
        subjects = [
            Subject(subject_code="CS501", subject_name="Data Structures", department="Computer Science", semester=5, credits=4),
            Subject(subject_code="CS502", subject_name="Database Management", department="Computer Science", semester=5, credits=4),
            Subject(subject_code="CS503", subject_name="Web Development", department="Computer Science", semester=5, credits=3),
            Subject(subject_code="CS504", subject_name="Operating Systems", department="Computer Science", semester=5, credits=4),
        ]
        db.add_all(subjects)
        db.commit()
        
        # Create attendance records for student1
        attendance_records = [
            Attendance(student_id="S001", subject_code="CS501", total_classes=40, attended_classes=38, percentage=95.0),
            Attendance(student_id="S001", subject_code="CS502", total_classes=35, attended_classes=30, percentage=85.7),
            Attendance(student_id="S001", subject_code="CS503", total_classes=30, attended_classes=28, percentage=93.3),
            Attendance(student_id="S001", subject_code="CS504", total_classes=40, attended_classes=35, percentage=87.5),
        ]
        db.add_all(attendance_records)
        db.commit()
        
        # Create exam results for student1
        exam_results = [
            ExamResult(student_id="S001", subject_code="CS501", exam_type="midterm", marks_obtained=85, total_marks=100, grade="A"),
            ExamResult(student_id="S001", subject_code="CS502", exam_type="midterm", marks_obtained=78, total_marks=100, grade="B+"),
            ExamResult(student_id="S001", subject_code="CS503", exam_type="midterm", marks_obtained=92, total_marks=100, grade="A+"),
            ExamResult(student_id="S001", subject_code="CS504", exam_type="midterm", marks_obtained=80, total_marks=100, grade="A"),
        ]
        db.add_all(exam_results)
        db.commit()
        
        # Create attendance records for student2
        attendance_records2 = [
            Attendance(student_id="S002", subject_code="CS501", total_classes=40, attended_classes=35, percentage=87.5),
            Attendance(student_id="S002", subject_code="CS502", total_classes=35, attended_classes=32, percentage=91.4),
        ]
        db.add_all(attendance_records2)
        db.commit()
        
        print("Database seeded successfully!")
        print("\nSample login credentials:")
        print("Student: username='student1', password='password123'")
        print("Student: username='student2', password='password123'")
        print("Faculty: username='faculty1', password='password123'")
        
    except Exception as e:
        print(f"Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
