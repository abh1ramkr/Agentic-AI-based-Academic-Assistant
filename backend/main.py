from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import auth, chat, student, faculty, notifications, certificates, leaves, assignments, announcements
from models.database import init_db
from config import settings
from agents.reminder_agent import start_scheduler

# Initialize FastAPI app
app = FastAPI(
    title="Agentic AI Academic Assistant",
    description="AI-powered academic assistant for students and faculty",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    init_db()
    print("Database initialized successfully!")
    start_scheduler()

# Include routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(chat.router, prefix="/chat", tags=["Chat"])
app.include_router(student.router, prefix="/student", tags=["Student"])
app.include_router(faculty.router, prefix="/faculty", tags=["Faculty"])
app.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
app.include_router(certificates.router, prefix="/certificates", tags=["Certificates"])
app.include_router(leaves.router, prefix="/leaves", tags=["Leaves"])
app.include_router(assignments.router, prefix="/assignments", tags=["Assignments"])
app.include_router(announcements.router, prefix="/announcements", tags=["Announcements"])

@app.get("/")
def root():
    return {
        "message": "Agentic AI Academic Assistant API",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
