"""Service contracts against synthetic records only."""
import unittest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from models.database import Base, StudentProfile, Attendance, Subject, ExamResult
from services.student_service import get_attendance, analyze_performance


class AcademicServices(unittest.TestCase):
    def test_individual_results(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add_all([
                StudentProfile(student_id="S1", semester=1),
                Subject(subject_code="CS101", semester=1),
                Attendance(student_id="S1", subject_code="CS101", total_classes=10,
                           attended_classes=7, percentage=70),
                ExamResult(student_id="S1", subject_code="CS101", marks_obtained=40, total_marks=50),
            ])
            db.flush()
            self.assertEqual(get_attendance(db, "S1")["subjects"][0]["classes_needed_for_75"], 2)
            self.assertEqual(analyze_performance(db, "S1")["overall_percentage"], 80)
            self.assertNotIn("subjects", get_attendance(db, "S2"))
