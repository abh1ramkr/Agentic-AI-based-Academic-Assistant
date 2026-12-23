"""Request-scoped LangChain tools. Identity and DB are never tool arguments."""
import asyncio
import re
from dataclasses import dataclass
from fastapi import BackgroundTasks, HTTPException
from langchain.tools import tool
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from ai.model import generate
from models.database import (Assignment, Announcement, Attendance, Certificate, ExamResult,
                             FacultyProfile, FacultySubjectMapping, LeaveRequest, Notification,
                             Subject, User)
from services import student_service, faculty_service
from services.access import courses, departmental, profile_for, roster
from utils import formatters, mailto_utils
from agents.agent_executor import handle_help_response


@dataclass
class Context:
    db: Session
    claims: dict
    tasks: BackgroundTasks
    query: str

    @property
    def role(self):
        return self.claims["role"]

    @property
    def uid(self):
        return self.claims["user_id"]

    @property
    def profile(self):
        profile = profile_for(self.db, self.uid, self.role)
        key = profile.student_id if self.role == "student" else profile.faculty_id
        if key != self.claims.get("profile_id"):
            raise HTTPException(403, "Please sign in again")
        return profile


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bot_message: str = Field(min_length=1, max_length=100000)
    action: str | None = None
    mailto_url: str | None = None
    data: dict | None = None


class NoArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


