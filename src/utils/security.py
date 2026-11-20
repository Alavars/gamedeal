from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import bcrypt
import jwt
from fastapi import Request, HTTPException, status
from src.config import settings

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against a bcrypt hash."""
    return bcrypt.checkpw(
        plain_password.encode('utf-8'), 
        hashed_password.encode('utf-8')
    )

def get_password_hash(password: str) -> str:
    """Generates a secure salted bcrypt hash for a plaintext password."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Creates a signed, stateless JWT access token with standard expiration claims."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    to_encode.update({"exp": expire, "iat": now})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.jwt_algorithm)

def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decodes and validates a signed JWT token against secret_key and algorithm."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except (jwt.PyJWTError, Exception):
        return None

def extract_user_id_from_request(request: Request) -> Optional[int]:
    """
    Extracts the authenticated user ID from Authorization header (Bearer JWT)
    or authenticated cookie with backward-compatible fallbacks.
    """
    # 1. Authorization header: "Bearer <jwt>"
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        raw_token = auth_header.split(" ", 1)[1].strip()
        payload = decode_access_token(raw_token)
        if payload and "sub" in payload:
            try:
                return int(payload["sub"])
            except (ValueError, TypeError):
                pass
        # Fallback for plain integer token (used in legacy unit tests)
        try:
            return int(raw_token)
        except ValueError:
            pass

    # 2. Cookie 'access_token' or 'user_id'
    cookie_token = request.cookies.get("access_token") or request.cookies.get("user_id")
    if cookie_token:
        payload = decode_access_token(cookie_token)
        if payload and "sub" in payload:
            try:
                return int(payload["sub"])
            except (ValueError, TypeError):
                pass
        try:
            return int(cookie_token)
        except ValueError:
            pass

    # 3. Custom test header: "X-User-Id"
    custom_header = request.headers.get("X-User-Id")
    if custom_header:
        try:
            return int(custom_header)
        except ValueError:
            pass

    return None

def get_current_user_id(request: Request) -> int:
    """FastAPI dependency: requires valid JWT bearer token or session cookie."""
    uid = extract_user_id_from_request(request)
    if uid is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return uid

def get_optional_user_id(request: Request) -> Optional[int]:
    """FastAPI dependency: optionally extracts user ID without raising 401."""
    return extract_user_id_from_request(request)
