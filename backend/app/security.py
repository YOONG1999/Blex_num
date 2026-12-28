import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import Request, Response
from sqlalchemy.orm import Session
from .config import settings
from .models import VisitorSession

def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def get_or_create_session(request: Request, response: Response, db: Session):
    raw = request.cookies.get(settings.session_cookie)
    current = None
    if raw:
        current = db.query(VisitorSession).filter(
            VisitorSession.token_hash == digest(raw),
            VisitorSession.expires_at > datetime.now(timezone.utc)
        ).first()
    if current:
        return current
    raw = secrets.token_urlsafe(48)
    current = VisitorSession(
        token_hash=digest(raw),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.session_days)
    )
    db.add(current)
    db.commit()
    db.refresh(current)
    response.set_cookie(
        settings.session_cookie,
        raw,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/"
    )
    return current
