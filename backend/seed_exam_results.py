from models.database import SessionLocal, Subject, ExamResult, StudentProfile
from sqlalchemy import text

def seed_exam_results():
    db = SessionLocal()
    try:
        print("Seeding AI & DS Exam Results...")
        
        # 1. Clear existing exam results and subjects to avoid duplicates/conflicts
        # (Be careful in production, but okay for dev)
        db.execute(text("DELETE FROM exam_results"))
        db.execute(text("DELETE FROM subjects"))
        db.commit()

        # 2. Add AI & DS Subjects
        subjects = [
            Subject(subject_code="AI101", subject_name="Artificial Intelligence", department="AI & DS", semester=1, credits=4),
            Subject(subject_code="DS101", subject_name="Data Science Fundamentals", department="AI & DS", semester=1, credits=4),
            Subject(subject_code="PY101", subject_name="Python Programming", department="AI & DS", semester=1, credits=3),
            Subject(subject_code="MA101", subject_name="Linear Algebra", department="AI & DS", semester=1, credits=4),
            
            # Semester 2
            Subject(subject_code="ML201", subject_name="Machine Learning", department="AI & DS", semester=2, credits=4),
            Subject(subject_code="DS201", subject_name="Data Structures & Algorithms", department="AI & DS", semester=2, credits=4),
        ]
        db.add_all(subjects)
        db.commit()

        # 3. Get Student Profile (Assuming S001 exists from previous seed)
        student = db.query(StudentProfile).filter(StudentProfile.student_id == "S001").first()
        if not student:
            print("Student S001 not found. Please run main seed_db.py first.")
            return

        # 4. Add Exam Results for Sem 1
        results = [
            # Series 1 (Internal) - Sem 1
            ExamResult(student_id="S001", subject_code="AI101", exam_type="Series 1", marks_obtained=42, total_marks=50, grade="A"),
            ExamResult(student_id="S001", subject_code="DS101", exam_type="Series 1", marks_obtained=45, total_marks=50, grade="A+"),
            ExamResult(student_id="S001", subject_code="PY101", exam_type="Series 1", marks_obtained=38, total_marks=50, grade="B+"),
            
            # Series 2 (Internal) - Sem 1
            ExamResult(student_id="S001", subject_code="AI101", exam_type="Series 2", marks_obtained=40, total_marks=50, grade="A-"),
            ExamResult(student_id="S001", subject_code="DS101", exam_type="Series 2", marks_obtained=48, total_marks=50, grade="O"),
            ExamResult(student_id="S001", subject_code="PY101", exam_type="Series 2", marks_obtained=42, total_marks=50, grade="A"),
            
            # Semester Exam (Final) - Sem 1
            ExamResult(student_id="S001", subject_code="AI101", exam_type="Semester", marks_obtained=85, total_marks=100, grade="A"),
            ExamResult(student_id="S001", subject_code="DS101", exam_type="Semester", marks_obtained=92, total_marks=100, grade="O"),
            ExamResult(student_id="S001", subject_code="PY101", exam_type="Semester", marks_obtained=78, total_marks=100, grade="B+"),
            ExamResult(student_id="S001", subject_code="MA101", exam_type="Semester", marks_obtained=88, total_marks=100, grade="A+"),
        ]
        
        db.add_all(results)
        db.commit()
        print("Success! AI & DS subjects and results added.")
        
    except Exception as e:
        print(f"Error seeding results: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_exam_results()
