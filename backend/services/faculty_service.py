from sqlalchemy.orm import Session
from models.database import (
    FacultyProfile, User, Subject, LeaveRequest, Certificate, 
    StudentProfile, Attendance, Notification, FacultySubjectMapping
)
from utils.email_utils import send_email
from fastapi import BackgroundTasks
from datetime import datetime
import threading

def get_students_by_faculty(db: Session, faculty_id: str, search_name: str = None):
    """
    Get all students taught by this faculty member.
    Finds students via: faculty -> FacultySubjectMapping -> Attendance -> StudentProfile
    Optionally filter by student name.
    """
    profile = db.query(FacultyProfile).filter(FacultyProfile.faculty_id == faculty_id).first()
    if not profile:
        return {"message": "Faculty profile not found."}

    # 1. Get subject codes this faculty teaches
    mappings = db.query(FacultySubjectMapping).filter(
        FacultySubjectMapping.faculty_id == faculty_id
    ).all()
    subject_codes = [m.subject_code for m in mappings]

    if not subject_codes:
        return {"message": "No subjects assigned to you yet."}

    # 2. Find students with attendance records in those subjects
    seen_student_ids = set()
    students_data = []

    for code in subject_codes:
        subject = db.query(Subject).filter(Subject.subject_code == code).first()
        attendance_records = db.query(Attendance).filter(
            Attendance.subject_code == code
        ).all()

        for record in attendance_records:
            student_id = record.student_id
            if student_id in seen_student_ids:
                continue  # already added this student

            student_profile = db.query(StudentProfile).filter(
                StudentProfile.student_id == student_id
            ).first()
            if not student_profile:
                continue

            user = db.query(User).filter(User.id == student_profile.user_id).first()
            if not user:
                continue

            # If searching by name, filter here
            if search_name and search_name.lower() not in user.full_name.lower():
                continue

            seen_student_ids.add(student_id)

            # Get all attendance records for this student across faculty's subjects
            all_attendance = []
            for sc in subject_codes:
                att = db.query(Attendance).filter(
                    Attendance.student_id == student_id,
                    Attendance.subject_code == sc
                ).first()
                if att:
                    subj = db.query(Subject).filter(Subject.subject_code == sc).first()
                    all_attendance.append({
                        "subject_code": sc,
                        "subject_name": subj.subject_name if subj else sc,
                        "attended": att.attended_classes,
                        "total": att.total_classes,
                        "percentage": round(att.percentage, 1)
                    })

            students_data.append({
                "name": user.full_name,
                "student_id": student_id,
                "semester": student_profile.semester,
                "department": student_profile.department,
                "attendance": all_attendance
            })

    if not students_data:
        msg = f"No students found" + (f" matching '{search_name}'" if search_name else "") + " in your subjects."
        return {"message": msg}

    return {
        "faculty_id": faculty_id,
        "subjects_taught": subject_codes,
        "total_students": len(students_data),
        "students": students_data
    }


def get_faculty_info(db: Session, faculty_id: str):
    """Get basic faculty information"""
    profile = db.query(FacultyProfile).filter(FacultyProfile.faculty_id == faculty_id).first()
    
    if not profile:
        return {"message": "Faculty profile not found."}
    
    user = db.query(User).filter(User.id == profile.user_id).first()
    
    return {
        "name": user.full_name,
        "faculty_id": profile.faculty_id,
        "department": profile.department,
        "designation": profile.designation,
        "email": user.email
    }

def get_faculty_subjects(db: Session, faculty_id: str):
    """Get subjects taught by faculty"""
    profile = db.query(FacultyProfile).filter(FacultyProfile.faculty_id == faculty_id).first()
    
    if not profile:
        return {"message": "Faculty profile not found."}
    
    # Get subjects from the same department
    subjects = db.query(Subject).filter(Subject.department == profile.department).all()
    
    if not subjects:
        return {"message": "No subjects found for your department."}
    
    result = {
        "department": profile.department,
        "subjects": []
    }
    
    for subject in subjects:
        result["subjects"].append({
            "code": subject.subject_code,
            "name": subject.subject_name,
            "semester": subject.semester,
            "credits": subject.credits
        })
    
    return result

