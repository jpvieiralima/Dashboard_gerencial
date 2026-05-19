import os
import logging
import time
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict
from jose import JWTError, jwt
import bcrypt
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Usuario

logger = logging.getLogger(__name__)

SECRET_KEY = os.getenv("JWT_SECRET", "")
if not SECRET_KEY:
    import warnings
    warnings.warn("JWT_SECRET not set! Using insecure default.", stacklevel=2)
    SECRET_KEY = "dashboard-secret-change-me-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 8

bearer_scheme = HTTPBearer()

# Simple in-memory rate limiter for login
_login_attempts: dict[str, list[float]] = defaultdict(list)
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300  # 5 minutes


def _check_rate_limit(username: str):
    now = time.time()
    attempts = _login_attempts[username]
    # Clean old attempts
    _login_attempts[username] = [t for t in attempts if now - t < LOGIN_WINDOW_SECONDS]
    if len(_login_attempts[username]) >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(
            status_code=429,
            detail="Muitas tentativas de login. Aguarde 5 minutos."
        )
    _login_attempts[username].append(now)


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def create_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode["exp"] = expire
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None


def login(db: Session, username: str, password: str) -> dict:
    _check_rate_limit(username)
    user = db.query(Usuario).filter_by(username=username, ativo=True).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Usuário ou senha inválidos")
    # Clear attempts on success
    _login_attempts.pop(username, None)
    token = create_token({"sub": str(user.id), "username": user.username, "role": user.role})
    return {
        "access_token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "nome": user.nome,
            "role": user.role,
            "mustChangePw": user.must_change_pw,
        }
    }


def require_auth(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Token inválido ou expirado")
    user = db.query(Usuario).filter_by(id=int(payload["sub"]), ativo=True).first()
    if not user:
        raise HTTPException(status_code=401, detail="Usuário não encontrado")
    return user
