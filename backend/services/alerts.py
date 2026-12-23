"""Persist paired inbox/chat entries and announce only committed rows."""
from models.database import Notification, ChatHistory
from utils.sse_manager import sse_manager


def deliver(db, notifications, *, action: str | None = None):
    """Commit the caller's business transaction together with its alerts."""
    pairs = []
    for notification in notifications:
        chat = ChatHistory(user_id=notification.user_id, role="assistant", action=action,
                           message=f"**{notification.title}**\n{notification.message}")
        db.add_all([notification, chat])
        pairs.append((notification, chat))
    db.flush()
    events = [(n.user_id, dict(id=n.id, title=n.title, message=n.message),
               dict(id=m.id, role=m.role, action=m.action, message=m.message,
                    timestamp=m.timestamp.isoformat(), is_alert=True)) for n, m in pairs]
    db.commit()
    for uid, bell, message in events:
        sse_manager.push(uid, "new_notification", bell)
        sse_manager.push(uid, "new_chat_message", message)
