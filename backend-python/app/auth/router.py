from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session
from app.database import get_db
from app.auth.dependencies import login, hash_password, require_auth
from app.models import Usuario
from collections import defaultdict
from datetime import datetime, timedelta
import threading

router = APIRouter(prefix="/auth", tags=["Auth"])

# Simple rate limiter for login
_login_attempts: dict[str, list[datetime]] = defaultdict(list)
_login_lock = threading.Lock()
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300


def _check_rate_limit(username: str):
    now = datetime.utcnow()
    cutoff = now - timedelta(seconds=LOGIN_WINDOW_SECONDS)
    with _login_lock:
        _login_attempts[username] = [t for t in _login_attempts[username] if t > cutoff]
        if len(_login_attempts[username]) >= MAX_LOGIN_ATTEMPTS:
            raise HTTPException(
                status_code=429,
                detail=f"Muitas tentativas de login. Tente novamente em {LOGIN_WINDOW_SECONDS // 60} minutos."
            )
        _login_attempts[username].append(now)


class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    nova_senha: str

    @field_validator('nova_senha')
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError('A senha deve ter pelo menos 6 caracteres')
        return v


@router.post("/login")
def do_login(body: LoginRequest, db: Session = Depends(get_db)):
    _check_rate_limit(body.username)
    return login(db, body.username, body.password)


@router.get("/me")
def get_me(user: Usuario = Depends(require_auth)):
    return {"id": user.id, "username": user.username, "nome": user.nome, "role": user.role}


@router.put("/change-password")
def change_password(
    body: ChangePasswordRequest,
    user: Usuario = Depends(require_auth),
    db: Session = Depends(get_db),
):
    user.password_hash = hash_password(body.nova_senha)
    user.must_change_pw = False
    db.commit()
    return {"message": "Senha alterada com sucesso"}
