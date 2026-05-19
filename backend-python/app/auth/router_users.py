from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.auth.dependencies import require_auth
from app.models import Usuario
from app.database import get_db

router = APIRouter(prefix="/usuarios", tags=["Usuarios"])


class UsuarioCreate(BaseModel):
    username: str
    nome: str
    password: str
    role: str = "VIEWER"
    must_change_pw: bool = True


class UsuarioUpdate(BaseModel):
    nome: Optional[str] = None
    role: Optional[str] = None
    ativo: Optional[bool] = None
    must_change_pw: Optional[bool] = None
    password: Optional[str] = None


class UsuarioResponse(BaseModel):
    id: int
    username: str
    nome: str
    role: str
    ativo: bool
    must_change_pw: bool

    class Config:
        from_attributes = True


def _require_admin(user=Depends(require_auth)):
    if user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Acesso restrito a administradores")
    return user


@router.get("/", response_model=list[UsuarioResponse])
def listar_usuarios(db=Depends(get_db), admin=Depends(_require_admin)):
    """Lista todos os usuarios do sistema."""
    return db.query(Usuario).order_by(Usuario.nome).all()


@router.post("/", response_model=UsuarioResponse, status_code=201)
def criar_usuario(body: UsuarioCreate, db=Depends(get_db), admin=Depends(_require_admin)):
    """Cria um novo usuario."""
    if db.query(Usuario).filter_by(username=body.username).first():
        raise HTTPException(status_code=409, detail="Username ja existe")
    from app.auth.dependencies import hash_password
    user = Usuario(
        username=body.username,
        nome=body.nome,
        password_hash=hash_password(body.password),
        role=body.role,
        ativo=True,
        must_change_pw=body.must_change_pw,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UsuarioResponse)
def atualizar_usuario(
    user_id: int, body: UsuarioUpdate,
    db=Depends(get_db), admin=Depends(_require_admin)
):
    """Atualiza campos de um usuario existente."""
    user = db.query(Usuario).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado")
    if body.nome is not None:
        user.nome = body.nome
    if body.role is not None:
        user.role = body.role
    if body.ativo is not None:
        user.ativo = body.ativo
    if body.must_change_pw is not None:
        user.must_change_pw = body.must_change_pw
    if body.password:
        from app.auth.dependencies import hash_password
        user.password_hash = hash_password(body.password)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=204)
def excluir_usuario(
    user_id: int, db=Depends(get_db), admin=Depends(_require_admin)
):
    """Remove um usuario. Nao pode excluir o unico admin ativo."""
    user = db.query(Usuario).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario nao encontrado")
    if user.role == "ADMIN" and db.query(Usuario).filter_by(role="ADMIN", ativo=True).count() <= 1:
        raise HTTPException(
            status_code=400,
            detail="Nao e possivel excluir o unico administrador ativo"
        )
    db.delete(user)
    db.commit()
