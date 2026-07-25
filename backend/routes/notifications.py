from fastapi import APIRouter, Depends, HTTPException, Header, Query
from sqlalchemy.orm import Session
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import asyncio
import json

from models.database import get_db, Notification
from utils.jwt_utils import verify_token
from utils.sse_manager import sse_manager

router = APIRouter()

class NotificationBase(BaseModel):
    title: str
    message: str

class NotificationCreate(NotificationBase):
    user_id: int

class NotificationOut(NotificationBase):
    id: int
    created_at: datetime
    is_read: int
    
    class Config:
        from_attributes = True

def get_current_user_id(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
        
    return payload.get("user_id")

@router.get("/", response_model=List[NotificationOut])
def get_notifications(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    """Get all notifications for the current user"""
    notifications = db.query(Notification).filter(
        Notification.user_id == user_id
    ).order_by(Notification.created_at.desc()).all()
    return notifications

@router.put("/{notification_id}/read")
def mark_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    """Mark a notification as read"""
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == user_id
    ).first()
    
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
        
    notification.is_read = 1
    db.commit()
    return {"status": "success"}

@router.put("/read-all")
def mark_all_as_read(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    """Mark all unread notifications for the current user as read."""
    db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.is_read == 0
    ).update({"is_read": 1})
    db.commit()
    return {"status": "success"}



@router.put("/read-by-type")
def mark_by_type_as_read(
    type: str,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    """Mark unread notifications whose title contains a keyword as read."""
    db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.is_read == 0,
        Notification.title.ilike(f"%{type}%")
    ).update({"is_read": 1}, synchronize_session=False)
    db.commit()
    return {"status": "success"}

@router.post("/", response_model=NotificationOut)
def create_notification(
    notification: NotificationCreate,
    db: Session = Depends(get_db)
    # In a real app, this might be restricted to admin only
):
    """Create a new notification (System/Admin)"""
    new_notification = Notification(
        user_id=notification.user_id,
        title=notification.title,
        message=notification.message,
        is_read=0
    )
    db.add(new_notification)
    db.commit()
    db.refresh(new_notification)
    
    # Broadcast to connected browser tabs
    sse_manager.push(
        notification.user_id, 
        "new_notification", 
        {"id": new_notification.id, "title": new_notification.title, "message": new_notification.message}
    )
    
    return new_notification


@router.get("/stream")
async def stream_notifications(token: str = Query(...)):
    """
    Server-Sent Events endpoint.
    Frontend connects via EventSource(/notifications/stream?token=...).
    """
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
        
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")


    async def event_generator():
        queue = sse_manager.connect(user_id)
        try:
            while True:
                # Use asyncio.wait_for to send a heartbeat ping every 25 seconds
                # This prevents proxies/firewalls from dropping the idle connection.
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield payload
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        except asyncio.CancelledError:
            pass  # Client disconnected
        finally:
            sse_manager.disconnect(user_id, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
