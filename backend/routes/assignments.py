from services.alerts import deliver
from services.access import attendance_roster, check_assignment, courses, profile_for
from fastapi import APIRouter, Depends, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
import os
import shutil
import pypdf
import uuid
from ai.model import generate



from models.database import get_db, Assignment, StudentProfile, FacultyProfile, FacultySubjectMapping, Notification, User, Subject, Attendance, ChatHistory
from utils.jwt_utils import verify_token

router = APIRouter()
UPLOAD_DIR = "uploads/assignments"

# --- Helpers ---
def get_current_user_payload(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
        
    return payload

class AssignmentResponse(BaseModel):
    id: int
    faculty_id: int
    subject_code: str
    title: str
    description: Optional[str] = None
    file_path: Optional[str] = None
    deadline: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

# --- Routes ---

@router.post("/", response_model=AssignmentResponse)
def create_assignment(
    title: str = Form(...),
    description: Optional[str] = Form(None),
    subject_code: str = Form(...),
    deadline: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    """Faculty creates an assignment."""
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can create assignments")
    
    user_id = current_user.get("user_id")
    
    # Verify faculty owns the subject
    faculty_profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == user_id).first()
    if not faculty_profile:
        raise HTTPException(status_code=404, detail="Faculty profile not found")
        
    owns_subject = db.query(FacultySubjectMapping).filter(
        FacultySubjectMapping.faculty_id == faculty_profile.faculty_id,
        FacultySubjectMapping.subject_code == subject_code
    ).first()
    
    if not owns_subject or not courses(db, profile_for(db, user_id, "faculty")).filter(Subject.subject_code == owns_subject.subject_code).first():
        raise HTTPException(status_code=403, detail="You do not teach this subject")

    # Save uploaded file (optional)
    filename = None
    if file and file.filename:
        ext = file.filename.split('.')[-1]
        allowed_exts = ['pdf', 'docx', 'doc', 'ppt', 'pptx', 'zip', 'txt']
        if ext.lower() not in allowed_exts:
            raise HTTPException(status_code=400, detail="Disallowed file type. Allowed: PDF, DOCX, PPT, ZIP, TXT")
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        filename = f"{uuid.uuid4()}_{file.filename}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

    # Parse deadline (optional)
    deadline_dt = None
    if deadline:
        try:
            # Handle date-only (YYYY-MM-DD) or full ISO datetime
            if len(deadline) <= 10:
                deadline_dt = datetime.fromisoformat(deadline)
            else:
                deadline_dt = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid deadline format. Use YYYY-MM-DD.")

    new_assignment = Assignment(
        faculty_id=user_id,
        subject_code=subject_code,
        title=title,
        description=description or "",
        file_path=filename,
        deadline=deadline_dt
    )
    db.add(new_assignment)
    db.flush()
    
    student_user_ids = {sp.user_id for sp in attendance_roster(db, user_id, subject_code)}
    deadline_str = deadline_dt.strftime('%b %d, %Y') if deadline_dt else "No deadline set"
    notif_msg = f"A new assignment **{title}** has been posted for {subject_code}.\nDeadline: {deadline_str}\nCheck the Assignments window for details."
    
    alerts = []
    for su_id in student_user_ids:
        alerts.append(Notification(
            user_id=su_id,
            title=f"New Assignment: {subject_code}",
            message=notif_msg,
            is_read=0
        ))
    deliver(db, alerts)
    return new_assignment


@router.get("/faculty", response_model=List[AssignmentResponse])
def get_faculty_assignments(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    """Faculty lists all assignments they have generated."""
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can view their authored assignments")
        
    assignments = db.query(Assignment).filter(
        Assignment.faculty_id == current_user.get("user_id")
    ).order_by(Assignment.created_at.desc()).all()
    
    return assignments


@router.get("/student", response_model=List[AssignmentResponse])
def get_student_assignments(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    """Student views target assignments based on their semester enrollment."""
    if current_user.get("role") != "student":
        raise HTTPException(status_code=403, detail="Endpoint for students only")
        
    student = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.get("user_id")).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
        
    # Enrolled subjects in the current semester
    from models.database import Subject
    subjects = courses(db, student).all()
    subject_codes = [s.subject_code for s in subjects]
    
    assignments = db.query(Assignment).filter(
        Assignment.subject_code.in_(subject_codes)
    ).order_by(Assignment.deadline.asc()).all()
    
    return assignments

@router.get("/{assignment_id}/details")
def get_assignment_details(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    """Get assignment details. Auto-generates detailed description using Gemini if missing/short."""
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
        
    check_assignment(db, current_user, assignment)
    description = assignment.description or ""
    is_ai_generated = False
    
    if len(description.strip()) < 15:
        try:
            context = assignment.title
            if assignment.file_path and assignment.file_path.lower().endswith(".pdf"):
                try:
                    with open(os.path.join(UPLOAD_DIR, assignment.file_path), "rb") as stream:
                        pages = pypdf.PdfReader(stream).pages
                        context += "\n" + " ".join(page.extract_text() or "" for page in pages[:3])[:2500]
                except (OSError, ValueError, pypdf.errors.PdfReadError):
                    pass
            generated = generate("Draft a short academic assignment description for this title.",
                                 context)
            if generated:
                description = generated
                is_ai_generated = True
        except ValueError:
            pass

    return {
        "id": assignment.id,
        "description": description,
        "is_ai_generated": is_ai_generated
    }

@router.get("/download/{assignment_id}")
def download_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    """Serve the raw file directly via download if the authenticated user has rights to it."""
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
        
    check_assignment(db, current_user, assignment)
    if not assignment.file_path:
        raise HTTPException(404, "No attachment")
    filepath = os.path.join(UPLOAD_DIR, assignment.file_path)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="File missing on disk")
        
    return FileResponse(path=filepath, filename=assignment.file_path.split('_', 1)[-1])

@router.delete("/{assignment_id}")
def delete_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user_payload)
):
    """Faculty deletes an assignment they created."""
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can delete assignments")
        
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
        
    if assignment.faculty_id != current_user.get("user_id"):
        raise HTTPException(status_code=403, detail="You can only delete your own assignments")
        
    # Optional: Delete file from disk
    if assignment.file_path:
        filepath = os.path.join(UPLOAD_DIR, assignment.file_path)
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except Exception as e:
                print(f"Error removing file {filepath}: {e}")
                
    db.delete(assignment)
    db.commit()
    return {"message": "Assignment deleted successfully"}
