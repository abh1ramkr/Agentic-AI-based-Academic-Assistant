from fastapi import APIRouter, Depends, HTTPException, Header, BackgroundTasks, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from typing import Optional, List
from models.database import get_db, User, StudentProfile, Attendance, FacultyProfile, FacultySubjectMapping, Notification
from utils.jwt_utils import verify_token
from utils.email_utils import send_email
from services.student_service import get_attendance

class AttendanceUpdate(BaseModel):
    student_id: str
    subject_code: str
    total_classes: int
    attended_classes: int

class SessionRecord(BaseModel):
    student_id: str
    present: bool

class MarkSessionRequest(BaseModel):
    subject_code: str
    date: str   # YYYY-MM-DD
    records: List[SessionRecord]

router = APIRouter()

def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return payload

def get_current_user_role(authorization: Optional[str] = Header(None)):
    return get_current_user(authorization).get("role")

@router.get("/")
def faculty_home():
    return {"message": "Faculty routes"}

# ── Session Roster ──────────────────────────────────────────────────────────
@router.get("/session-roster")
def get_session_roster(
    subject_code: str = Query(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Return all students enrolled in a subject with their current attendance."""
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Faculty only")

    # All student profiles in the same department as this faculty
    faculty_profile = db.query(FacultyProfile).filter(
        FacultyProfile.faculty_id == current_user.get("profile_id")
    ).first()

    department = faculty_profile.department if faculty_profile else None

    students = db.query(StudentProfile).filter(
        StudentProfile.department == department
    ).all() if department else db.query(StudentProfile).all()

    roster = []
    for sp in students:
        user = db.query(User).filter(User.id == sp.user_id).first()
        att = db.query(Attendance).filter(
            Attendance.student_id == sp.student_id,
            Attendance.subject_code == subject_code
        ).first()
        roster.append({
            "student_id": sp.student_id,
            "name": user.full_name if user else sp.student_id,
            "total_classes": att.total_classes if att else 0,
            "attended_classes": att.attended_classes if att else 0,
            "percentage": round(att.percentage, 1) if att else 0.0,
        })
    return {"subject_code": subject_code, "students": roster}


# ── Mark Session ─────────────────────────────────────────────────────────────
@router.post("/mark-session")
def mark_session(
    payload: MarkSessionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Bulk-mark attendance for a single class session."""
    if current_user.get("role") != "faculty":
        raise HTTPException(status_code=403, detail="Faculty only")

    updated = []
    low_att_students = []

    for rec in payload.records:
        att = db.query(Attendance).filter(
            Attendance.student_id == rec.student_id,
            Attendance.subject_code == payload.subject_code
        ).first()

        if not att:
            att = Attendance(
                student_id=rec.student_id,
                subject_code=payload.subject_code,
                total_classes=0,
                attended_classes=0,
                percentage=0.0
            )
            db.add(att)

        att.total_classes += 1
        if rec.present:
            att.attended_classes += 1

        if att.total_classes > 0:
            att.percentage = (att.attended_classes / att.total_classes) * 100

        updated.append({
            "student_id": rec.student_id,
            "present": rec.present,
            "new_percentage": round(att.percentage, 1)
        })

        # Notify students below 75%
        if att.percentage < 75:
            sp = db.query(StudentProfile).filter(
                StudentProfile.student_id == rec.student_id
            ).first()
            if sp:
                notif = Notification(
                    user_id=sp.user_id,
                    title="⚠️ Low Attendance Alert",
                    message=(
                        f"Your attendance in **{payload.subject_code}** is now "
                        f"**{att.percentage:.1f}%** (below the required 75%). "
                        "Please attend regularly to avoid academic consequences."
                    )
                )
                db.add(notif)
                low_att_students.append(rec.student_id)

    db.commit()

    present_count = sum(1 for r in payload.records if r.present)
    absent_count = len(payload.records) - present_count

    return {
        "message": f"Attendance marked for {payload.date}",
        "subject_code": payload.subject_code,
        "present": present_count,
        "absent": absent_count,
        "low_attendance_notified": len(low_att_students),
        "records": updated
    }


@router.post("/send-attendance-alerts")
def send_attendance_alerts(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    role: str = Depends(get_current_user_role)
):
    """Triggers email alerts for all students with attendance < 75%."""
    if role != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can send alerts")

    students = db.query(StudentProfile).all()
    alerts_sent = 0

    for student in students:
        attendance_data = get_attendance(db, student.student_id)
        if isinstance(attendance_data, dict) and "overall_percentage" in attendance_data:
            percentage = attendance_data["overall_percentage"]
            if percentage < 75:
                user = db.query(User).filter(User.id == student.user_id).first()
                if user and user.email:
                    subject = "URGENT: Low Attendance Warning"
                    body = f"""
                    <html><body>
                        <h2>Low Attendance Warning</h2>
                        <p>Dear {user.full_name},</p>
                        <p>Your overall attendance is currently <strong>{percentage:.1f}%</strong>, below the required 75%.</p>
                        <p>Please attend regular classes to avoid being debarred from exams.</p>
                        <br><p>Regards,</p><p>Department of {student.department}</p>
                    </body></html>
                    """
                    background_tasks.add_task(send_email, user.email, subject, body)
                    alerts_sent += 1

    return {
        "message": "Attendance check completed",
        "alerts_triggered": alerts_sent,
        "total_students_checked": len(students)
    }


@router.post("/update-attendance")
def update_attendance(
    update_data: AttendanceUpdate,
    db: Session = Depends(get_db),
    role: str = Depends(get_current_user_role)
):
    """Update attendance for a specific student and subject."""
    if role != "faculty":
        raise HTTPException(status_code=403, detail="Only faculty can update attendance")

    attendance = db.query(Attendance).filter(
        Attendance.student_id == update_data.student_id,
        Attendance.subject_code == update_data.subject_code
    ).first()

    if not attendance:
        attendance = Attendance(
            student_id=update_data.student_id,
            subject_code=update_data.subject_code,
            total_classes=update_data.total_classes,
            attended_classes=update_data.attended_classes,
            percentage=0.0
        )
        db.add(attendance)
    else:
        attendance.total_classes = update_data.total_classes
        attendance.attended_classes = update_data.attended_classes

    if attendance.total_classes > 0:
        attendance.percentage = (attendance.attended_classes / attendance.total_classes) * 100
    else:
        attendance.percentage = 0.0

    db.commit()
    db.refresh(attendance)
    return {"message": "Attendance updated successfully", "data": attendance}

