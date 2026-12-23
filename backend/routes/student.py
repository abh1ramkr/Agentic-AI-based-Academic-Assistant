from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from models.database import User, get_db, ExamResult, StudentProfile, Subject
from utils.jwt_utils import verify_token
from typing import Optional

from pydantic import BaseModel
from services.email_service import EmailService
from datetime import date

router = APIRouter()

def get_current_user_id(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
        
    return payload.get("user_id")

class LeaveRequest(BaseModel):
    leave_type: str
    reason: str
    date: str  # YYYY-MM-DD

@router.post("/leave-request")
def submit_leave_request(
    request: LeaveRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    # Get student profile
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found")
        
    # Send email
    success = EmailService.send_leave_request_email(
        student_name=db.get(User, user_id).full_name,
        student_id=profile.student_id,
        leave_type=request.leave_type,
        reason=request.reason,
        date=request.date
    )
    
    if not success:
        # In a real app we might want to still save to DB but warn user, 
        # or fail if email is critical. For now we just log in the service.
        pass

    return {
        "message": "Leave request submitted successfully", 
        "details": {
            "student_id": profile.student_id,
            "type": request.leave_type,
            "status": "Pending Faculty Review"
        }
    }

@router.get("/")
def student_home():
    return {"message": "Student routes"}

@router.get("/results")
def get_exam_results(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    """
    Get all exam results for the student, grouped by semester.
    Structure:
    [
        {
            "semester": 1,
            "series1": [...],
            "series2": [...],
            "semester_exam": [...]
        }
    ]
    """
    # Get student profile
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    # Fetch all results
    results = db.query(ExamResult).filter(
        ExamResult.student_id == profile.student_id
    ).all()

    # Group by semester (using Subject's semester)
    grouped_data = {}
    
    for res in results:
        subject = db.query(Subject).filter(Subject.subject_code == res.subject_code).first()
        if not subject:
            continue
            
        sem = subject.semester
        if sem not in grouped_data:
            grouped_data[sem] = {
                "semester": sem,
                "series1": [],
                "series2": [],
                "semester_exam": []
            }
            
        result_entry = {
            "subject_code": res.subject_code,
            "subject_name": subject.subject_name,
            "marks_obtained": res.marks_obtained,
            "total_marks": res.total_marks,
            "grade": res.grade,
            "percentage": (res.marks_obtained / res.total_marks * 100) if res.total_marks > 0 else 0
        }
        
        if "Series 1" in res.exam_type:
            grouped_data[sem]["series1"].append(result_entry)
        elif "Series 2" in res.exam_type:
            grouped_data[sem]["series2"].append(result_entry)
        elif "Semester" in res.exam_type:
            grouped_data[sem]["semester_exam"].append(result_entry)

    # Convert to list and sort by semester
    response_data = list(grouped_data.values())
    response_data.sort(key=lambda x: x["semester"])
    
    return response_data
