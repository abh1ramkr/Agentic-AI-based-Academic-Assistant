from sqlalchemy.orm import Session
from models.database import SessionLocal, Notification, User

def add_test_notification():
    db: Session = SessionLocal()
    try:
        # Get the first user (usually the student from seed data)
        user = db.query(User).filter(User.role == "student").first()
        if not user:
            print("No student user found. Please run seed_db.py first.")
            return

        print(f"Adding notification for user: {user.username} (ID: {user.id})")
        
        notification = Notification(
            user_id=user.id,
            title="Test Notification 🔔",
            message="This is a test notification to verify the new feature works!",
            is_read=0
        )
        db.add(notification)
        db.commit()
        print("Success! Notification added.")
        print("Now check the notification bell on the Student Dashboard.")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    add_test_notification()
