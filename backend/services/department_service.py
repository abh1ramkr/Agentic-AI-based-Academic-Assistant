"""
Service for handling department-related queries
- Faculty information
- Subject information
- Faculty-subject mappings
- HOD information
"""

from sqlalchemy.orm import Session
from models.database import (
    User, FacultyProfile, Subject, FacultySubjectMapping
)

def get_faculty_by_subject(db: Session, subject_name: str):
    """Find which faculty teaches a given subject"""
    # Try to find subject by name (case-insensitive, partial match)
    subject = db.query(Subject).filter(
        Subject.subject_name.ilike(f"%{subject_name}%")
    ).first()
    
    if not subject:
        return {"message": f"Subject '{subject_name}' not found."}
    
    # Find faculty teaching this subject
    mapping = db.query(FacultySubjectMapping).filter(
        FacultySubjectMapping.subject_code == subject.subject_code
    ).first()
    
    if not mapping:
        return {"message": f"No faculty assigned to {subject.subject_name} yet."}
    
    # Get faculty details
    faculty_profile = db.query(FacultyProfile).filter(
        FacultyProfile.faculty_id == mapping.faculty_id
    ).first()
    
    user = db.query(User).filter(User.id == faculty_profile.user_id).first()
    
    return {
        "subject_name": subject.subject_name,
        "subject_code": subject.subject_code,
        "faculty_name": user.full_name,
        "designation": faculty_profile.designation,
        "email": user.email
    }

def get_subjects_by_semester(db: Session, semester: int):
    """Get all subjects for a given semester"""
    subjects = db.query(Subject).filter(
        Subject.semester == semester,
        Subject.department == "Artificial Intelligence & Data Science"
    ).all()
    
    if not subjects:
        return {"message": f"No subjects found for semester {semester}."}
    
    result = {
        "semester": semester,
        "department": "Artificial Intelligence & Data Science",
        "subjects": []
    }
    
    for subject in subjects:
        # Find faculty for this subject
        mapping = db.query(FacultySubjectMapping).filter(
            FacultySubjectMapping.subject_code == subject.subject_code
        ).first()
        
        faculty_name = "Not assigned"
        if mapping:
            faculty_profile = db.query(FacultyProfile).filter(
                FacultyProfile.faculty_id == mapping.faculty_id
            ).first()
            if faculty_profile:
                user = db.query(User).filter(User.id == faculty_profile.user_id).first()
                faculty_name = user.full_name
        
        result["subjects"].append({
            "code": subject.subject_code,
            "name": subject.subject_name,
            "credits": subject.credits,
            "faculty": faculty_name
        })
    
    return result

def get_hod_info(db: Session):
    """Get HOD information for the department"""
    hod = db.query(FacultyProfile).filter(
        FacultyProfile.designation.ilike("%HOD%"),
        FacultyProfile.department == "Artificial Intelligence & Data Science"
    ).first()
    
    if not hod:
        return {"message": "HOD information not available."}
    
    user = db.query(User).filter(User.id == hod.user_id).first()
    
    # Get subjects taught by HOD
    mappings = db.query(FacultySubjectMapping).filter(
        FacultySubjectMapping.faculty_id == hod.faculty_id
    ).all()
    
    subjects = []
    for mapping in mappings:
        subject = db.query(Subject).filter(
            Subject.subject_code == mapping.subject_code
        ).first()
        if subject:
            subjects.append(subject.subject_name)
    
    return {
        "name": user.full_name,
        "designation": hod.designation,
        "department": hod.department,
        "email": user.email,
        "subjects_teaching": subjects
    }

def get_all_faculty(db: Session):
    """Get list of all faculty in the department"""
    faculty_profiles = db.query(FacultyProfile).filter(
        FacultyProfile.department == "Artificial Intelligence & Data Science"
    ).all()
    
    result = {
        "department": "Artificial Intelligence & Data Science",
        "faculty_count": len(faculty_profiles),
        "faculty_list": []
    }
    
    for profile in faculty_profiles:
        user = db.query(User).filter(User.id == profile.user_id).first()
        
        # Get subjects taught
        mappings = db.query(FacultySubjectMapping).filter(
            FacultySubjectMapping.faculty_id == profile.faculty_id
        ).all()
        
        subjects = []
        for mapping in mappings:
            subject = db.query(Subject).filter(
                Subject.subject_code == mapping.subject_code
            ).first()
            if subject:
                subjects.append(subject.subject_name)
        
        result["faculty_list"].append({
            "name": user.full_name,
            "designation": profile.designation,
            "email": user.email,
            "subjects": subjects
        })
    
    return result

def search_faculty(db: Session, faculty_name: str):
    """Search for faculty by name"""
    # Search in User table for faculty role
    users = db.query(User).filter(
        User.role == "faculty",
        User.full_name.ilike(f"%{faculty_name}%")
    ).all()
    
    if not users:
        return {"message": f"No faculty found with name '{faculty_name}'."}
    
    results = []
    for user in users:
        profile = db.query(FacultyProfile).filter(
            FacultyProfile.user_id == user.id
        ).first()
        
        if profile:
            # Get subjects
            mappings = db.query(FacultySubjectMapping).filter(
                FacultySubjectMapping.faculty_id == profile.faculty_id
            ).all()
            
            subjects = []
            for mapping in mappings:
                subject = db.query(Subject).filter(
                    Subject.subject_code == mapping.subject_code
                ).first()
                if subject:
                    subjects.append(subject.subject_name)
            
            results.append({
                "name": user.full_name,
                "designation": profile.designation,
                "department": profile.department,
                "email": user.email,
                "subjects": subjects
            })
    
    return {"faculty_found": len(results), "faculty": results}
