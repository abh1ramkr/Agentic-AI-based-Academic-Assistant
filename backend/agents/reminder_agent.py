import logging
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta
from models.database import SessionLocal, Assignment, Announcement, Notification, StudentProfile, Subject, Attendance

logger = logging.getLogger(__name__)

def _get_student_user_ids(db, subject_code: str) -> set:
    """Find all student user_ids for a subject via semester match + attendance records."""
    user_ids = set()
    subject_details = db.query(Subject).filter(Subject.subject_code == subject_code).first()
    if subject_details:
        semester_students = db.query(StudentProfile).filter(
            StudentProfile.semester == subject_details.semester
        ).all()
        for s in semester_students:
            user_ids.add(s.user_id)
    # Also via attendance enrollment (handles semester mismatch)
    enrolled = db.query(Attendance).filter(Attendance.subject_code == subject_code).all()
    enrolled_ids = [e.student_id for e in enrolled]
    if enrolled_ids:
        profiles = db.query(StudentProfile).filter(StudentProfile.student_id.in_(enrolled_ids)).all()
        for p in profiles:
            user_ids.add(p.user_id)
    return user_ids

def check_assignment_deadlines():
    """Checks assignments and alerts students 3 days and 24 hours before deadline."""
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        assignments = db.query(Assignment).filter(Assignment.deadline > now).all()
        
        for assignment in assignments:
            time_left = assignment.deadline - now
            
            is_three_days = timedelta(hours=71) <= time_left <= timedelta(hours=72, minutes=5)
            is_one_day    = timedelta(hours=23) <= time_left <= timedelta(hours=24, minutes=5)
            
            if is_three_days or is_one_day:
                time_str = "in 3 days" if is_three_days else "tomorrow"
                student_ids = _get_student_user_ids(db, assignment.subject_code)
                for uid in student_ids:
                    notif = Notification(
                        user_id=uid,
                        title=f"Assignment Reminder: {assignment.subject_code}",
                        message=f"Reminder: Your **{assignment.title}** assignment is due {time_str}. Don't forget to submit!",
                        is_read=0
                    )
                    db.add(notif)
        db.commit()
    except Exception as e:
        logger.error(f"Error checking assignments: {e}")
    finally:
        db.close()

def check_announcement_events():
    """Checks announcements and alerts students 3 days and 24 hours before event."""
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        announcements = db.query(Announcement).filter(Announcement.event_date > now).all()
        
        for ann in announcements:
            time_left = ann.event_date - now
            
            is_three_days = timedelta(hours=71) <= time_left <= timedelta(hours=72, minutes=5)
            is_one_day    = timedelta(hours=23) <= time_left <= timedelta(hours=24, minutes=5)
            
            if is_three_days or is_one_day:
                time_str = "in 3 days" if is_three_days else "tomorrow"
                student_ids = _get_student_user_ids(db, ann.subject_code)
                for uid in student_ids:
                    notif = Notification(
                        user_id=uid,
                        title=f"Event Reminder: {ann.subject_code}",
                        message=f"Reminder: **{ann.message}** is happening {time_str}. Be prepared!",
                        is_read=0
                    )
                    db.add(notif)
        db.commit()
    except Exception as e:
        logger.error(f"Error checking announcements: {e}")
    finally:
        db.close()

def start_scheduler():
    scheduler = BackgroundScheduler()
    # Run hourly to catch the 3-day and 24-hour reminder windows
    scheduler.add_job(check_assignment_deadlines, 'interval', hours=1)
    scheduler.add_job(check_announcement_events, 'interval', hours=1)
    scheduler.start()
    logger.info("Background Reminder Scheduler started!")
