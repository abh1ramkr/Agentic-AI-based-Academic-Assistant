from fastapi import APIRouter, Depends, HTTPException, Header, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
import io

from models.database import get_db, Certificate, Notification, User, StudentProfile, ChatHistory
from utils.jwt_utils import verify_token
from utils.email_utils import send_email
from utils.certificate_generator import generate_certificate_pdf
from utils.sse_manager import sse_manager

router = APIRouter()

# --- Schemas ---

class CertificateRequestBase(BaseModel):
    certificate_type: str
    certificate_name: str # e.g. "Bonafide Certificate", "Transfer Certificate"
    purpose: Optional[str] = None # Optional purpose field if needed

class CertificateRequestCreate(CertificateRequestBase):
    pass

class CertificateResponse(CertificateRequestBase):
    id: int
    student_id: str
    issue_date: datetime
    status: str
    
    class Config:
        from_attributes = True

class StatusUpdate(BaseModel):
    status: str # approved, rejected, issued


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

@router.post("/request", response_model=CertificateResponse)
def request_certificate(
    request: CertificateRequestCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    """
    Student submits a certificate request.
    """
    # 1. Get Student Profile
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Student profile not found")
    
    # 2. Create Certificate Entry
    new_cert = Certificate(
        student_id=profile.student_id,
        certificate_type=request.certificate_type,
        certificate_name=request.certificate_name,
        status="pending",
        issue_date=datetime.utcnow()
    )
    db.add(new_cert)

    # Notify all faculty about the new certificate request
    student_user = db.query(User).filter(User.id == user_id).first()
    student_name = student_user.full_name if student_user else "A student"

    faculty_users = db.query(User).filter(User.role == "faculty").all()
    for faculty in faculty_users:
        notif = Notification(
            user_id=faculty.id,
            title="📜 New Certificate Request",
            message=(
                f"**{student_name}** has requested a "
                f"**{request.certificate_name}** ({request.certificate_type})."
            ),
            is_read=0
        )
        db.add(notif)
        
        # Add a chat message to the faculty's chatbot history
        chat_msg = ChatHistory(
            user_id=faculty.id,
            role='assistant',
            message=f"📜 **Certificate Request Alert:**\nStudent **{student_name}** has requested a **{request.certificate_name}**.\n\nYou can reply with *'approve {new_cert.id}'* or *'reject {new_cert.id}'*."
        )
        db.add(chat_msg)

    db.commit()
    db.refresh(new_cert)

    # Broadcast to connected SSE faculty clients
    notif_payload = {
        "title": "📜 New Certificate Request",
        "message": f"**{student_name}** has requested a **{request.certificate_name}** ({request.certificate_type})."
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

    return new_cert


@router.get("/", response_model=List[CertificateResponse])
def list_certificates(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
    role: str = Depends(get_current_user_role)
):
    """
    List certificates. 
    - Students see only their own.
    - Faculty see all.
    """
    if role == "student":
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Student profile not found")
        certs = db.query(Certificate).filter(Certificate.student_id == profile.student_id).all()
        return certs
        
    elif role == "faculty":
        # Faculty sees all requests (could filter by status via query params later)
        certs = db.query(Certificate).order_by(Certificate.issue_date.desc()).all()
        return certs
    
    else:
        raise HTTPException(status_code=403, detail="Unauthorized role")


@router.put("/{cert_id}/status", response_model=CertificateResponse)
def update_certificate_status(
    cert_id: int,
    status_update: StatusUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    role: str = Depends(get_current_user_role)
):
    """
    Faculty approves/rejects/issues a certificate.
    """
    if role != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can update status")
    
    cert = db.query(Certificate).filter(Certificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate request not found")
        
    cert.status = status_update.status
    
    # Notify Student
    # Find the user_id associated with this student_id
    student_profile = db.query(StudentProfile).filter(StudentProfile.student_id == cert.student_id).first()
    if student_profile:
        notification = Notification(
            user_id=student_profile.user_id,
            title=f"Certificate Request Updated",
            message=f"Your request for {cert.certificate_name} has been {status_update.status}.",
            is_read=0
        )
        db.add(notification)

        # Send Email Notification
        user = db.query(User).filter(User.id == student_profile.user_id).first()
        if user and user.email:
            subject = f"Certificate Update: {cert.certificate_name}"
            body = f"""
            <html>
                <body>
                    <h2>Certificate Request Update</h2>
                    <p>Dear {user.full_name},</p>
                    <p>Your request for the <strong>{cert.certificate_name}</strong> has been <strong>{status_update.status}</strong>.</p>
                    <br>
                    <p>Regards,</p>
                    <p>Academic Administration</p>
                </body>
            </html>
            """
            background_tasks.add_task(send_email, user.email, subject, body)
    
    db.commit()
    db.refresh(cert)

    # Broadcast to connected SSE student client
    if student_profile:
        sse_manager.push(
            student_profile.user_id,
            "new_notification",
            {
                "title": "Certificate Request Updated",
                "message": f"Your request for {cert.certificate_name} has been {status_update.status}."
            }
        )

    return cert


@router.get("/{cert_id}/download")
def download_certificate(
    cert_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
    role: str = Depends(get_current_user_role)
):
    """
    Download the certificate PDF if approved.
    """
    cert = db.query(Certificate).filter(Certificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
        
    # Authorization Check
    if role == "student":
        # Check if it belongs to this student
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
        if not profile or cert.student_id != profile.student_id:
            raise HTTPException(status_code=403, detail="Not authorized to access this certificate")
    elif role == "faculty":
        pass # Faculty can view all
    else:
        raise HTTPException(status_code=403, detail="Unauthorized")
        
    if cert.status != "approved" and cert.status != "issued":
         raise HTTPException(status_code=400, detail="Certificate is not yet approved/issued")
         
    # Get Student Name
    student_profile = db.query(StudentProfile).filter(StudentProfile.student_id == cert.student_id).first()
    student_name = "Student"
    if student_profile:
        user = db.query(User).filter(User.id == student_profile.user_id).first()
        if user:
            student_name = user.full_name
            
    # Generate PDF
    pdf_bytes = generate_certificate_pdf(student_name, cert.certificate_name, cert.issue_date)
    
    # Return as stream
    headers = {
        'Content-Disposition': f'attachment; filename="Certificate_{cert_id}.pdf"'
    }
    return StreamingResponse(io.BytesIO(pdf_bytes), media_type="application/pdf", headers=headers)


@router.delete("/{cert_id}")
def delete_certificate(
    cert_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
    role: str = Depends(get_current_user_role)
):
    """
    Delete an approved or rejected certificate request.
    - Students can delete their own approved/rejected requests.
    - Faculty can delete any approved/rejected request.
    """
    cert = db.query(Certificate).filter(Certificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate request not found")

    # Authorization
    if role == "student":
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
        if not profile or cert.student_id != profile.student_id:
            raise HTTPException(status_code=403, detail="Not authorized to delete this certificate")
    elif role != "faculty":
        raise HTTPException(status_code=403, detail="Unauthorized role")

    # Only allow deleting non-pending requests
    if cert.status == "pending":
        raise HTTPException(status_code=400, detail="Cannot delete a pending request. Cancel it first or wait for a decision.")

    db.delete(cert)
    db.commit()
    return {"message": "Certificate request deleted successfully"}

