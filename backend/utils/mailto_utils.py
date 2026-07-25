"""
mailto_utils.py
───────────────
Helpers for the chatbot "compose email via mail client" flow.
No SMTP, no credentials — just generates mailto: links that open
the user's native mail app pre-filled and ready to send.
Works for both students (→ faculty) and faculty (→ student).
"""

import re
from datetime import date, timedelta
from urllib.parse import quote


# ──────────────────────────────────────────────────────────────────────────────
# Gemini-powered email body generator
# ──────────────────────────────────────────────────────────────────────────────

async def generate_email_body_with_ai(sender_name: str, sender_id: str,
                                sender_role: str,
                                recipient_name: str,
                                topic: str,
                                extra_context: str = "") -> str:
    """
    Use Gemini to write a professional email body for any topic.
    Falls back to a simple template if Gemini is unavailable.
    """
    try:
        from groq import AsyncGroq
        from config import settings
        if not settings.GROQ_API_KEY:
            raise ValueError("No API key")

        client = AsyncGroq(api_key=settings.GROQ_API_KEY)

        prompt = f"""
Write a complete, professional email body for the following situation:

Sender: {sender_name} ({sender_role})
Sender ID: {sender_id}
Recipient: {recipient_name}
Email topic/purpose: {topic}
{f'Additional context: {extra_context}' if extra_context else ''}

Instructions:
- Write ONLY the email body (no subject line, no 'Subject:' prefix)
- Start with 'Dear {recipient_name},'
- Write a highly detailed, professional, and convincing multi-paragraph email body.
- Expand thoroughly on the given topic, making reasonable professional assumptions if needed.
- End with 'Regards,' then a new line with the sender's name
- Do NOT use markdown like ** or * in the output, just plain text
"""
        chat_completion = await client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant",
            temperature=0.7
        )
        return chat_completion.choices[0].message.content.strip()

    except Exception as e:
        # Simple fallback
        print(f"Groq email gen failed: {e}")
        return (
            f"Dear {recipient_name},\n\n"
            f"I am writing this email regarding the following topic: {topic}.\n\n"
            f"Kindly acknowledge this email.\n\n"
            f"Regards,\n{sender_name}"
        )


# ──────────────────────────────────────────────────────────────────────────────
# Date resolution
# ──────────────────────────────────────────────────────────────────────────────

def resolve_date(query: str) -> str:
    """
    Extract a leave/email date from the query.
    Handles: 'tomorrow', 'today', 'day after tomorrow',
    weekday names, and YYYY-MM-DD / DD-MM-YYYY literals.
    Returns an ISO date string (YYYY-MM-DD).
    """
    q = query.lower()
    today = date.today()

    if "day after tomorrow" in q:
        return (today + timedelta(days=2)).isoformat()
    if "tomorrow" in q:
        return (today + timedelta(days=1)).isoformat()
    if "today" in q:
        return today.isoformat()

    weekdays = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for i, wd in enumerate(weekdays):
        if wd in q:
            days_ahead = (i - today.weekday() + 7) % 7 or 7
            return (today + timedelta(days=days_ahead)).isoformat()

    # Explicit date patterns
    for pattern in [r"(\d{4}-\d{2}-\d{2})", r"(\d{2}/\d{2}/\d{4})", r"(\d{2}-\d{2}-\d{4})"]:
        m = re.search(pattern, query)
        if m:
            return m.group(1)

    return today.isoformat()  # fallback


# ──────────────────────────────────────────────────────────────────────────────
# Reason extraction
# ──────────────────────────────────────────────────────────────────────────────

def extract_reason(query: str) -> str:
    """
    Pull out the reason/purpose from a query.
    Looks for: 'due to X', 'because of X', 'for X', 'reason is X'
    """
    patterns = [
        r"(?:due to|because of|reason[:\s]+|as i have|since i have|as i am|since i am)\s+(.+?)(?:\.|$)",
        r"(?:for|regarding)\s+(.+?)(?:\.|$)",
    ]
    for p in patterns:
        m = re.search(p, query, re.IGNORECASE)
        if m:
            return m.group(1).strip().rstrip(".,!")
    return "personal reasons"


