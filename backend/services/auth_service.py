from sqlalchemy.orm import Session
from models.database import User, StudentProfile, FacultyProfile

def authenticate_user(db: Session, username: str, password: str):
    """Authenticate user and return user object"""
    user = db.query(User).filter(User.username == username).first()
    
    if not user or user.password != password:
        return None
    
    return user

def get_user_profile(db: Session, user_id: int, role: str):
    """Get user profile based on role"""
    if role == "student":
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    elif role == "faculty":
        profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == user_id).first()
    else:
        return None
    
    return profile