def get_pending_requests(db: Session):
    """Fetch all pending leave and certificate requests"""
    leaves = db.query(LeaveRequest).filter(LeaveRequest.status == "pending").all()
    certs = db.query(Certificate).filter(Certificate.status == "pending").all()
    
    requests = []
    
    for leave in leaves:
        student_profile = db.query(StudentProfile).filter(StudentProfile.student_id == leave.student_id).first()
        student_name = "Unknown"
        if student_profile:
            user = db.query(User).filter(User.id == student_profile.user_id).first()
            if user: student_name = user.full_name
            
        requests.append({
            "type": "leave",
            "id": leave.id,
            "student": student_name,
            "detail": f"{leave.leave_type} on {leave.date}",
            "reason": leave.reason,
            "date": leave.created_at.strftime("%Y-%m-%d")
        })
        
    for cert in certs:
        student_profile = db.query(StudentProfile).filter(StudentProfile.student_id == cert.student_id).first()
        student_name = "Unknown"
        if student_profile:
            user = db.query(User).filter(User.id == student_profile.user_id).first()
            if user: student_name = user.full_name
            
        requests.append({
            "type": "certificate",
            "id": cert.id,
            "student": student_name,
            "detail": cert.certificate_name,
            "reason": "Certificate Request",
            "date": cert.issue_date.strftime("%Y-%m-%d")
        })
        
    return requests

def get_request_by_student_name(db: Session, name_query: str):
    """Find a pending request by student name"""
    # 1. Find potential students
    students = db.query(StudentProfile).join(User).filter(User.full_name.ilike(f"%{name_query}%")).all()
    
    if not students:
        return {"error": f"No student found matching '{name_query}'"}
        
    pending_items = []
    
    for student in students:
        # Check leaves
        leave = db.query(LeaveRequest).filter(
            LeaveRequest.student_id == student.student_id,
            LeaveRequest.status == "pending"
        ).first()
        if leave:
            pending_items.append({"type": "leave", "id": leave.id, "student": student})
            
        # Check certs
        cert = db.query(Certificate).filter(
            Certificate.student_id == student.student_id,
            Certificate.status == "pending"
        ).first()
        if cert:
            pending_items.append({"type": "certificate", "id": cert.id, "student": student})
            
    if not pending_items:
        return {"error": f"No pending requests found for '{name_query}'"}
        
    if len(pending_items) > 1:
        msg = "Found multiple pending requests:\n"
        for item in pending_items:
            user = db.query(User).filter(User.id == item["student"]["user_id"]).first()
            msg += f"- {item['type'].title()} for {user.full_name} (ID: {item['id']})\n"
        msg += "Please specify the Request ID."
        return {"error": msg}
        
    # Strictly one match
    return {"success": True, "type": pending_items[0]["type"], "id": pending_items[0]["id"]}

def process_request_status(db: Session, request_type: str, request_id: int, status: str, user_id: int):
    """Approve or reject a request"""
    
    notification_title = ""
    notification_msg = ""
    student_profile = None
    item_desc = ""
    
    if request_type == "leave":
        leave = db.query(LeaveRequest).filter(LeaveRequest.id == request_id).first()
        if not leave: return {"error": "Leave request not found"}
        
        leave.status = status
        leave.reviewed_by = user_id
        leave.reviewed_at = datetime.utcnow()
        
        student_profile = db.query(StudentProfile).filter(StudentProfile.student_id == leave.student_id).first()
        notification_title = f"Leave Request {status.title()}"
        notification_msg = f"Your {leave.leave_type} request for {leave.date} has been {status}."
        item_desc = f"{leave.leave_type} request"
        
    elif request_type == "certificate":
        cert = db.query(Certificate).filter(Certificate.id == request_id).first()
        if not cert: return {"error": "Certificate request not found"}
        
        cert.status = status
        
        student_profile = db.query(StudentProfile).filter(StudentProfile.student_id == cert.student_id).first()
        notification_title = "Certificate Request Updated"
        notification_msg = f"Your request for {cert.certificate_name} has been {status}."
        item_desc = f"{cert.certificate_name} request"
        
    else:
        return {"error": "Invalid request type"}
        
    # Send Notification & Email
    if student_profile:
        # DB Notification
        notification = Notification(
            user_id=student_profile.user_id,
            title=notification_title,
            message=notification_msg,
            is_read=0
        )
        db.add(notification)
        
        # Email
        user = db.query(User).filter(User.id == student_profile.user_id).first()
        if user and user.email:
            subject = f"Academic Update: {item_desc} {status}"
            body = f"""
            <html>
                <body>
                    <h2>Status Update</h2>
                    <p>Dear {user.full_name},</p>
                    <p>{notification_msg}</p>
                    <br>
                    <p>Regards,</p>
                    <p>Academic Administration</p>
                </body>
            </html>
            """
            # Send sync or async? For Agent, sync is safer to ensure it completes before reply
            # Use a thread to avoid blocking too long
            full_email_args = (user.email, subject, body)
            threading.Thread(target=send_email, args=full_email_args).start()

    db.commit()
    return {"message": f"Successfully {status} {request_type} #{request_id}"}
    
