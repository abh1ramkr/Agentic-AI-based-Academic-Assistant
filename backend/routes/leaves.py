from fastapi import APIRouter, Depends, HTTPException, Header, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

from models.database import get_db, LeaveRequest as LeaveRequestModel, Notification, User, FacultyProfile, StudentProfile, ChatHistory
from utils.jwt_utils import verify_token
from utils.email_utils import send_email
from utils.sse_manager import sse_manager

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
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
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
    db.commit()
    db.refresh(new_leave)

    # Notify all faculty about the new leave request
    student_user = db.query(User).filter(User.id == user_id).first()
    student_name = student_user.full_name if student_user else "A student"

    faculty_users = db.query(User).filter(User.role == "faculty").all()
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
        db.add(notif)

        # Add a chat message to the faculty's chatbot history
        chat_msg = ChatHistory(
            user_id=faculty.id,
            role='assistant',
            message=f"📢 **Leave Request Alert:**\nStudent **{student_name}** has requested a **{request.leave_type}** for **{request.date}**.\n*Reason:* {request.reason}\n\nYou can reply with *'approve {new_leave.id}'* or *'reject {new_leave.id}'*."
        )
        db.add(chat_msg)

    db.commit()

    # Broadcast to connected SSE faculty clients
    notif_payload = {
        "title": "📋 New Leave Request",
        "message": f"**{student_name}** has submitted a **{request.leave_type}** request for **{request.date}**.\n\nReason: {request.reason}"
    }
    
    # Needs to match the frontend ChatBox's expected fields
    chat_payload = {
        "id": chat_msg.id,
        "role": "assistant",
        "message": chat_msg.message,
        "timestamp": datetime.utcnow().isoformat(),
        "action": None,
        "mailto_url": None,
        "is_alert": True
    }
    
    for faculty in faculty_users:
        sse_manager.push(faculty.id, "new_notification", notif_payload)
        sse_manager.push(faculty.id, "new_chat_message", chat_payload)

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
    - Faculty see all.
    """
    if role == "student":
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Student profile not found")
        leaves = db.query(LeaveRequestModel).filter(
            LeaveRequestModel.student_id == profile.student_id
        ).order_by(LeaveRequestModel.created_at.desc()).all()
        return leaves
        
    elif role == "faculty":
        # Faculty sees all requests
        leaves = db.query(LeaveRequestModel).order_by(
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
    
    leave = db.query(LeaveRequestModel).filter(LeaveRequestModel.id == leave_id).first()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found")
        
    leave.status = status_update.status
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
    
    db.commit()
    db.refresh(leave)

    # Broadcast to connected SSE student client
    if student_profile:
        sse_manager.push(
            student_profile.user_id,
            "new_notification",
            {
                "title": f"Leave Request {status_update.status.title()}",
                "message": f"Your {leave.leave_type} request for {leave.date} has been {status_update.status}."
            }
        )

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
    - Faculty can delete any approved/rejected request.
    """
    leave = db.query(LeaveRequestModel).filter(LeaveRequestModel.id == leave_id).first()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found")

    # Authorization
    if role == "student":
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
        if not profile or leave.student_id != profile.student_id:
            raise HTTPException(status_code=403, detail="Not authorized to delete this leave request")
    elif role != "faculty":
        raise HTTPException(status_code=403, detail="Unauthorized role")

    # Only allow deleting non-pending requests
    if leave.status == "pending":
        raise HTTPException(status_code=400, detail="Cannot delete a pending request.")

    db.delete(leave)
    db.commit()
    return {"message": "Leave request deleted successfully"}

