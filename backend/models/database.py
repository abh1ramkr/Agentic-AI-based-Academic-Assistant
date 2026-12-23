from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime

from config import settings

# Create database engine
engine = create_engine(settings.DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database Models
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password = Column(String)  # In production, this should be hashed
    role = Column(String)  # 'student' or 'faculty'
    full_name = Column(String)
    email = Column(String, unique=True)

class StudentProfile(Base):
    __tablename__ = "student_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    student_id = Column(String, unique=True, index=True)
    department = Column(String)
    semester = Column(Integer)
    year = Column(Integer)

class FacultyProfile(Base):
    __tablename__ = "faculty_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    faculty_id = Column(String, unique=True, index=True)
    department = Column(String)
    designation = Column(String)

class FacultySubjectMapping(Base):
    __tablename__ = "faculty_subject_mapping"
    
    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(String, ForeignKey("faculty_profiles.faculty_id"))
    subject_code = Column(String, ForeignKey("subjects.subject_code"))

class Subject(Base):
    __tablename__ = "subjects"
    
    id = Column(Integer, primary_key=True, index=True)
    subject_code = Column(String, unique=True, index=True)
    subject_name = Column(String)
    department = Column(String)
    semester = Column(Integer)
    credits = Column(Integer)

class Attendance(Base):
    __tablename__ = "attendance"
    
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, ForeignKey("student_profiles.student_id"))
    subject_code = Column(String, ForeignKey("subjects.subject_code"))
    total_classes = Column(Integer)
    attended_classes = Column(Integer)
    percentage = Column(Float)

class ExamResult(Base):
    __tablename__ = "exam_results"
    
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, ForeignKey("student_profiles.student_id"))
    subject_code = Column(String, ForeignKey("subjects.subject_code"))
    exam_type = Column(String)  # 'midterm', 'final', 'assignment'
    marks_obtained = Column(Float)
    total_marks = Column(Float)
    grade = Column(String)

class Certificate(Base):
    __tablename__ = "certificates"
    
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, ForeignKey("student_profiles.student_id"))
    certificate_type = Column(String)
    certificate_name = Column(String)
    issue_date = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending")  # 'pending', 'approved', 'issued'

class LeaveRequest(Base):
    __tablename__ = "leave_requests"
    
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, ForeignKey("student_profiles.student_id"))
    leave_type = Column(String)  # 'Leave Early', 'Sick Leave', 'On Duty', 'Other'
    reason = Column(String)
    date = Column(String)  # Date of leave (YYYY-MM-DD)
    status = Column(String, default="pending")  # 'pending', 'approved', 'rejected'
    created_at = Column(DateTime, default=datetime.utcnow)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    title = Column(String)
    message = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_read = Column(Integer, default=0)

class AIRecommendation(Base):
    __tablename__ = "ai_recommendations"
    
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, ForeignKey("student_profiles.student_id"))
    recommendation_type = Column(String)
    recommendation_text = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class AgentLog(Base):
    __tablename__ = "agent_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer)
    query = Column(String)
    intent = Column(String)
    response = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)

class ChatHistory(Base):
    __tablename__ = "chat_history"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    role = Column(String)  # 'user' or 'assistant'
    message = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow)
    action = Column(String, nullable=True)     # Store UI actions like 'open_mail'
    mailto_url = Column(String, nullable=True) # Store mailto link for reloading state

class Assignment(Base):
    __tablename__ = "assignments"
    
    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"))
    subject_code = Column(String, ForeignKey("subjects.subject_code"))
    title = Column(String)
    description = Column(String)
    file_path = Column(String)
    deadline = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

class Announcement(Base):
    __tablename__ = "announcements"
    
    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"))
    subject_code = Column(String, ForeignKey("subjects.subject_code"))
    message = Column(String)
    event_date = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

# Create all tables
class AIOperation(Base):
    """A receipt committed alongside the confirmed academic mutation."""
    __tablename__ = "ai_operations"
    operation_id = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    workflow_type = Column(String, nullable=False)
    payload_hash = Column(String, nullable=False)
    result_reference = Column(String, nullable=False)
    completed_at = Column(DateTime, default=datetime.utcnow, nullable=False)


def init_db():
    Base.metadata.create_all(bind=engine)

# Dependency to get database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
