from services.alerts import deliver
from services.access import departmental, decide, profile_for, reviewers
from fastapi import APIRouter, Depends, HTTPException, Header, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

from models.database import get_db, LeaveRequest as LeaveRequestModel, Notification, User, FacultyProfile, StudentProfile, ChatHistory
from utils.jwt_utils import verify_token
from utils.email_utils import send_email

router = APIRouter()

# --- Schemas ---

class LeaveRequestCreate(BaseModel):
    leave_type: str
    reason: str
    date: str  # YYYY-MM-DD

class LeaveRequestResponse(BaseModel):
    id: int
    student_id: str
    leave_type: str
    reason: str
    date: str
    status: str
    created_at: datetime
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class StatusUpdate(BaseModel):
    status: str  # approved, rejected


# --- Helpers ---

def get_current_user_id(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
        
    return payload.get("user_id")

def get_current_user_role(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
        
    return payload.get("role")


# --- Routes ---

@router.post("/request", response_model=LeaveRequestResponse)
def submit_leave_request(
    request: LeaveRequestCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    """
    Student submits a leave request.
    """
    # Get Student Profile
    profile = profile_for(db, user_id, "student")
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found")
    
    # Create Leave Request Entry
    new_leave = LeaveRequestModel(
        student_id=profile.student_id,
        leave_type=request.leave_type,
        reason=request.reason,
        date=request.date,
        status="pending"
    )
    db.add(new_leave)
    db.flush()

    # Notify departmental faculty about the new leave request
    student_user = db.query(User).filter(User.id == user_id).first()
    student_name = student_user.full_name if student_user else "A student"

    faculty_users = reviewers(db, profile)
    alerts = []
    for faculty in faculty_users:
        notif = Notification(
            user_id=faculty.id,
            title="📋 New Leave Request",
            message=(
                f"**{student_name}** has submitted a **{request.leave_type}** request "
                f"for **{request.date}**.\n\nReason: {request.reason}"
            ),
            is_read=0
        )
        notif.message += f"\nReply with 'approve leave #{new_leave.id}' or 'reject leave #{new_leave.id}'."
        alerts.append(notif)
    deliver(db, alerts)
    return new_leave


@router.get("/", response_model=List[LeaveRequestResponse])
def list_leave_requests(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
    role: str = Depends(get_current_user_role)
):
    """
    List leave requests.
    - Students see only their own.
    - Faculty see departmental requests.
    """
    if role == "student":
        profile = profile_for(db, user_id, "student")
        if not profile:
            raise HTTPException(status_code=404, detail="Student profile not found")
        leaves = db.query(LeaveRequestModel).filter(
            LeaveRequestModel.student_id == profile.student_id
        ).order_by(LeaveRequestModel.created_at.desc()).all()
        return leaves
        
    elif role == "faculty":
        leaves = departmental(db, LeaveRequestModel, user_id).order_by(
            LeaveRequestModel.created_at.desc()
        ).all()
        return leaves
    
    else:
        raise HTTPException(status_code=403, detail="Unauthorized role")


@router.put("/{leave_id}/status", response_model=LeaveRequestResponse)
def update_leave_status(
    leave_id: int,
    status_update: StatusUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
    role: str = Depends(get_current_user_role)
):
    """
    Faculty approves/rejects a leave request.
    """
    if role != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can update leave status")
    
    leave = decide(db, LeaveRequestModel, user_id, leave_id, status_update.status)
    leave.reviewed_by = user_id
    leave.reviewed_at = datetime.utcnow()
    
    # Notify Student
    student_profile = db.query(StudentProfile).filter(
        StudentProfile.student_id == leave.student_id
    ).first()
    
    if student_profile:
        notification = Notification(
            user_id=student_profile.user_id,
            title=f"Leave Request {status_update.status.title()}",
            message=f"Your {leave.leave_type} request for {leave.date} has been {status_update.status}.",
            is_read=0
        )
        db.add(notification)
        
        # Send Email Notification
        user = db.query(User).filter(User.id == student_profile.user_id).first()
        if user and user.email:
            subject = f"Leave Request Update: {status_update.status.title()}"
            body = f"""
            <html>
                <body>
                    <h2>Leave Request Update</h2>
                    <p>Dear {user.full_name},</p>
                    <p>Your <strong>{leave.leave_type}</strong> request for <strong>{leave.date}</strong> has been <strong>{status_update.status}</strong>.</p>
                    <p>Reason provided: {leave.reason}</p>
                    <br>
                    <p>Regards,</p>
                    <p>Academic Administration</p>
                </body>
            </html>
            """
            background_tasks.add_task(send_email, user.email, subject, body)
    
    deliver(db, [notification] if student_profile else [])
    db.refresh(leave)
    return leave


@router.delete("/{leave_id}")
def delete_leave_request(
    leave_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
    role: str = Depends(get_current_user_role)
):
    """
    Delete an approved or rejected leave request.
    - Students can delete their own approved/rejected requests.
    - Faculty can delete departmental approved/rejected request.
    """
    leave = db.query(LeaveRequestModel).filter(LeaveRequestModel.id == leave_id).first()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found")

    # Authorization
    if role == "student":
        profile = profile_for(db, user_id, "student")
        if not profile or leave.student_id != profile.student_id:
            raise HTTPException(status_code=403, detail="Not authorized to delete this leave request")
    elif role != "faculty" or not departmental(db, LeaveRequestModel, user_id).filter_by(id=leave_id).first():
        raise HTTPException(status_code=403, detail="Unauthorized role")

    # Only allow deleting non-pending requests
    if leave.status == "pending":
        raise HTTPException(status_code=400, detail="Cannot delete a pending request.")

    db.delete(leave)
    db.commit()
    return {"message": "Leave request deleted successfully"}

