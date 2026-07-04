"""
auth.py
-------
Handles everything related to authentication and authorization:
1. Password hashing (bcrypt) - we NEVER store plain-text passwords.
2. JWT creation/decoding - a signed token proves "this user logged in
   successfully" without the server needing to store session state.
3. FastAPI dependencies (get_current_user, require_admin) that routes.py
   uses to protect endpoints.

Interview concept: JWT (JSON Web Token) is a self-contained, signed string.
The server can verify it wasn't tampered with (using JWT_SECRET_KEY) without
needing a database lookup for every single request - that's what makes JWT
auth "stateless" and scalable.
"""

import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, UserRole

# HTTPBearer expects the client to send: Authorization: Bearer <token>
# auto_error=True means FastAPI automatically returns 401 if the header is missing.
bearer_scheme = HTTPBearer(auto_error=True)


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------
def hash_password(plain_password: str) -> str:
    """Hashes a password with bcrypt (includes a random salt automatically)."""
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Checks a plain-text password against the stored bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


# ---------------------------------------------------------------------------
# JWT creation
# ---------------------------------------------------------------------------
def create_access_token(user_id: uuid.UUID, role: UserRole) -> str:
    """
    Builds a signed JWT containing:
    - sub (subject): the user's id, as a string (JWT spec requires string claims)
    - role: so we can check permissions WITHOUT hitting the database every request
    - exp: expiration timestamp - after this, the token is rejected automatically
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "role": role.value,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """
    Verifies the token's signature and expiration.
    Raises jwt exceptions (ExpiredSignatureError, InvalidTokenError) if invalid -
    the caller (get_current_user) turns those into a proper 401 HTTP response.
    """
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])


# ---------------------------------------------------------------------------
# FastAPI dependencies - used in routes.py as: current_user: User = Depends(get_current_user)
# ---------------------------------------------------------------------------
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Runs on every protected route. Extracts the Bearer token, decodes it,
    looks up the real User row (so we always have fresh data, e.g. if role changed),
    and returns it. FastAPI injects the result directly into the route function.
    """
    token = credentials.credentials
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    user = db.get(User, uuid.UUID(user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer exists")
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """
    A stricter dependency that first runs get_current_user, then checks the role.
    Routes that only support staff should access use this instead of get_current_user.
    """
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action requires admin (support team) privileges",
        )
    return current_user