# ──────────────────────────────────────────────────────────────────────────────
# Email type detection
# ──────────────────────────────────────────────────────────────────────────────

LEAVE_KEYWORDS = [
    "leave", "absent", "sick", "fever", "illness", "emergency",
    "day off", "not coming", "cannot attend", "can't attend",
    "going home", "medical", "doctor"
]

def detect_email_type(query: str) -> str:
    """Returns 'leave' or 'general'."""
    ql = query.lower()
    if any(k in ql for k in LEAVE_KEYWORDS):
        return "leave"
    return "general"


# ──────────────────────────────────────────────────────────────────────────────
# Mailto link builders
# ──────────────────────────────────────────────────────────────────────────────

def extract_email_address(query: str) -> str:
    """
    Extract an explicit email address from the user query.
    Only allows @gmail.com or @jecc.ac.in domains.
    """
    m = re.search(r'[a-zA-Z0-9_.+-]+@(?:gmail\.com|jecc\.ac\.in)', query, re.IGNORECASE)
    return m.group(0) if m else ""

def build_leave_mailto(student_name: str, student_id: str,
                       semester: str, department: str,
                       faculty_emails: list,
                       leave_date: str, reason: str) -> str:
    """Build a pre-filled leave application mailto link."""
    to = ",".join(faculty_emails)
    subject = f"Leave Application | {student_name} | {student_id}"
    body = (
        f"Respected Sir/Madam,\n\n"
        f"I would like to apply for leave.\n\n"
        f"Name       : {student_name}\n"
        f"Register No: {student_id}\n"
        f"Department : {department}\n"
        f"Semester   : {semester}\n"
        f"Date       : {leave_date}\n"
        f"Reason     : {reason}\n\n"
        f"Kindly grant me leave for the above-mentioned date.\n\n"
        f"Thank you.\n\n"
        f"Regards,\n{student_name}"
    )
    return f"mailto:{quote(to)}?subject={quote(subject)}&body={quote(body)}"


def build_general_mailto(student_name: str, student_id: str,
                         department: str,
                         faculty_emails: list,
                         user_message: str) -> str:
    """Build a pre-filled general mailto link from the student's chat message."""
    to = ",".join(faculty_emails)
    subject = f"Message from {student_name} | {student_id}"
    # Strip common chatbot trigger words so the real message is preserved
    clean_msg = re.sub(
        r"^(?:send email|compose email|write email|mail|email|send a mail|"
        r"send a message|i want to send|i want to write|can you send|please send)[:\s]+",
        "", user_message, flags=re.IGNORECASE
    ).strip()
    body = (
        f"Respected Sir/Madam,\n\n"
        f"{clean_msg}\n\n"
        f"Regards,\n{student_name}\n{student_id} | {department}"
    )
    return f"mailto:{quote(to)}?subject={quote(subject)}&body={quote(body)}"


# ──────────────────────────────────────────────────────────────────────────────
# Main entry point used by agent_executor
# ──────────────────────────────────────────────────────────────────────────────