def trigger_attendance_alerts(db: Session):
    """
    Scan all students for low attendance (<75%).
    Per affected student:
      - Send an email alert
      - Create a Notification row (→ notification popup)
      - Create an AgentLog row with intent='system_alert' (→ chatbot bot message)
    """
    from models.database import AgentLog

    students = db.query(StudentProfile).all()
    alerts_sent = 0
    alert_user_msgs = []  # collect (user_id, msg) for SSE push after commit

    for student in students:
        records = db.query(Attendance).filter(
            Attendance.student_id == student.student_id
        ).all()
        if not records:
            continue

        total_classes = sum(r.total_classes for r in records)
        attended_classes = sum(r.attended_classes for r in records)

        if total_classes == 0:
            continue

        overall_percentage = (attended_classes / total_classes) * 100

        if overall_percentage < 75.0:
            user = db.query(User).filter(User.id == student.user_id).first()
            if not user:
                continue

            # ── Build per-subject breakdown ──────────────────────────────
            subject_lines = []
            for r in records:
                subj = db.query(Subject).filter(
                    Subject.subject_code == r.subject_code
                ).first()
                subj_name = subj.subject_name if subj else r.subject_code
                icon = "✅" if r.percentage >= 75 else "⚠️"
                subject_lines.append(
                    f"  {icon} {subj_name} ({r.subject_code}): "
                    f"{r.attended_classes}/{r.total_classes} — {r.percentage:.1f}%"
                )

            detail = "\n".join(subject_lines)
            alert_msg = (
                f"⚠️ **Low Attendance Warning**\n\n"
                f"Dear {user.full_name}, your overall attendance is "
                f"**{overall_percentage:.1f}%**, which is below the mandatory 75%.\n\n"
                f"**Subject-wise Breakdown:**\n{detail}\n\n"
                f"Please meet your faculty advisor immediately."
            )

            # ── 1. Notification row (popup) ──────────────────────────────
            notification = Notification(
                user_id=student.user_id,
                title="⚠️ Low Attendance Alert",
                message=alert_msg,
                is_read=0
            )
            db.add(notification)

            # ── 2. AgentLog row (chat bot message) ───────────────────────
            agent_log = AgentLog(
                user_id=student.user_id,
                query="system_alert",
                intent="system_alert",
                response=alert_msg,
            )
            db.add(agent_log)

            # ── 3. ChatHistory row — so the alert persists after re-login ─
            from models.database import ChatHistory
            chat_hist = ChatHistory(
                user_id=student.user_id,
                role="assistant",
                message=alert_msg,
            )
            db.add(chat_hist)

            # track for SSE push after commit
            alert_user_msgs.append((student.user_id, alert_msg))

            # ── 4. Email ─────────────────────────────────────────────────
            if user.email:
                email_subject = "⚠️ Low Attendance Alert"
                email_body = f"""
                <html><body>
                    <h2>Low Attendance Warning</h2>
                    <p>Dear {user.full_name},</p>
                    <p>Your overall attendance is <strong>{overall_percentage:.1f}%</strong>,
                    which is below the mandatory 75%.</p>
                    <p>Please meet your faculty advisor immediately.</p>
                    <br><p>Regards,<br>Academic Administration</p>
                </body></html>
                """
                threading.Thread(
                    target=send_email,
                    args=(user.email, email_subject, email_body)
                ).start()

            alerts_sent += 1

    db.commit()

    # ── 5. Push SSE events to alerted students ───────────────────────────
    from utils.sse_manager import sse_manager
    for (uid, msg) in alert_user_msgs:
        sse_manager.push(uid, "new_notification",
            {"title": "⚠️ Low Attendance Alert", "message": msg})
        sse_manager.push(uid, "new_chat_message",
            {"id": None, "role": "assistant", "message": msg,
             "timestamp": None, "is_alert": True})

    return {"message": f"Sent {alerts_sent} low attendance alerts."}


