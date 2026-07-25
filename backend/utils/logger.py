from datetime import datetime
from models.database import AgentLog, get_db

def log_agent_action(user_id: int, query: str, intent: str, response: str):
    """Log agent interactions to database"""
    db = next(get_db())
    try:
        log_entry = AgentLog(
            user_id=user_id,
            query=query,
            intent=intent,
            response=response,
            timestamp=datetime.utcnow()
        )
        db.add(log_entry)
        db.commit()
    except Exception as e:
        print(f"Error logging agent action: {e}")
        db.rollback()
    finally:
        db.close()
