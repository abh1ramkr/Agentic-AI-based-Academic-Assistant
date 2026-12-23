"""Collect faculty posts without interpreting their content as further commands."""
from datetime import date, timedelta
import re

from services.access import attendance_roster, courses

POSTS = {"create_assignment", "create_announcement"}
SKIP = {"skip", "none", "no", "no deadline", "no date"}


def post_date(value):
    value = value.strip().lower()
    if value in SKIP:
        return None
    if value in ("today", "tomorrow"):
        return date.today() + timedelta(days=int(value == "tomorrow"))
    return date.fromisoformat(value)


def next_field(ctx, kind, previous, offered):
    """Return normalized draft fields, subject options and the next question."""
    subjects = sorted(courses(ctx.db, ctx.profile), key=lambda s: s.subject_code)
    if not subjects:
        return [], [], "You have no assigned subjects."
    codes = [s.subject_code for s in subjects]
    answer = ctx.query.strip()
    assignment = kind == "create_assignment"
    if not previous or offered:
        code = None
        if offered:
            if re.fullmatch(r"[0-9]{1,3}", answer) and 1 <= int(answer) <= len(offered):
                code = offered[int(answer)-1]
            else:
                matches = [s.subject_code for s in subjects if answer.casefold() in
                           (s.subject_name.casefold(), s.subject_code.casefold())]
                if len(matches) == 1:
                    code = matches[0]
        if code not in codes:
            menu = [f"{i}. {s.subject_name}" for i, s in enumerate(subjects, 1)]
            return [kind], codes, "\n".join(["Which subject is this for?", *menu,
                                             "Reply with a number or subject name, or type cancel."])
        prompt = "What is the assignment title?" if assignment else "What should the announcement say?"
        return [kind, code], [], prompt
    if len(previous) < 2 or previous[1] not in codes:
        return [], [], "The selected subject is unavailable. Please start again."
    if assignment and len(previous) == 2:
        return previous+[answer], [], "What should students do? Enter instructions or type skip."
    if len(previous) == (3 if assignment else 2):
        label = "assignment deadline" if assignment else "event date"
        return previous+[answer], [], f"What is the {label}? Reply today, tomorrow, YYYY-MM-DD or skip."
    try:
        day = post_date(answer)
        if day and day < date.today():
            raise ValueError
    except (ValueError, OverflowError):
        return previous, [], "Enter today, tomorrow, a valid future date (YYYY-MM-DD), or skip."
    return previous+[day.isoformat() if day else "skip"], [], None


def post_data(ctx, kind, parts):
    """Resolve the audience again at commit so a changed roster invalidates review."""
    if len(parts) != (5 if kind == "create_assignment" else 4):
        return "Please start a new post."
    subject = next((s for s in courses(ctx.db, ctx.profile) if s.subject_code == parts[1]), None)
    if not subject:
        return "The subject is no longer assigned to you."
    recipients = sorted(sp.user_id for sp in attendance_roster(ctx.db, ctx.uid, parts[1]))
    if not recipients:
        return "No students are enrolled. No post was created."
    day = post_date(parts[-1])
    if day and day < date.today():
        return "The date has passed. Please start again."
    fields = {"subject_code": parts[1]}
    if kind == "create_assignment":
        fields.update(title=parts[2], description="" if parts[3].lower() in SKIP else parts[3],
                      deadline=day.isoformat() if day else None)
    else:
        fields.update(message=parts[2], event_date=day.isoformat() if day else None)
    return {"fields": fields, "subject": subject.subject_name, "recipients": recipients}


def preview_post(data):
    fields = data["fields"]
    lines = ["**Assignment preview**" if "title" in fields else "**Announcement preview**",
             f"**Subject** — {data['subject']} ({fields['subject_code']})",
             f"**Enrolled students** — {len(data['recipients'])}"]
    for key, label in [("title","Title"), ("description","Instructions"), ("message","Message"),
                       ("deadline","Deadline"), ("event_date","Event date")]:
        if key in fields:
            lines.append(f"**{label}** — {fields[key] or 'None'}")
    return "\n".join(lines+["Reply **confirm** to publish and notify students, or **cancel** to discard."])
