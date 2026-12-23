import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # OpenAI Configuration
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    
    # Gemini Configuration
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "")
    AI_CHECKPOINT_PATH = os.getenv("AI_CHECKPOINT_PATH", "workflows.sqlite")
    AI_REQUEST_TIMEOUT_SECONDS = int(os.getenv("AI_REQUEST_TIMEOUT_SECONDS", "30"))
    AI_MAX_RETRIES = int(os.getenv("AI_MAX_RETRIES", "2"))
    AI_HISTORY_LIMIT = int(os.getenv("AI_HISTORY_LIMIT", "10"))
    AI_CONFIRM_SECONDS = int(os.getenv("AI_CONFIRM_SECONDS", "900"))
    
    # Groq Configuration
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    
    # Database Configuration
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./academic_assistant.db")
    
    # JWT Configuration
    SECRET_KEY = os.environ["SECRET_KEY"]
    if not SECRET_KEY.strip():
        raise ValueError("Set SECRET_KEY in backend/.env")
    ALGORITHM = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours
    
    # CORS Configuration
    ALLOWED_ORIGINS = [
        "http://localhost:5173",  # Vite default port
        "http://localhost:5174",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:3000",
    ]

    # Email Service Configuration
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SENDER_EMAIL = os.getenv("SENDER_EMAIL", "academic_assistant@example.com")
    
    # Dummy Recipients for Demo
    HOD_EMAIL = "hod@college.edu"
    FACULTY_EMAIL = "faculty@college.edu"

settings = Settings()
