"""Deterministic collection, preview and execution. No provider calls on writes."""
from datetime import date
import hashlib
import json
import re
import time
from uuid import uuid4

from fastapi import HTTPException
from langchain.tools import tool
from sqlalchemy.exc import IntegrityError
from agents.agent_executor import _extract_cert_fields_deterministically, _extract_leave_fields_deterministically
from ai.tools import Context, NoArgs, Reply, mentioned, pending, subject_codes
from config import settings
from models.database import AIOperation, Attendance, StudentProfile, User
from ai.posts import POSTS, post_data
from routes import assignments, announcements, certificates, faculty, leaves, notifications
from services.access import attendance_roster, courses

WRITES = {"student": {"leave_request", "certificate", "read_notifications"},
          "faculty": {"approve_request", "update_attendance", "send_alerts",
                      "create_announcement", "create_assignment", "read_notifications"}}


def parse_day(text):
    iso = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    value = iso[0] if iso else _extract_leave_fields_deterministically(text)["date"]
    if value:
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None


def decision(ctx, text, choices):
    rows = pending(ctx)
    if re.search(r"\b(reject|deny)\b", text, re.I):
        status = "rejected"
    elif re.search(r"\b(approve|grant|accept|issue)\b", text, re.I):
        status = "issued" if mentioned(text, "issue") else "approved"
    else:
        return None
    ordinal = next((i for i, word in enumerate(("first", "second", "third", "fourth", "fifth"))
                    if mentioned(text, word)), None)
    index = re.search(r"(?:number|item|request)\s+(\d+)\b", text, re.I)
    if index and choices and not re.search("leave|certificate", text, re.I):
        ordinal = int(index[1]) - 1
    if ordinal is not None:
        if not 0 <= ordinal < len(choices) or choices[ordinal] not in rows:
            return None
        rows = [choices[ordinal]]
    else:
        kind = "certificate" if "cert" in text.lower() else "leave" if "leave" in text.lower() else ""
        match = re.search(r"\b(\d+)\b", text)
        rows = [r for r in rows if (not kind or kind == r["kind"]) and
                ((match and r["id"] == int(match[1])) or mentioned(text, r["student"]))]
    if len(rows) != 1 or status == "issued":
        return None
    return dict(**rows[0], status=status)


def attendance(ctx, text, code):
    people = [(s.student_id, ctx.db.get(User, s.user_id).full_name) for s in attendance_roster(ctx.db, ctx.uid, code)]
    matches = [sid for sid, name in people if mentioned(text, sid) or mentioned(text, name)]
    fraction = re.search(r"\b(\d+)\s*/\s*(\d+)\b", text)
    percent = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    if fraction or percent:
        if len(matches) != 1 or len(re.findall(r"%|/", text)) != 1:
            return None
        row = ctx.db.query(Attendance).filter_by(student_id=matches[0], subject_code=code).first()
        total = int(fraction[2]) if fraction else (row.total_classes if row else 0) or 100
        count = int(fraction[1]) if fraction else round(float(percent[1]) * total / 100)
        if not 0 <= count <= total or not 0 < total <= 100000 or (percent and float(percent[1]) > 100):
            return None
        return dict(subject_code=code, student_id=matches[0], total_classes=total, attended_classes=count)
    day = parse_day(text)
    if not day or not people or day > date.today().isoformat():
        return None
    bulk = re.search(r"\b(everyone|everybody|all)\b", text, re.I)
    if bulk:
        if not re.search(r"\bpresent\b", text, re.I) or re.search(r"\babsent\b", text, re.I):
            return None
        exceptions = re.split(r"\bexcept\b", text, flags=re.I)
        if len(exceptions) > 2 or (len(exceptions) == 1 and matches):
            return None
        if len(exceptions) == 2:
            rest = exceptions[1]
            if not matches:
                return None
            for subject in courses(ctx.db, ctx.profile):
                if subject.subject_code == code:
                    rest = re.sub(re.escape(subject.subject_name), "", rest, flags=re.I)
            for sid, name in people:
                if sid in matches:
                    for token in (sid, name):
                        if token:
                            rest = re.sub(r"(?<!\w)" + re.escape(token) + r"(?!\w)", "", rest, flags=re.I)
            rest = re.sub(r"\b(?:and|for|on|today|tomorrow|" + re.escape(code) + r"|\d{4}-\d\d-\d\d)\b", "", rest, flags=re.I)
            if re.search(r"\w", rest):
                return None
        records = [dict(student_id=s, present=s not in matches) for s, _ in people]
    else:
        if not matches:
            return None
        records = []
        for sid, name in people:
            if sid not in matches:
                continue
            pattern = rf"(?<!\w)(?:{re.escape(sid)}|{re.escape(name or sid)})\s+(?:is\s+)?(present|absent)\b"
            possible = re.findall(pattern, text, re.I)
            if not possible and len(matches) == 1:
                possible = re.findall(r"\b(present|absent)\b", text, re.I)
            if len(possible) != 1:
                return None
            records.append(dict(student_id=sid, present=possible[0].lower() == "present"))
    return dict(subject_code=code, date=day, records=records)


