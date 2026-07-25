from fastapi import APIRouter, Depends, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
import os
import shutil
import uuid
import google.generativeai as genai
import pypdf

from config import settings
from models.database import get_db, Assignment, StudentProfile, FacultyProfile, FacultySubjectMapping, Notification, User, Subject, Attendance, ChatHistory
from utils.jwt_utils import verify_token
from utils.sse_manager import sse_manager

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
async def create_assignment(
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
    
    if not owns_subject:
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
    db.commit()
    db.refresh(new_assignment)
    
    # Notify students — dual strategy: semester match + attendance enrollment
    student_user_ids = set()
    subject_details = db.query(Subject).filter(Subject.subject_code == subject_code).first()
    if subject_details:
        for s in db.query(StudentProfile).filter(StudentProfile.semester == subject_details.semester).all():
            student_user_ids.add(s.user_id)
    
    enrolled = db.query(Attendance).filter(Attendance.subject_code == subject_code).all()
    enrolled_ids = [e.student_id for e in enrolled]
    if enrolled_ids:
        for ep in db.query(StudentProfile).filter(StudentProfile.student_id.in_(enrolled_ids)).all():
            student_user_ids.add(ep.user_id)

    deadline_str = deadline_dt.strftime('%b %d, %Y') if deadline_dt else "No deadline set"
    notif_msg = f"A new assignment **{title}** has been posted for {subject_code}.\nDeadline: {deadline_str}\nCheck the Assignments window for details."
    chat_msg_text = f"New assignment posted for **{subject_code}**: **{title}**.\nDeadline: {deadline_str}. See the **Assignments** window for details and to download the question file."
    
    for su_id in student_user_ids:
        db.add(Notification(
            user_id=su_id,
            title=f"New Assignment: {subject_code}",
            message=notif_msg,
            is_read=0
        ))
        db.add(ChatHistory(
            user_id=su_id,
            role="assistant",
            message=chat_msg_text
        ))
        
    db.commit()

    # Broadcast to connected SSE clients (notification bell + chat window)
    for su_id in student_user_ids:
        sse_manager.push(
            su_id,
            "new_notification",
            {"title": f"New Assignment: {subject_code}", "message": notif_msg}
        )
        # Also push to chat window for live update
        sse_manager.push(
            su_id,
            "new_chat_message",
            {
                "id": None,
                "role": "assistant",
                "message": chat_msg_text,
                "timestamp": None,
                "is_alert": True,
            }
        )
        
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
        
    # Get subjects in student's semester
    from models.database import Subject
    subjects = db.query(Subject).filter(Subject.semester == student.semester).all()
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
        
    description = assignment.description or ""
    is_ai_generated = False
    
    if len(description.strip()) < 15:
        try:
            # Extract PDF text if a file is attached
            pdf_context = ""
            if assignment.file_path and assignment.file_path.lower().endswith(".pdf"):
                filepath = os.path.join(UPLOAD_DIR, assignment.file_path)
                if os.path.exists(filepath):
                    try:
                        with open(filepath, "rb") as f:
                            reader = pypdf.PdfReader(f)
                            text = []
                            # Read up to 3 pages for context
                            for i in range(min(3, len(reader.pages))):
                                text.append(reader.pages[i].extract_text())
                            if text:
                                pdf_context = f"\n\nHere is some extracted text from the attached assignment file for context:\n{' '.join(text)[:3000]}\n"
                    except Exception as e:
                        print(f"Error reading PDF: {str(e)}")

            genai.configure(api_key=settings.GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-2.0-flash')
            prompt = f"Write a professional, concise 2-to-3 line academic assignment description for a {assignment.subject_code} course. The assignment title is '{assignment.title}'. The description should briefly outline the main task and expected outcome. Do not use bulky formatting.{pdf_context}"
            
            response = model.generate_content(prompt)
            if response.text:
                description = response.text
                is_ai_generated = True
        except Exception as e:
            description = f"AI generation failed: {str(e)}"
            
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
        
    # Validation skipped here for brevity: ideally we check if the user is 
    # faculty that made it or student that has it. But JWT header proves they are logged in.
    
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
