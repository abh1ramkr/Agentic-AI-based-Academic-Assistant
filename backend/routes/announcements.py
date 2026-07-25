from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

from models.database import get_db, Announcement, StudentProfile, FacultyProfile, FacultySubjectMapping, Notification, User, Subject
from utils.jwt_utils import verify_token
from utils.sse_manager import sse_manager

router = APIRouter()

def get_current_user_payload(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    return payload

class AnnouncementCreate(BaseModel):
    subject_code: str
    message: str
    event_date: Optional[str] = None

class AnnouncementResponse(BaseModel):
    id: int
    faculty_id: int
    subject_code: str
    message: str
    event_date: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

@router.post("/", response_model=AnnouncementResponse)
async def create_announcement(
    request: AnnouncementCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can create announcements")
        
    user_id = current_user.get("user_id")
    
    # Verify faculty owns the subject
    faculty_profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == user_id).first()
    if not faculty_profile:
        raise HTTPException(status_code=404, detail="Faculty profile not found")
        
    owns_subject = db.query(FacultySubjectMapping).filter(
        FacultySubjectMapping.faculty_id == faculty_profile.faculty_id,
        FacultySubjectMapping.subject_code == request.subject_code
    ).first()
    
    if not owns_subject:
        raise HTTPException(status_code=403, detail="You do not teach this subject")
        
    event_dt = None
    if request.event_date:
        try:
            event_dt = datetime.fromisoformat(request.event_date.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid event date format")
        
    new_announcement = Announcement(
        faculty_id=user_id,
        subject_code=request.subject_code,
        message=request.message,
        event_date=event_dt
    )
    db.add(new_announcement)
    db.commit()
    db.refresh(new_announcement)

    # Notify students — dual strategy
    from models.database import Attendance, ChatHistory
    student_user_ids = set()
    
    subject_details = db.query(Subject).filter(Subject.subject_code == request.subject_code).first()
    if subject_details:
        semester_students = db.query(StudentProfile).filter(StudentProfile.semester == subject_details.semester).all()
        for s in semester_students:
            student_user_ids.add((s.user_id, s.student_id))
    
    # Also find students enrolled in the subject via attendance records
    enrolled = db.query(Attendance).filter(Attendance.subject_code == request.subject_code).all()
    enrolled_ids = [e.student_id for e in enrolled]
    if enrolled_ids:
        enrolled_profiles = db.query(StudentProfile).filter(StudentProfile.student_id.in_(enrolled_ids)).all()
        for ep in enrolled_profiles:
            student_user_ids.add((ep.user_id, ep.student_id))
    
    for (su_id, _) in student_user_ids:
        msg = f"**New Announcement ({request.subject_code}):** {request.message}"
        if event_dt:
            msg += f"\nScheduled for: {event_dt.strftime('%b %d, %Y')}"
        
        db.add(Notification(
            user_id=su_id,
            title=f"Announcement: {request.subject_code}",
            message=msg,
            is_read=0
        ))
        db.add(ChatHistory(
            user_id=su_id,
            role="assistant",
            message=msg
        ))
        
    db.commit()

    # Broadcast to connected SSE clients
    for (su_id, _) in student_user_ids:
        sse_manager.push(
            su_id,
            "new_notification",
            {"title": f"Announcement: {request.subject_code}", "message": request.message}
        )
        sse_manager.push(
            su_id,
            "new_chat_message",
            {
                "id": None,
                "role": "assistant",
                "message": f"**New Announcement ({request.subject_code}):** {request.message}" + (f"\nScheduled for: {event_dt.strftime('%b %d, %Y')}" if event_dt else ""),
                "timestamp": None,
                "is_alert": True,
            }
        )

    return new_announcement

@router.get("/faculty", response_model=List[AnnouncementResponse])
def get_faculty_announcements(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Faculty only")
    announcements = db.query(Announcement).filter(
        Announcement.faculty_id == current_user.get("user_id")
    ).order_by(Announcement.created_at.desc()).all()
    return announcements

@router.get("/student", response_model=List[AnnouncementResponse])
def get_student_announcements(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    if current_user.get("role") != "student":
        raise HTTPException(status_code=403, detail="Student only")
    student = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.get("user_id")).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
        
    subjects = db.query(Subject).filter(Subject.semester == student.semester).all()
    subject_codes = [s.subject_code for s in subjects]
    
    announcements = db.query(Announcement).filter(
        Announcement.subject_code.in_(subject_codes)
    ).order_by(Announcement.event_date.asc()).all()
    
    return announcements

@router.delete("/{announcement_id}", status_code=204)
def delete_announcement(
    announcement_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can delete announcements")
    announcement = db.query(Announcement).filter(
        Announcement.id == announcement_id,
        Announcement.faculty_id == current_user.get("user_id")
    ).first()
    if not announcement:
        raise HTTPException(status_code=404, detail="Announcement not found or not authorized")
    db.delete(announcement)
    db.commit()
    return None
