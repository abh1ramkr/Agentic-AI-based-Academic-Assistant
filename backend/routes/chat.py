from ai.attendance_preview import display_message
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from models.database import get_db, ChatHistory
from ai.graph import run, clear
from ai.tools import Context
from fastapi import BackgroundTasks
from pydantic import Field
import logging
from utils.jwt_utils import verify_token

router = APIRouter()

class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000, pattern=r'\S')

class ChatResponse(BaseModel):
    response: str
    intent: str
    action: Optional[str] = None        # e.g. "open_mail", "draft_assignment"
    action_data: Optional[dict] = None  # form data payloads
    mailto_url: Optional[str] = None    # pre-filled mailto: link
    user_message_id: Optional[int] = None
    bot_message_id: Optional[int] = None

class DeleteMessagesRequest(BaseModel):
    message_ids: List[int]

def get_current_user(authorization: Optional[str] = Header(None)):
    """Dependency to get current user from JWT token"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = authorization.replace("Bearer ", "")
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    return payload

@router.get("/history")
def get_chat_history(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Retrieve chat history for the logged-in user in chronological order."""
    user_id = current_user.get("user_id")
    messages = db.query(ChatHistory).filter(ChatHistory.user_id == user_id).order_by(ChatHistory.timestamp.asc()).all()
    
    return [
        {
            "id": msg.id,
            "role": msg.role,
            "message": display_message(db, current_user, msg),
            "timestamp": msg.timestamp,
            "action": msg.action,
            "mailto_url": msg.mailto_url
        }
        for msg in messages
    ]

@router.delete("/messages")
def delete_chat_messages(
    request: DeleteMessagesRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Delete specific messages by ID for the logged-in user."""
    user_id = current_user.get("user_id")
    
    db.query(ChatHistory).filter(
        ChatHistory.id.in_(request.message_ids),
        ChatHistory.user_id == user_id
    ).delete(synchronize_session=False)
    
    db.commit()
    clear(user_id)
    return {"status": "success", "detail": f"Deleted {len(request.message_ids)} messages"}

@router.delete("/clear")
def clear_chat_history(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Wipe all chat history for the logged-in user."""
    user_id = current_user.get("user_id")
    
    db.query(ChatHistory).filter(ChatHistory.user_id == user_id).delete(synchronize_session=False)
    db.commit()
    clear(user_id)
    return {"status": "success", "detail": "Chat history cleared"}

@router.post("/query", response_model=ChatResponse)
def chat_query(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Chat endpoint that processes user queries through the AI agent system.
    Requires authentication via JWT token.
    """
    try:
        # Extract user information from token
        user_id = current_user.get("user_id")
        role = current_user.get("role")
        profile_id = current_user.get("profile_id")
        
        if not all([user_id, role, profile_id]):
            raise HTTPException(status_code=400, detail="Invalid user information")
        
        # 1. Log the incoming User query to DB
        user_msg = ChatHistory(user_id=user_id, role='user', message=request.query)
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)

        intent, result = run(Context(db, current_user, background_tasks, request.query.strip()))
        bot_response_text = result["bot_message"]
        action = result.get("action")
        action_data = result.get("data")
        mailto_url = result.get("mailto_url")

        # 4. Log the Bot response to DB
        bot_msg = ChatHistory(
            user_id=user_id,
            role='assistant',
            message=bot_response_text,
            action=action,
            mailto_url=mailto_url
        )
        db.add(bot_msg)
        db.commit()
        db.refresh(bot_msg)

        # 5. Return JSON to frontend
        return ChatResponse(
            response=bot_response_text,
            intent=intent,
            action=action,
            action_data=action_data,
            mailto_url=mailto_url,
            user_message_id=user_msg.id,
            bot_message_id=bot_msg.id
        )
        
    except HTTPException:
        db.rollback()
        raise
    except Exception as error:
        db.rollback()
        logging.getLogger(__name__).error("chat_failed", extra={"error_type":type(error).__name__})
        raise HTTPException(500, "Unable to complete this request. Check status before retrying.")
