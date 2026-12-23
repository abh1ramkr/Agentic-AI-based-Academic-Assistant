"""Build an isolated 14-account UI demo. Never open an existing file."""
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from models.database import (Base, User, StudentProfile, FacultyProfile, Attendance,
                             Subject, FacultySubjectMapping, ExamResult)


STUDENTS = ("Amal Nair", "Ananya Menon", "Nikhil Varghese", "Priya Nair",
            "Arjun Krishnan", "Sneha Mathew", "Rahul Nambiar", "Kavya Pillai",
            "Vishnu Das", "Anjali Thomas", "Akhil Raj", "Devika Mohan")
FACULTY = ("Rajesh Nair", "Meera Menon")
COURSES = ("Machine Learning", "Deep Learning", "Data Science", "Python Programming")


def populate(db):
    """Seed a fresh demo only. Each department has one faculty and six students."""
    for group, department in enumerate(("Artificial Intelligence", "Data Science")):
        faculty = FACULTY[group]
        fid = f"F{group+1}"
        db.add(User(id=13+group, username=faculty.split()[0], full_name=faculty,
                    role="faculty", password="demo"))
        db.add(FacultyProfile(user_id=13+group, faculty_id=fid, department=department,
                              designation="Professor"))
        codes = []
        for j in range(group*2, group*2+2):
            code = f"AIML{501+j}"
            codes.append(code)
            db.add(Subject(subject_code=code, subject_name=COURSES[j], semester=5,
                           credits=4, department=department))
            db.add(FacultySubjectMapping(faculty_id=fid, subject_code=code))
        for i in range(group*6+1, group*6+7):
            name = STUDENTS[i-1]
            sid = f"S{i}"
            db.add(User(id=i, username=name.split()[0], full_name=name,
                        role="student", password="demo"))
            db.add(StudentProfile(user_id=i, student_id=sid, semester=5, year=3,
                                  department=department))
            for j,code in enumerate(codes):
                count = 7 if i <= 2 else 6+(i+j)%5
                db.add(Attendance(student_id=sid, subject_code=code, total_classes=10,
                                  attended_classes=count, percentage=count*10))
                if i != 2:
                    score = 40 if i==1 else 30+(i+j)%20
                    db.add(ExamResult(student_id=sid, subject_code=code, exam_type="Series 1",
                                      marks_obtained=score, total_marks=50,
                                      grade="A" if score>=40 else "B"))
    db.commit()


if __name__ == "__main__":
    target = Path("academic-demo.db")
    target.touch(exist_ok=False)
    engine = create_engine("sqlite:///academic-demo.db")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        populate(db)