async def prepare_mailto_response(db, query: str, student_id: str):
    """
    Given a student's chat message, return a dict:
      {
        "bot_message": str,   # what the chatbot says
        "action": "open_mail",
        "mailto_url": str
      }
    or a plain error string if something is missing.
    """
    from models.database import StudentProfile, User, FacultyProfile

    # ── Get student info ────────────────────────────────────────────────────
    student_profile = db.query(StudentProfile).filter(
        StudentProfile.student_id == student_id
    ).first()
    if not student_profile:
        return "I couldn't find your student profile to compose the email."

    student_user = db.query(User).filter(
        User.id == student_profile.user_id
    ).first()
    if not student_user:
        return "I couldn't retrieve your user information."

    student_name = student_user.full_name
    department = student_profile.department
    semester = str(student_profile.semester)

    # ── Resolve intended recipient(s) ───────────────────────────────────────
    custom_email = extract_email_address(query)
    
    if custom_email:
        to = custom_email
        email_type = "general"
    else:
        # ── Get faculty emails for this department ──────────────────────────────
        faculty_profiles = db.query(FacultyProfile).filter(
            FacultyProfile.department == department
        ).all()
    
        faculty_emails = []
        for fp in faculty_profiles:
            u = db.query(User).filter(User.id == fp.user_id).first()
            if u and u.email:
                faculty_emails.append(u.email)
    
        if not faculty_emails:
            # Fallback placeholder so the mail still opens
            faculty_emails = ["faculty@college.edu"]
            
        to = ",".join(faculty_emails)
        email_type = detect_email_type(query)

    # ── Build the appropriate mailto link ───────────────────────────────────
    if email_type == "leave":
        leave_date = resolve_date(query)
        reason = extract_reason(query)
        subject = f"Leave Application | {student_name} | {student_id}"
        topic = (
            f"I am requesting leave on {leave_date} due to {reason}. "
            "Please grant me leave for the mentioned date."
        )
        body = await generate_email_body_with_ai(
            sender_name=student_name, sender_id=student_id,
            sender_role="student",
            recipient_name="Sir/Madam",
            topic=topic,
            extra_context=f"Department: {department}, Semester: {semester}"
        )
        bot_message = (
            f"📧 **Leave email prepared!**\n\n"
            f"I've drafted a leave application for **{leave_date}** "
            f"(Reason: *{reason}*).\n\n"
            f"Your mail app will open pre-filled — just review and hit **Send**. ✈️"
        )
    else:
        # General email — use the original query as the topic for Gemini
        # Strip mail command prefix to get the actual intent
        topic = re.sub(
            r"^(?:send\s+(?:a\s+)?(?:mail|email|message)|email|mail|write\s+(?:a\s+)?(?:mail|email))\s+"
            r"(?:to\s+)?(?:[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+|my\s+faculty|faculty|teacher|professor|advisor)[,\s]*(?:about|regarding|asking|to\s+check\s+if|to\s+say|that|:)?\s*",
            "", query, flags=re.IGNORECASE
        ).strip() or query

        subject = f"{topic.rstrip('.')} | {student_name}"
        body = await generate_email_body_with_ai(
            sender_name=student_name, sender_id=student_id,
            sender_role="student",
            recipient_name="Sir/Madam",
            topic=topic,
            extra_context=f"Department: {department}, Semester: {semester}"
        )
        recipient_display = f"*{to}*" if custom_email else "your faculty"
        bot_message = (
            f"📧 **Email prepared!**\n\n"
            f"Your message about *{topic}* is ready to send to {recipient_display}.\n"
            f"Your mail app will open pre-filled — just review and hit **Send**. ✈️"
        )

    mailto_url = f"mailto:{quote(to)}?subject={quote(subject)}&body={quote(body)}"
    return {
        "bot_message": bot_message,
        "action": "open_mail",
        "mailto_url": mailto_url,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Faculty → Student mailto
# ──────────────────────────────────────────────────────────────────────────────

def extract_student_name_from_query(query: str) -> str:
    """
    Extract the student name from a faculty's email compose request.
    Looks for patterns like: 'send mail to Rahul', 'email Priya about...',
    'write to Arjun', 'message Rahul Kumar'
    """
    patterns = [
        r"(?:send\s+(?:mail|email|message)|email|mail|write\s+to|message)\s+(?:to\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)",
        r"(?:to|for)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)",
    ]
    for p in patterns:
        m = re.search(p, query, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return ""


def build_faculty_mailto(faculty_name: str, faculty_id: str,
                         student_email: str, student_name: str,
                         subject: str, body: str) -> str:
    """Build a faculty→student pre-filled mailto link."""
    return (
        f"mailto:{quote(student_email)}"
        f"?subject={quote(subject)}"
        f"&body={quote(body)}"
    )


async def prepare_faculty_mailto_response(db, query: str, faculty_id: str):
    """
    Given a faculty's chat message, return a mailto action dict:
      { "bot_message": str, "action": "open_mail", "mailto_url": str }
    Faculty says: 'Send mail to Rahul about attendance' → opens mail
    app addressed to Rahul's email with auto-generated content.
    """
    from models.database import StudentProfile, User, FacultyProfile

    # ── Get faculty info ─────────────────────────────────────────────────────
    faculty_profile = db.query(FacultyProfile).filter(
        FacultyProfile.faculty_id == faculty_id
    ).first()
    if not faculty_profile:
        return "I couldn't find your faculty profile to compose the email."

    faculty_user = db.query(User).filter(
        User.id == faculty_profile.user_id
    ).first()
    if not faculty_user:
        return "I couldn't retrieve your user information."

    faculty_name = faculty_user.full_name

    # ── Resolve intended recipient ──────────────────────────────────────────
    custom_email = extract_email_address(query)
    
    if custom_email:
        student_email = custom_email
        target_name = "Sir/Madam"
        department = ""
        semester = ""
        student_id = ""
    else:
        student_name_hint = extract_student_name_from_query(query)
        if not student_name_hint:
            return (
                "Please mention the student's name or an email address. "
                "For example: *'Send mail to Rahul about attendance'* or *'Send mail to xyz@gmail.com'*"
            )
    
        # Search by name (case-insensitive partial match)
        student_user = db.query(User).filter(
            User.role == "student",
            User.full_name.ilike(f"%{student_name_hint}%")
        ).first()
    
        if not student_user:
            return (
                f"I couldn't find a student named '{student_name_hint}'. "
                "Please check the name and try again."
            )
    
        student_email = student_user.email
        if not student_email:
            return f"No email found for {student_user.full_name}."
            
        target_name = student_user.full_name
    
        # ── Get student profile for context ─────────────────────────────────────
        student_profile = db.query(StudentProfile).filter(
            StudentProfile.user_id == student_user.id
        ).first()
        department = student_profile.department if student_profile else ""
        semester = str(student_profile.semester) if student_profile else ""
        student_id = student_profile.student_id if student_profile else ""

    # ── Detect email purpose and build body ─────────────────────────────────
    ql = query.lower()

    if any(k in ql for k in ["attendance", "absent", "shortage", "low attendance", "warning"]):
        topic = f"attendance warning — attendance has fallen below the required 75% threshold, consequences, and request to improve attendance"
        subject = f"Attendance Warning | {target_name}" + (f" | {student_id}" if student_id else "")
    elif any(k in ql for k in ["leave", "approved", "rejected", "declined"]):
        status = "approved" if "approv" in ql else "rejected"
        topic = f"leave request has been {status}"
        subject = f"Leave Request {status.title()} | {target_name}"
    else:
        # Extract the actual topic from the query
        topic = re.sub(
            r"^(?:send\s+(?:a\s+)?(?:mail|email|message)|email|mail|write\s+(?:a\s+)?(?:mail|email))\s+"
            r"(?:to\s+)?(?:[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+|[A-Za-z]+(?:\s+[A-Za-z]+)?)[,\s]*(?:about|regarding|asking|to\s+check\s+if|to\s+say|that|:)?\s*",
            "", query, flags=re.IGNORECASE
        ).strip() or query
        subject = f"Message from {faculty_name}"

    # ── Generate body using Gemini ─────────────────────────────────────────
    body = await generate_email_body_with_ai(
        sender_name=faculty_name,
        sender_id=faculty_id,
        sender_role="faculty",
        recipient_name=target_name,
        topic=topic,
        extra_context=f"Student Department: {department}, Semester: {semester}, Student ID: {student_id}" if department else ""
    )
    bot_message = (
        f"📧 **Email prepared!**\n\n"
        f"Subject: *{subject}*\n"
        f"Addressed to: *{student_email}*\n"
        f"Your mail app will open pre-filled — just review and hit **Send**. ✈️"
    )

    mailto_url = build_faculty_mailto(
        faculty_name=faculty_name,
        faculty_id=faculty_id,
        student_email=student_email,
        student_name=target_name,
        subject=subject,
        body=body,
    )

    return {
        "bot_message": bot_message,
        "action": "open_mail",
        "mailto_url": mailto_url,
    }
