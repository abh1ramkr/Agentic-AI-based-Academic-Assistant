from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Dict, Any, List, Optional
from models.database import Attendance, ExamResult, StudentProfile, Subject, User

def get_attendance(db: Session, student_id: str):
    """Get attendance summary for a student"""
    # Get student profile for semester info and name
    profile = db.query(StudentProfile).filter(StudentProfile.student_id == student_id).first()
    if not profile:
        return {"message": "Student profile not found."}
        
    user = db.query(User).filter(User.id == profile.user_id).first()
    student_name = user.full_name if user else "Student"

    # Filter attendance for current semester subjects only
    attendance_records = (
        db.query(Attendance)
        .join(Subject, Attendance.subject_code == Subject.subject_code)
        .filter(
            Attendance.student_id == student_id,
            Subject.semester == profile.semester
        )
        .all()
    )
    
    if not attendance_records:
        return {"message": f"No attendance records found for Semester {profile.semester}."}
    
    # Calculate overall attendance
    total_classes = sum(record.total_classes for record in attendance_records)
    attended_classes = sum(record.attended_classes for record in attendance_records)
    overall_percentage = (attended_classes / total_classes * 100) if total_classes > 0 else 0
    
    
    result: Dict[str, Any] = {
        "student_name": student_name,
        "semester": profile.semester,
        "overall_percentage": overall_percentage,
        "total_classes": total_classes,
        "attended_classes": attended_classes,
        "subjects": []
    }
    
    for record in attendance_records:
        subject = db.query(Subject).filter(Subject.subject_code == record.subject_code).first()
        subject_name = subject.subject_name if subject else record.subject_code
        
        # Calculate classes needed for 75%
        classes_needed = 0
        if record.percentage < 75:
            # Formula: (attended + x) / (total + x) >= 0.75
            import math
            classes_needed = math.ceil((0.75 * record.total_classes - record.attended_classes) / 0.25)
            classes_needed = max(0, classes_needed)
            
        result["subjects"].append({
            "code": record.subject_code,
            "name": subject_name,
            "percentage": record.percentage,
            "attended": record.attended_classes,
            "total": record.total_classes,
            "classes_needed_for_75": classes_needed
        })
    
    return result

def analyze_performance(db: Session, student_id: str):
    """Analyze academic performance for a student"""
    exam_results = db.query(ExamResult).filter(ExamResult.student_id == student_id).all()
    
    if not exam_results:
        return {"message": "No exam results found."}
    
    # Calculate overall average
    total_marks = sum(result.marks_obtained for result in exam_results)
    total_possible = sum(result.total_marks for result in exam_results)
    overall_percentage = (total_marks / total_possible * 100) if total_possible > 0 else 0
    
    result: Dict[str, Any] = {
        "overall_percentage": overall_percentage,
        "total_marks": total_marks,
        "total_possible": total_possible,
        "subjects": []
    }
    
    # Group by subject
    subject_results = {}
    for res in exam_results:
        if res.subject_code not in subject_results:
            subject_results[res.subject_code] = []
        subject_results[res.subject_code].append(res)
    
    for subject_code, results in subject_results.items():
        subject = db.query(Subject).filter(Subject.subject_code == subject_code).first()
        subject_name = subject.subject_name if subject else subject_code
        
        subject_total = sum(r.marks_obtained for r in results)
        subject_possible = sum(r.total_marks for r in results)
        subject_percentage = (subject_total / subject_possible * 100) if subject_possible > 0 else 0
        
        # Taking the grade from the first result as a simplification, 
        # ideally should calculate overall subject grade
        grade = results[0].grade if results else "N/A"
        
        result["subjects"].append({
            "code": subject_code,
            "name": subject_name,
            "percentage": subject_percentage,
            "obtained": subject_total,
            "total": subject_possible,
            "grade": grade
        })
    
    return result

def get_student_info(db: Session, student_id: str):
    """Get basic student information"""
    profile = db.query(StudentProfile).filter(StudentProfile.student_id == student_id).first()
    
    if not profile:
        return {"message": "Student profile not found."}
    
    user = db.query(User).filter(User.id == profile.user_id).first()
    
    return {
        "name": user.full_name,
        "student_id": profile.student_id,
        "department": profile.department,
        "semester": profile.semester,
        "year": profile.year,
        "email": user.email
    }

def search_students(db: Session, query: str):
    """Search for students by name or ID"""
    if not query:
        return []
        
    query = query.strip()
    
    # Try exact match for Student ID (case-insensitive)
    by_id = db.query(StudentProfile).filter(func.lower(StudentProfile.student_id) == query.lower()).first()
    if by_id:
        user = db.query(User).filter(User.id == by_id.user_id).first()
        return [{
            "student_id": by_id.student_id,
            "name": user.full_name,
            "department": by_id.department,
            "semester": by_id.semester
        }]
    
    # Try partial match for Name
    # We join with User to search by name
    results = (
        db.query(StudentProfile)
        .join(User, StudentProfile.user_id == User.id)
        .filter(User.full_name.ilike(f"%{query}%"))
        .all()
    )
    
    matches = []
    for profile in results:
        user = db.query(User).filter(User.id == profile.user_id).first()
        matches.append({
            "student_id": profile.student_id,
            "user_id": profile.user_id,
            "name": user.full_name,
            "department": profile.department,
            "semester": profile.semester
        })
        
    return matches