def mentioned(text: str, value: str) -> bool:
    return bool(value and re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", text, re.I))


def subject_codes(ctx, text):
    return [s.subject_code for s in courses(ctx.db, ctx.profile)
            if mentioned(text, s.subject_code) or mentioned(text, s.subject_name)]


def pending(ctx):
    items = []
    for kind, model in [("leave", LeaveRequest), ("certificate", Certificate)]:
        rows = departmental(ctx.db, model, ctx.uid).filter(model.status == "pending").order_by(model.id)
        for row in rows:
            description = (f"{row.leave_type} {row.date} — {row.reason}" if kind == "leave"
                           else row.certificate_name)
            items.append(dict(kind=kind, id=row.id, student=row.student_id, detail=description))
    return items


def student_report(ctx, name, code):
    sid = ctx.profile.student_id
    if name == "profile":
        return formatters.format_student_info(student_service.get_student_info(ctx.db, sid))
    attendance = student_service.get_attendance(ctx.db, sid) if name != "performance" else {}
    marks = student_service.analyze_performance(ctx.db, sid) if name != "attendance" else {}
    for result in [attendance, marks]:
        if code and "subjects" in result:
            rows = [s for s in result["subjects"] if s["code"] == code]
            result.update(filtered=True, subjects=rows)
            if rows:
                result["overall_percentage"] = rows[0]["percentage"]
            else:
                result["message"] = f"No matching records for {code}."
    if name == "attendance":
        return formatters.format_attendance_response(attendance)
    if name == "performance":
        return formatters.format_performance_response(marks)
    tips = [f"{r['name']} — attend the next {r['classes_needed_for_75']} classes to reach 75%."
            for r in attendance.get("subjects", []) if r["classes_needed_for_75"]]
    if marks.get("subjects"):
        lowest = min(marks["subjects"], key=lambda r: r["percentage"])
        tips.append(f"Start revision with {lowest['name']} ({lowest['percentage']:.1f}%). "
                    "Review errors and practice a past paper.")
    return "\n".join(tips) or "No additional risks identified from the available records."


def faculty_report(ctx, name, code):
    db = ctx.db
    if name == "profile":
        return formatters.format_faculty_info(faculty_service.get_faculty_info(db, ctx.profile.faculty_id))
    lines = []
    for subject in courses(db, ctx.profile):
        sc = subject.subject_code
        if code and sc != code:
            continue
        students = roster(db, ctx.uid, sc).all()
        selected = [s for s in students if mentioned(ctx.query, s.student_id) or
                    mentioned(ctx.query, db.get(User, s.user_id).full_name)]
        for sp in selected or students:
            sid = sp.student_id
            person = f"{db.get(User, sp.user_id).full_name} ({sid}) · {sc}"
            if name == "student_info":
                lines.append(person)
            elif name == "performance":
                for row in db.query(ExamResult).filter_by(student_id=sid, subject_code=sc):
                    lines.append(f"{person} · {row.exam_type} {row.marks_obtained}/{row.total_marks}")
            else:
                row = db.query(Attendance).filter_by(student_id=sid, subject_code=sc).first()
                if row and (name != "low_attendance" or row.percentage < 75):
                    lines.append(f"{person} · {row.percentage:.1f}%")
    return "\n".join(lines) or "No matching records in your assigned classes."


def lookup(ctx, name, code, choices):
    db, profile = ctx.db, ctx.profile
    student = ctx.role == "student"
    if name == "help":
        return handle_help_response(ctx.role)
    if name == "timetable":
        return "Class times are unavailable. Ask for subjects, assignments or announcements."
    if name == "compose_email":
        prepare = (mailto_utils.prepare_mailto_response if student
                   else mailto_utils.prepare_faculty_mailto_response)
        return asyncio.run(prepare(db, ctx.query, ctx.claims["profile_id"]))
    if name == "draft_assignment":
        draft = generate("Draft an assignment description only.", ctx.query)
        return dict(action="draft_assignment", bot_message="Review the assignment before posting.",
                    data=dict(subject_code=code or "", title=ctx.query[:100], description=draft))
    if name == "notifications":
        rows = db.query(Notification).filter_by(user_id=ctx.uid).order_by(Notification.id.desc()).limit(20)
        return "\n".join(f"{r.title} — {r.message}" for r in rows) or "No notifications."
    if name == "pending_requests":
        if student:
            rows = [f"{kind} #{r.id} — {r.status}" for kind, model in
                    [("Leave", LeaveRequest), ("Certificate", Certificate)]
                    for r in db.query(model).filter_by(student_id=profile.student_id)]
            return "\n".join(rows) or "No requests."
        choices.extend(pending(ctx))
        return "\n".join(f"{i}. {r['kind']} #{r['id']} · {r['student']} · {r['detail']}"
                         for i, r in enumerate(choices, 1)) or "No pending requests."
    if name == "subjects":
        sem = re.search(r"\bsem(?:ester)?\s*(\d+)", ctx.query, re.I)
        rows = courses(db, profile)
        if student and sem:
            rows = db.query(Subject).filter_by(department=profile.department, semester=int(sem[1]))
        return "\n".join(f"{r.subject_code} — {r.subject_name}" for r in rows) or "No subjects."
    if name in ("hod", "faculty"):
        rows = db.query(User).join(FacultyProfile).filter(FacultyProfile.department == profile.department)
        if name == "hod":
            rows = rows.filter(FacultyProfile.designation.ilike("%hod%") |
                               FacultyProfile.designation.ilike("%head%"))
        elif code:
            rows = rows.join(FacultySubjectMapping).filter(FacultySubjectMapping.subject_code == code)
        return "\n".join(r.full_name for r in rows) or "No matching faculty."
    if name in ("assignments", "announcements"):
        model = Assignment if name == "assignments" else Announcement
        rows = db.query(model).filter(model.subject_code.in_([s.subject_code for s in courses(db, profile)]))
        if not student:
            rows = rows.filter_by(faculty_id=ctx.uid)
        if code:
            rows = rows.filter_by(subject_code=code)
        return "\n".join(f"{r.subject_code} — {r.title} {r.deadline or ''}" if model is Assignment
                         else f"{r.subject_code} — {r.message} {r.event_date or ''}"
                         for r in rows.order_by(model.id.desc()).limit(30)) or f"No {name}."
    return (student_report if student else faculty_report)(ctx, name, code)


COMMON = {"help", "profile", "subjects", "attendance", "performance", "notifications",
          "assignments", "announcements", "pending_requests", "timetable", "compose_email"}
READS = {"student": COMMON | {"faculty", "hod", "recommendation"},
         "faculty": COMMON | {"student_info", "low_attendance", "draft_assignment"}}


def read_tool(ctx: Context, name: str, code: str | None, choices: list):
    if name not in READS[ctx.role]:
        raise HTTPException(403, "Unavailable operation")

    @tool(name, args_schema=NoArgs, description=f"Read authorized {name} for the signed-in account.")
    def run() -> dict:
        value = lookup(ctx, name, code, choices)
        reply = Reply(bot_message=value) if isinstance(value, str) else Reply.model_validate(value)
        return reply.model_dump(exclude_none=True)

    return run