async def handle_create_announcement_from_query(db: Session, query: str, faculty_id: str, user_id: int) -> str:
    from groq import AsyncGroq
    from config import settings
    import json
    from models.database import Announcement, Attendance, ChatHistory
    
    # Needs to know faculty's subjects to guess which one if not mentioned
    mappings = db.query(FacultySubjectMapping).filter(FacultySubjectMapping.faculty_id == faculty_id).all()
    subject_codes = [m.subject_code for m in mappings]
    
    if not settings.GROQ_API_KEY:
        return "I'm unable to process this — the AI API key is not configured."
        
    client = AsyncGroq(api_key=settings.GROQ_API_KEY)
    
    # Prompt the LLM to parse the intent with subject specificity detection
    prompt = f"""
    You are an academic assistant. A faculty member wants to make an announcement to students.
    Parse the query and output a valid JSON object ONLY, with these exact keys:

    - "is_subject_specific": boolean — true only if the announcement is clearly about one specific subject
      (e.g., "test in AIML502", "lab assignment for Machine Learning"). Set to false for general announcements
      (e.g., "no classes on Friday", "campus closed", "holiday tomorrow", "college event").
    - "subject_code": If is_subject_specific is true, try to match the most appropriate code from {subject_codes}.
      If the subject is mentioned but not in the list, return null. If is_subject_specific is false, return null.
    - "message": A professional, clear version of the announcement text suitable for students.
    - "event_date": If the query mentions a date or day (e.g., "monday", "friday", "tomorrow", "12th"),
      return it in YYYY-MM-DD format based on today ({datetime.now().strftime('%Y-%m-%d')}, {datetime.now().strftime('%A')}).
      Return null if no specific date.

    Examples:
    - "no classes on friday" → is_subject_specific: false, subject_code: null
    - "college closed tomorrow" → is_subject_specific: false, subject_code: null  
    - "module test on monday for AIML502" → is_subject_specific: true, subject_code: "AIML502"
    - "surprise test next week" → is_subject_specific: true, subject_code: null (needs clarification)

    User Query: "{query}"
    """
    chat_completion = await client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model="llama-3.1-8b-instant",
        temperature=0.0,
        response_format={"type": "json_object"}
    )
    raw_text = chat_completion.choices[0].message.content.strip()
    if raw_text.startswith("```json"):
        raw_text = raw_text[7:]
    if raw_text.endswith("```"):
        raw_text = raw_text[:-3]
    raw_text = raw_text.strip()
    
    try:
        parsed = json.loads(raw_text)
    except Exception:
        return "I couldn't understand the announcement details. Could you try rephrasing it?"
        
    is_subject_specific = parsed.get("is_subject_specific", True)
    subj = parsed.get("subject_code")
    message = parsed.get("message")
    evt_date_str = parsed.get("event_date")
    
    if not message:
        return "I couldn't determine what message to announce. Please provide more details."
    
    # Determine which subject codes to broadcast to
    if is_subject_specific:
        # Subject-specific announcement — needs a single subject
        if not subj:
            if len(subject_codes) == 1:
                subj = subject_codes[0]
                target_subjects = [subj]
            else:
                subjects_list = ", ".join(subject_codes)
                return (
                    f"This seems like a subject-specific announcement. Please specify which subject it's for. "
                    f"Your assigned subjects are: **{subjects_list}**. "
                    f"For example: *'Announce for {subject_codes[0]} that there will be a module test on Monday.'*"
                )
        else:
            target_subjects = [subj]
    else:
        # General announcement — broadcast to ALL assigned subjects
        target_subjects = subject_codes
    
    # Try parsing event date
    evt_date_dt = None
    if evt_date_str:
        try:
            evt_date_dt = datetime.fromisoformat(evt_date_str.replace("Z", "+00:00")[:10])
        except Exception:
            pass
    
    def _get_students_for_subject(subj_code: str) -> set:
        """Return a set of (user_id, student_id) tuples for a given subject."""
        result = set()
        subject_details = db.query(Subject).filter(Subject.subject_code == subj_code).first()
        if subject_details:
            for s in db.query(StudentProfile).filter(StudentProfile.semester == subject_details.semester).all():
                result.add((s.user_id, s.student_id))
        enrolled = db.query(Attendance).filter(Attendance.subject_code == subj_code).all()
        enrolled_ids = [e.student_id for e in enrolled]
        if enrolled_ids:
            for ep in db.query(StudentProfile).filter(StudentProfile.student_id.in_(enrolled_ids)).all():
                result.add((ep.user_id, ep.student_id))
        return result
    
    total_notified = 0
    notified_user_ids = set()  # avoid double-notifying the same student across subjects

    for target_subj in target_subjects:
        new_announcement = Announcement(
            faculty_id=user_id,
            subject_code=target_subj,
            message=message,
            event_date=evt_date_dt
        )
        db.add(new_announcement)
        
        students = _get_students_for_subject(target_subj)
        for (su_id, _) in students:
            if su_id in notified_user_ids:
                continue  # skip if already notified via another subject
            notified_user_ids.add(su_id)
            
            label = target_subj if is_subject_specific else "General"
            msg = f"**New Announcement ({label}):** {message}"
            if evt_date_dt:
                msg += f"\nDate: {evt_date_dt.strftime('%b %d, %Y')}"
            
            db.add(Notification(
                user_id=su_id,
                title=f"Announcement: {label}",
                message=msg,
                is_read=0
            ))
            db.add(ChatHistory(
                user_id=su_id,
                role="assistant",
                message=msg
            ))
            total_notified += 1

    db.commit()

    # Push SSE events to all notified students (notification bell + chat)
    from utils.sse_manager import sse_manager
    for su_id in notified_user_ids:
        label = target_subjects[0] if len(target_subjects) == 1 else "General"
        notif_msg = f"**New Announcement ({label}):** {message}"
        if evt_date_dt:
            notif_msg += f"\nDate: {evt_date_dt.strftime('%b %d, %Y')}"
        sse_manager.push(su_id, "new_notification",
            {"title": f"Announcement: {label}", "message": notif_msg})
        sse_manager.push(su_id, "new_chat_message",
            {"id": None, "role": "assistant", "message": notif_msg,
             "timestamp": None, "is_alert": True})

    subjs_str = ", ".join(target_subjects)
    date_str = f" The event is scheduled for {evt_date_dt.strftime('%B %d, %Y')}." if evt_date_dt else ""
    if len(target_subjects) > 1:
        return f"General announcement published to {len(target_subjects)} subjects ({subjs_str}) and {total_notified} student(s) have been notified.{date_str}"
    return f"Announcement published for {subjs_str} and {total_notified} student(s) have been notified.{date_str}"

