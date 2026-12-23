from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from models.database import get_db, User, StudentProfile, FacultyProfile
from services.auth_service import authenticate_user
from utils.jwt_utils import create_access_token

router = APIRouter()

class LoginRequest(BaseModel):
    username: str
    password: str
    role: Literal["student", "faculty"] | None = None

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    user: dict

@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    """
    Login endpoint for both students and faculty.
    Returns JWT token and user information.
    """
    # Authenticate user
    user = authenticate_user(db, request.username, request.password)
    
    if not user or (request.role is not None and request.role != user.role):
        raise HTTPException(status_code=401, detail="Check the selected role, username and password.")
    
    # Get profile information
    profile_id = None
    if user.role == "student":
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        if profile:
            profile_id = profile.student_id
    elif user.role == "faculty":
        profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == user.id).first()
        if profile:
            profile_id = profile.faculty_id
    
    # Create access token
    token_data = {
        "user_id": user.id,
        "username": user.username,
        "role": user.role,
        "profile_id": profile_id
    }
    access_token = create_access_token(token_data)
    
    # Return response
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user={
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "profile_id": profile_id
        }
    )
