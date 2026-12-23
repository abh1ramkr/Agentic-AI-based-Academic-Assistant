from hashlib import sha256
from uuid import uuid4
from datetime import datetime, timedelta
from jose import JWTError, jwt
from config import settings

# Prevent tokens issued against another roster from matching reused user IDs.
ROSTER = sha256(settings.DATABASE_URL.encode()).hexdigest()


def create_access_token(data: dict):
    """Create JWT access token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "jti": uuid4().hex, "roster": ROSTER})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def verify_token(token: str):
    """Verify JWT token"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload if payload.get("roster") == ROSTER else None
    except JWTError:
        return None
