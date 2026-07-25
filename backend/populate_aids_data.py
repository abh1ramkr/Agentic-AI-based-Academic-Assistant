"""
Populate database with AI & Data Science department data
- Multiple faculty members with HOD
- AI & DS subjects across all semesters
- Faculty-subject mapping
"""

import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from models.database import (
    SessionLocal, User, StudentProfile, FacultyProfile, 
    Subject, Attendance, ExamResult, Base, engine
)
from sqlalchemy import Column, Integer, String, ForeignKey, Table
from sqlalchemy.ext.declarative import declarative_base

# First, let's add a faculty-subject mapping table
Base.metadata.reflect(bind=engine)

# Create session
db = SessionLocal()

try:
    # Clear existing data for fresh start
    print("Clearing existing data...")
    db.query(Attendance).delete()
    db.query(ExamResult).delete()
    db.query(Subject).delete()
    db.query(StudentProfile).delete()
    db.query(FacultyProfile).delete()
    db.query(User).delete()
    db.commit()
    
    print("\n" + "="*60)
    print("POPULATING AI & DATA SCIENCE DEPARTMENT DATABASE")
    print("="*60)
    
    # ========== FACULTY MEMBERS ==========
    print("\n1. Adding Faculty Members...")
    
    faculty_data = [
        # HOD
        {
            "username": "hod_aids",
            "password": "password123",
            "role": "faculty",
            "full_name": "Dr. Rajesh Kumar",
            "email": "rajesh.kumar@college.edu",
            "faculty_id": "F001",
            "designation": "HOD & Professor",
            "subjects": ["AIML501", "AIML601"]  # Teaching subjects
        },
        # Faculty members
        {
            "username": "faculty_ml",
            "password": "password123",
            "role": "faculty",
            "full_name": "Dr. Priya Sharma",
            "email": "priya.sharma@college.edu",
            "faculty_id": "F002",
            "designation": "Associate Professor",
            "subjects": ["AIML502", "AIML602"]
        },
        {
            "username": "faculty_ds",
            "password": "password123",
            "role": "faculty",
            "full_name": "Prof. Amit Verma",
            "email": "amit.verma@college.edu",
            "faculty_id": "F003",
            "designation": "Assistant Professor",
            "subjects": ["AIML503", "AIML603"]
        },
        {
            "username": "faculty_python",
            "password": "password123",
            "role": "faculty",
            "full_name": "Dr. Sneha Patel",
            "email": "sneha.patel@college.edu",
            "faculty_id": "F004",
            "designation": "Associate Professor",
            "subjects": ["AIML301", "AIML401"]
        },
        {
            "username": "faculty_web",
            "password": "password123",
            "role": "faculty",
            "full_name": "Prof. Vikram Singh",
            "email": "vikram.singh@college.edu",
            "faculty_id": "F005",
            "designation": "Assistant Professor",
            "subjects": ["AIML504", "AIML302"]
        },
        {
            "username": "faculty_dl",
            "password": "password123",
            "role": "faculty",
            "full_name": "Dr. Ananya Reddy",
            "email": "ananya.reddy@college.edu",
            "faculty_id": "F006",
            "designation": "Professor",
            "subjects": ["AIML604", "AIML701"]
        },
    ]
    
    faculty_mapping = {}  # Store faculty_id -> subjects mapping
    
    for fac in faculty_data:
        subjects = fac.pop("subjects")  # Remove subjects from dict
        faculty_id = fac["faculty_id"]
        designation = fac["designation"]
        
        # Create user
        user = User(**{k: v for k, v in fac.items() if k not in ["faculty_id", "designation"]})
        db.add(user)
        db.flush()
        
        # Create faculty profile
        profile = FacultyProfile(
            user_id=user.id,
            faculty_id=faculty_id,
            department="Artificial Intelligence & Data Science",
            designation=designation
        )
        db.add(profile)
        
        # Store mapping
        faculty_mapping[faculty_id] = subjects
        
        print(f"   ✓ Added: {fac['full_name']} ({designation})")
    
    db.commit()
    
    # ========== SUBJECTS ==========
    print("\n2. Adding AI & DS Subjects...")
    
    subjects_data = [
        # Semester 3
        {"code": "AIML301", "name": "Programming in C", "sem": 3, "credits": 4},
        {"code": "AIML302", "name": "Web Technologies", "sem": 3, "credits": 3},
        {"code": "AIML303", "name": "Discrete Mathematics", "sem": 3, "credits": 4},
        
        # Semester 4
        {"code": "AIML401", "name": "Python Programming", "sem": 4, "credits": 4},
        {"code": "AIML402", "name": "Data Structures", "sem": 4, "credits": 4},
        {"code": "AIML403", "name": "Database Management Systems", "sem": 4, "credits": 4},
        
        # Semester 5
        {"code": "AIML501", "name": "Machine Learning", "sem": 5, "credits": 4},
        {"code": "AIML502", "name": "Artificial Intelligence", "sem": 5, "credits": 4},
        {"code": "AIML503", "name": "Data Analytics", "sem": 5, "credits": 3},
        {"code": "AIML504", "name": "Web Development", "sem": 5, "credits": 3},
        
        # Semester 6
        {"code": "AIML601", "name": "Deep Learning", "sem": 6, "credits": 4},
        {"code": "AIML602", "name": "Natural Language Processing", "sem": 6, "credits": 4},
        {"code": "AIML603", "name": "Big Data Analytics", "sem": 6, "credits": 4},
        {"code": "AIML604", "name": "Computer Vision", "sem": 6, "credits": 3},
        
        # Semester 7
        {"code": "AIML701", "name": "Advanced Deep Learning", "sem": 7, "credits": 4},
        {"code": "AIML702", "name": "AI Ethics", "sem": 7, "credits": 3},
    ]
    
    for subj in subjects_data:
        subject = Subject(
            subject_code=subj["code"],
            subject_name=subj["name"],
            department="Artificial Intelligence & Data Science",
            semester=subj["sem"],
            credits=subj["credits"]
        )
        db.add(subject)
        print(f"   ✓ Sem {subj['sem']}: {subj['name']} ({subj['code']})")
    
    db.commit()
    
    # ========== STUDENTS ==========
    print("\n3. Adding Students...")
    
    students_data = [
        {
            "username": "student1",
            "password": "password123",
            "role": "student",
            "full_name": "Rahul Kumar",
            "email": "rahul@college.edu",
            "student_id": "AIML001",
            "semester": 5,
            "year": 2024
        },
        {
            "username": "student2",
            "password": "password123",
            "role": "student",
            "full_name": "Priya Menon",
            "email": "priya@college.edu",
            "student_id": "AIML002",
            "semester": 5,
            "year": 2024
        },
        {
            "username": "student3",
            "password": "password123",
            "role": "student",
            "full_name": "Arjun Nair",
            "email": "arjun@college.edu",
            "student_id": "AIML003",
            "semester": 6,
            "year": 2023
        },
    ]
    
    for stud in students_data:
        student_id = stud.pop("student_id")
        semester = stud.pop("semester")
        year = stud.pop("year")
        
        user = User(**stud)
        db.add(user)
        db.flush()
        
        profile = StudentProfile(
            user_id=user.id,
            student_id=student_id,
            department="Artificial Intelligence & Data Science",
            semester=semester,
            year=year
        )
        db.add(profile)
        print(f"   ✓ {stud['full_name']} ({student_id}) - Semester {semester}")
    
    db.commit()
    
    # ========== ATTENDANCE & EXAM RESULTS ==========
    print("\n4. Adding Attendance & Exam Results for Semester 5 students...")
    
    # For student AIML001 (Semester 5)
    sem5_subjects = ["AIML501", "AIML502", "AIML503", "AIML504"]
    attendance_data = [
        {"student": "AIML001", "subject": "AIML501", "total": 45, "attended": 42},
        {"student": "AIML001", "subject": "AIML502", "total": 40, "attended": 38},
        {"student": "AIML001", "subject": "AIML503", "total": 35, "attended": 33},
        {"student": "AIML001", "subject": "AIML504", "total": 30, "attended": 28},
        
        {"student": "AIML002", "subject": "AIML501", "total": 45, "attended": 40},
        {"student": "AIML002", "subject": "AIML502", "total": 40, "attended": 35},
        {"student": "AIML002", "subject": "AIML503", "total": 35, "attended": 32},
        {"student": "AIML002", "subject": "AIML504", "total": 30, "attended": 27},
    ]
    
    for att in attendance_data:
        percentage = (att["attended"] / att["total"]) * 100
        attendance = Attendance(
            student_id=att["student"],
            subject_code=att["subject"],
            total_classes=att["total"],
            attended_classes=att["attended"],
            percentage=round(percentage, 2)
        )
        db.add(attendance)
    
    # Exam results
    exam_data = [
        {"student": "AIML001", "subject": "AIML501", "marks": 88, "total": 100, "grade": "A+"},
        {"student": "AIML001", "subject": "AIML502", "marks": 82, "total": 100, "grade": "A"},
        {"student": "AIML001", "subject": "AIML503", "marks": 90, "total": 100, "grade": "A+"},
        {"student": "AIML001", "subject": "AIML504", "marks": 85, "total": 100, "grade": "A"},
        
        {"student": "AIML002", "subject": "AIML501", "marks": 75, "total": 100, "grade": "B+"},
        {"student": "AIML002", "subject": "AIML502", "marks": 78, "total": 100, "grade": "B+"},
        {"student": "AIML002", "subject": "AIML503", "marks": 82, "total": 100, "grade": "A"},
        {"student": "AIML002", "subject": "AIML504", "marks": 80, "total": 100, "grade": "A"},
    ]
    
    for exam in exam_data:
        result = ExamResult(
            student_id=exam["student"],
            subject_code=exam["subject"],
            exam_type="midterm",
            marks_obtained=float(exam["marks"]),
            total_marks=float(exam["total"]),
            grade=exam["grade"]
        )
        db.add(result)
    
    print("   ✓ Attendance and exam results added")
    
    db.commit()
    
    print("\n" + "="*60)
    print("DATABASE POPULATION COMPLETE!")
    print("="*60)
    
    # Print summary
    print("\n📊 SUMMARY:")
    print(f"   Faculty Members: {db.query(FacultyProfile).count()}")
    print(f"   Students: {db.query(StudentProfile).count()}")
    print(f"   Subjects: {db.query(Subject).count()}")
    print(f"   Attendance Records: {db.query(Attendance).count()}")
    print(f"   Exam Results: {db.query(ExamResult).count()}")
    
    print("\n🎓 DEPARTMENT: Artificial Intelligence & Data Science")
    print("\n👨‍🏫 Faculty-Subject Mapping:")
    for fac_id, subjects in faculty_mapping.items():
        fac_profile = db.query(FacultyProfile).filter_by(faculty_id=fac_id).first()
        user = db.query(User).filter_by(id=fac_profile.user_id).first()
        print(f"   {user.full_name} ({fac_profile.designation}):")
        for subj_code in subjects:
            subj = db.query(Subject).filter_by(subject_code=subj_code).first()
            if subj:
                print(f"      - {subj.subject_name} ({subj_code})")
    
    print("\n✅ Database is ready for chat queries!")
    print("   Try asking: 'Who teaches Machine Learning?'")
    print("   Or: 'Who is the HOD of AI department?'")
    print("   Or: 'What subjects are there in semester 5?'")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
    db.rollback()
finally:
    db.close()
