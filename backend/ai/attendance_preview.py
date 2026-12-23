"""Render proposed changes without exposing serialized workflow records."""
from datetime import date
import re
from models.database import User, Subject, StudentProfile
from services.access import attendance_roster, courses, profile_for


def attendance_preview(db, uid, data):
    code = data["subject_code"]
    subject = courses(db, profile_for(db, uid, "faculty")).filter(Subject.subject_code == code).first()
    if not subject:
        return "This subject is no longer assigned to you. Reply cancel."
    rows = attendance_roster(db, uid, code).join(User, User.id == StudentProfile.user_id)
    names = {sid: f"{name} ({sid})" for sid, name in
             rows.with_entities(StudentProfile.student_id, User.full_name)}
    lines = ["**Review attendance**", f"{subject.subject_name} ({code})"]
    if "records" in data:
        records = data["records"]
        lines.append(date.fromisoformat(data["date"]).strftime("%d %B %Y"))
        for status, label in [(True, "Present"), (False, "Absent")]:
            group = [names.get(r["student_id"], r["student_id"]) for r in records if r["present"] is status]
            lines.append(f"**{label} ({len(group)})**" + (" — " + ", ".join(group) if group else ""))
    else:
        lines.append(names.get(data["student_id"], data["student_id"]))
        attended, total = data["attended_classes"], data["total_classes"]
        lines.append(f"Updated attendance — {attended} of {total} classes ({100*attended/total:.1f}%)")
    lines.append("Reply **confirm** to save or **cancel** to discard.")
    return "\n".join(lines)


def display_message(db, claims, msg):
    """Render pre-upgrade session previews in history without rewriting stored messages."""
    text = msg.message
    if (claims["role"] != "faculty" or msg.role != "assistant"
            or not text.startswith("Review update attendance\nsubject code — ")):
        return text
    lines = text.splitlines()
    if len(lines) != 5 or not lines[3].startswith("records — "):
        return text
    records = [{"student_id": sid, "present": flag == "True"} for sid, flag in
               re.findall(r"\{'student_id': '([^']+)', 'present': (True|False)\}", lines[3])]
    try:
        if records and lines[3] == f"records — {records}":
            return attendance_preview(db, claims["user_id"], {
                "subject_code": lines[1].removeprefix("subject code — "),
                "date": lines[2].removeprefix("date — "), "records": records})
    except ValueError:
        pass
    return text