def collect(ctx: Context, kind: str, parts: list[str], choices: list):
    """Return a concrete proposal or a clarification. Never guess a write target."""
    if kind not in WRITES[ctx.role]:
        raise HTTPException(403, "Unauthorized")
    if kind in POSTS and parts[0] == kind:
        return post_data(ctx, kind, parts)
    text = " ".join(parts)
    if kind == "leave_request":
        category = _extract_leave_fields_deterministically(text)["leave_type"]
        day = parse_day(text)
        if not day:
            return "Which leave date? Use YYYY-MM-DD."
        reason = re.search(r"(?:because(?: of)?|due to|reason[: ]+)\s*(.+)", text, re.I)
        if not reason:
            reason = re.search(r"\bfor\s+(.+)", text, re.I)
        value = reason[1].strip() if reason else parts[-1] if len(parts) > 1 and not parse_day(parts[-1]) else ""
        if not value or parse_day(value) == day or len(value)>500:
            return "What is the reason? Reply with 'reason: ...'."
        return dict(leave_type=category or "Other", date=day, reason=value)
    if kind == "certificate":
        fields = _extract_cert_fields_deterministically(text)
        if not fields["certificate_type"]:
            return "Which certificate? For example, bonafide, transfer or conduct."
        return fields
    if kind == "approve_request":
        return decision(ctx, text, choices) or "Specify one pending request, e.g. approve leave #12, or cancel."
    if kind == "read_notifications":
        return {"scope": "all my notifications"}
    if kind == "send_alerts":
        return {"subjects": sorted(s.subject_code for s in courses(ctx.db, ctx.profile)),
                "scope": "Email students below 75% across my assigned courses"}
    codes = subject_codes(ctx, text)
    if len(codes) != 1:
        return "Choose one of your assigned subjects, or type cancel."
    code = codes[0]
    if kind == "create_announcement":
        return dict(subject_code=code, message=parts[0], event_date=parse_day(text))
    subject = next(row for row in courses(ctx.db, ctx.profile) if row.subject_code == code)
    if not parse_day(text) and not re.search(r"%|/", text):
        return f"**{subject.subject_name}** — Which class date? Reply **today** or enter YYYY-MM-DD."
    records = attendance(ctx, text, code)
    if records:
        return records
    students = attendance_roster(ctx.db, ctx.uid, code).order_by(StudentProfile.id).all()
    if not students:
        return "No students are enrolled in this subject. Type cancel to stop."
    names = [f"{sp.student_id} — {ctx.db.get(User, sp.user_id).full_name}" for sp in students]
    return "\n".join([f"**{subject.subject_name}** — Who was present?", *names,
                       f"Reply **all present**, **all present except {students[0].student_id}**, "
                       "or give each student's ID and status. Type **cancel** to stop."])


def proposal(kind, payload):
    return dict(kind=kind, payload=payload, id=uuid4().hex, expires=time.time()+settings.AI_CONFIRM_SECONDS)


def dispatch(ctx, kind, data):
    """Reuse the same validated operations as the HTTP endpoints."""
    db, uid = ctx.db, ctx.uid
    if kind == "leave_request":
        leaves.submit_leave_request(leaves.LeaveRequestCreate(**data), db, uid)
    elif kind == "certificate":
        certificates.request_certificate(certificates.CertificateRequestCreate(**data), db, uid)
    elif kind == "approve_request":
        if data["kind"] == "leave":
            leaves.update_leave_status(data["id"], leaves.StatusUpdate(status=data["status"]),
                                       ctx.tasks, db, uid, ctx.role)
        else:
            certificates.update_certificate_status(data["id"], certificates.StatusUpdate(status=data["status"]),
                                                   ctx.tasks, db, uid, ctx.role)
    elif kind == "update_attendance":
        if "records" in data:
            faculty.mark_session(faculty.MarkSessionRequest(**data), ctx.tasks, db, ctx.claims)
        else:
            faculty.update_attendance(faculty.AttendanceUpdate(**data), db, ctx.claims)
    elif kind == "read_notifications":
        notifications.mark_all_as_read(db, uid)
    elif kind == "send_alerts":
        faculty.send_attendance_alerts(ctx.tasks, db, ctx.claims)
    elif kind == "create_assignment":
        assignments.create_assignment(**data["fields"], file=None, db=db, current_user=ctx.claims)
    elif kind == "create_announcement":
        fields = data.get("fields", data)
        announcements.create_announcement(announcements.AnnouncementCreate(**fields), db, ctx.claims)
    else:
        raise HTTPException(403, "Unknown operation")


def execute(ctx, plan, parts, choices):
    db, kind, data = ctx.db, plan["kind"], plan["payload"]
    if kind not in WRITES[ctx.role]:
        raise HTTPException(403, "Unauthorized operation")
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    @tool(kind, args_schema=NoArgs, description="Apply this confirmed proposal once.")
    def apply() -> str:
        result = {"leave_request": "Leave request submitted for faculty review.",
                  "certificate": "Certificate request submitted for faculty review.",
                  "approve_request": f"Request {data.get('status')}.",
                  "update_attendance": "Attendance updated.",
                  "read_notifications": "Notifications marked as read.",
                  "send_alerts": "Attendance alert check queued. Email delivery is not guaranteed.",
                  "create_assignment": "Assignment published.",
                  "create_announcement": "Announcement published."}[kind]
        db.add(AIOperation(operation_id=plan["id"], user_id=ctx.uid, workflow_type=kind,
                           payload_hash=digest, result_reference=result))
        try:
            db.flush()  # reserve the unique ID before the shared operation commits
        except IntegrityError:
            db.rollback()
            old = db.get(AIOperation, plan["id"])
            if old and (old.user_id, old.workflow_type, old.payload_hash) == (ctx.uid, kind, digest):
                return old.result_reference
            raise
        db.expire_all()
        if time.time() > plan["expires"] or collect(ctx, kind, parts, choices) != data:
            db.rollback()
            return "This preview expired or changed. Please start again."
        dispatch(ctx, kind, data)
        db.commit()
        return result

    return Reply(bot_message=apply.invoke({})).bot_message
