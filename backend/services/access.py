"""Resource policies shared between HTTP and graph execution."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from models.database import (User, FacultyProfile, StudentProfile, Subject,
                             FacultySubjectMapping, Attendance)


def profile_for(db: Session, uid: int, role: str):
    user = db.get(User, uid)
    if not user or user.role != role or role not in {"student", "faculty"}:
        raise HTTPException(403, "Account unavailable")
    model = FacultyProfile if role == "faculty" else StudentProfile
    profile = db.query(model).filter_by(user_id=uid).one_or_none()
    if not profile or not (profile.department or "").strip():
        raise HTTPException(403, "Academic profile unavailable")
    return profile


def departmental(db, model, uid):
    faculty = profile_for(db, uid, "faculty")
    return db.query(model).join(StudentProfile, StudentProfile.student_id == model.student_id).filter(
        StudentProfile.department == faculty.department)


def reviewers(db, profile):
    return db.query(User).join(FacultyProfile, FacultyProfile.user_id == User.id).filter(
        User.role == "faculty", FacultyProfile.department == profile.department).all()


def courses(db, profile):
    query = db.query(Subject).filter_by(department=profile.department)
    if isinstance(profile, FacultyProfile):
        return query.join(FacultySubjectMapping).filter(
            FacultySubjectMapping.faculty_id == profile.faculty_id).distinct()
    enrolled = db.query(Attendance.subject_code).filter_by(student_id=profile.student_id)
    return query.filter(Subject.semester == profile.semester, Subject.subject_code.in_(enrolled))


def roster(db, uid, code=None):
    faculty = profile_for(db, uid, "faculty")
    if code is not None and not code.strip():
        raise HTTPException(422, "Missing subject")
    subjects = courses(db, faculty)
    if code:
        subjects = subjects.filter(Subject.subject_code == code)
    semesters = {s.semester for s in subjects if s.semester is not None}
    if not semesters:
        raise HTTPException(403, "No assigned course in scope")
    return db.query(StudentProfile).filter(StudentProfile.department == faculty.department,
                                            StudentProfile.semester.in_(semesters))


def attendance_roster(db, uid, code):
    """Attendance is the student-to-subject link in the current schema."""
    enrolled = db.query(Attendance.student_id).filter(Attendance.subject_code == code)
    return roster(db, uid, code).filter(StudentProfile.student_id.in_(enrolled))


def check_roster(db, uid, code, ids):
    if not code.strip() or not ids or len(set(ids)) != len(ids):
        raise HTTPException(422, "Provide a subject and unique students")
    if attendance_roster(db, uid, code).filter(StudentProfile.student_id.in_(ids)).count() != len(ids):
        raise HTTPException(403, "Outside assigned roster")


def decide(db, model, uid, record_id, status):
    """Compare and set so competing reviewers cannot both succeed."""
    from models.database import Certificate
    previous = "pending"
    if status == "issued" and model is Certificate:
        previous = "approved"
    elif status not in ("approved", "rejected"):
        raise HTTPException(422, "Invalid decision")
    record = departmental(db, model, uid).filter(model.id == record_id).first()
    if not record:
        raise HTTPException(404, "Request unavailable")
    changed = db.query(model).filter_by(id=record_id, status=previous).update(
        {"status": status}, synchronize_session=False)
    if changed != 1:
        raise HTTPException(409, "Request status changed")
    db.refresh(record)
    return record


def check_assignment(db, claims, assignment):
    profile = profile_for(db, claims["user_id"], claims["role"])
    if claims["role"] == "faculty":
        allowed = assignment.faculty_id == claims["user_id"]
    else:
        allowed = courses(db, profile).filter(Subject.subject_code == assignment.subject_code).first()
    if not allowed:
        raise HTTPException(403, "Assignment unavailable")