async def handle_create_assignment_from_query(db: Session, query: str, faculty_id: str, user_id: int):
    from groq import AsyncGroq
    from config import settings
    import json
    
    mappings = db.query(FacultySubjectMapping).filter(FacultySubjectMapping.faculty_id == faculty_id).all()
    subject_codes = [m.subject_code for m in mappings]
    
    if not settings.GROQ_API_KEY:
        return {"error": "I'm unable to process this — the AI API key is not configured."}
        
    client = AsyncGroq(api_key=settings.GROQ_API_KEY)
    
    prompt = f"""
    You are an academic assistant. A faculty member wants to create an assignment. They might use phrasing like "post an assignment", "assign a project", or just "give homework".
    Parse the query and output a valid JSON object ONLY, with these exact keys:
    
    - "subject_code": Try to match the most appropriate code from {subject_codes}. If not determinable, return "".
    - "title": A short title for the assignment. If none provided, extract it from the query (e.g. "neural network"). Default to "New Assignment" if totally unclear.
    - "description": The details or topics of the assignment. Return "" if none.
    - "deadline": If the query mentions a date or day (e.g., "next thursday", "tomorrow", "12th"), return it in YYYY-MM-DD format based on today ({datetime.now().strftime('%Y-%m-%d')}, {datetime.now().strftime('%A')}). Return "" if no date clearly determined.
    
    User Query: "{query}"
    """
    chat_completion = await client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model="llama-3.1-8b-instant",
        temperature=0.0,
        response_format={"type": "json_object"}
    )
    raw_text = chat_completion.choices[0].message.content.strip()
    if raw_text.startswith("```json"):
        raw_text = raw_text[7:]
    if raw_text.endswith("```"):
        raw_text = raw_text[:-3]
    raw_text = raw_text.strip()
    
    try:
        parsed = json.loads(raw_text)
    except Exception:
        return "I couldn't understand the assignment details. Could you try rephrasing it?"
        
    return {
        "action": "draft_assignment",
        "bot_message": "I've drafted the assignment for you based on your prompt. Please review the details below, attach a file if needed, and click Upload & Create.",
        "data": {
            "subject_code": parsed.get("subject_code", ""),
            "title": parsed.get("title", "New Assignment"),
            "description": parsed.get("description", ""),
            "deadline": parsed.get("deadline", "")
        }
    }
