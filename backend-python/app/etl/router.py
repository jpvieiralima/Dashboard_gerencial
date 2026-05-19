from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from app.auth.dependencies import require_auth
from app.etl import service as etl

router = APIRouter(prefix="/etl", tags=["ETL"])


@router.get("/status")
def get_status(user=Depends(require_auth)):
    return etl.get_status()


@router.post("/sync")
async def trigger_sync(background_tasks: BackgroundTasks, user=Depends(require_auth)):
    background_tasks.add_task(etl.executar_sync_incremental)
    return {"message": "Sincronização iniciada em background"}


@router.post("/sync-referencias")
async def trigger_sync_refs(background_tasks: BackgroundTasks, user=Depends(require_auth)):
    background_tasks.add_task(etl.executar_sync_referencias)
    return {"message": "Sincronização de referências iniciada"}


@router.post("/recalcular-sla")
async def trigger_recalculo_sla(background_tasks: BackgroundTasks, user=Depends(require_auth)):
    background_tasks.add_task(etl.executar_recalculo_sla)
    return {"message": "Recálculo de SLA iniciado em background"}


@router.post("/reset-codigo/{codigo}")
async def reset_codigo(codigo: int, background_tasks: BackgroundTasks, user=Depends(require_auth)):
    """Redefine o ponto de partida da sync para reprocessar chamados a partir de um código."""
    from app.database import SessionLocal
    from app.models import SyncState
    db = SessionLocal()
    try:
        ss = db.query(SyncState).first()
        if ss:
            ss.ultimo_codigo = codigo - 1
            db.commit()
    finally:
        db.close()
    background_tasks.add_task(etl.executar_sync_incremental)
    return {"message": f"Código redefinido para {codigo}, sync iniciada"}


@router.post("/reset-completo")
async def reset_completo(background_tasks: BackgroundTasks, user=Depends(require_auth)):
    """Limpa todas as tabelas de dados e reinicia a sync do zero."""
    import os
    from app.database import SessionLocal
    from app.models import SyncState, Chamado, Atendente, Cliente
    db = SessionLocal()
    try:
        db.query(Chamado).delete()
        db.query(Atendente).delete()
        db.query(Cliente).delete()
        ss = db.query(SyncState).first()
        codigo_inicial = int(os.getenv("SOFTDESK_CODIGO_INICIAL", "14206"))
        if ss:
            ss.ultimo_codigo = codigo_inicial
            ss.status = "idle"
        else:
            db.add(SyncState(ultimo_codigo=codigo_inicial, status="idle"))
        db.commit()
    finally:
        db.close()
    background_tasks.add_task(etl.executar_sync_referencias)
    background_tasks.add_task(etl.executar_sync_incremental)
    return {"message": f"Reset completo realizado. Sync reiniciada a partir do código {codigo_inicial}."}


class ResetCompletoV2Body(BaseModel):
    confirm: bool = False


@router.post("/reset-completo-v2")
async def reset_completo_v2(
    body: ResetCompletoV2Body,
    background_tasks: BackgroundTasks,
    user=Depends(require_auth),
):
    """DESTRUCTIVE — Trunca chamados, atividades e sync_state, reimporta tudo desde código 14206.

    Requer role ADMIN e body { "confirm": true }.
    """
    import os
    import logging
    from datetime import datetime, timezone
    from sqlalchemy import text
    from app.database import SessionLocal
    from app.models import SyncState

    logger = logging.getLogger(__name__)

    # ── Guards ──
    if user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Apenas administradores podem executar reset completo.")
    if not body.confirm:
        raise HTTPException(status_code=400, detail='Envie { "confirm": true } para confirmar a operação destrutiva.')

    CODIGO_MINIMO = int(os.getenv("SOFTDESK_CODIGO_INICIAL", "14206"))
    db = SessionLocal()
    try:
        # ── Truncate tables ──
        db.execute(text("DELETE FROM atividades"))
        db.execute(text("DELETE FROM chamados"))
        db.execute(text("DELETE FROM sync_state"))
        db.flush()

        # ── Recreate SyncState ──
        db.add(SyncState(
            ultimo_codigo=CODIGO_MINIMO - 1,
            status="idle",
            erro=None,
        ))
        db.commit()
        logger.info(f"🗑️ Reset completo V2 executado por {user.username}. Sync reiniciará em {CODIGO_MINIMO}.")
    except Exception as e:
        db.rollback()
        logger.error(f"Erro no reset-completo-v2: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

    # ── Trigger reimport ──
    background_tasks.add_task(etl.executar_sync_incremental)

    return {
        "message": f"Reset completo realizado. Reimportação iniciada a partir do código {CODIGO_MINIMO}.",
        "codigo_inicial": CODIGO_MINIMO,
        "executado_por": user.username,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "aviso": "Processo pode levar 15-30 min dependendo do volume.",
    }


@router.post("/reset-historico")
async def reset_historico(background_tasks: BackgroundTasks, user=Depends(require_auth)):
    """Redefine o marcador de sync para o SOFTDESK_CODIGO_INICIAL configurado.

    Chamados existentes são atualizados via upsert. Nenhum dado é apagado.
    """
    import os
    import logging
    from app.database import SessionLocal
    from app.models import SyncState
    logger = logging.getLogger(__name__)
    CODIGO_MINIMO = int(os.getenv("SOFTDESK_CODIGO_INICIAL", "14206"))
    db = SessionLocal()
    try:
        ss = db.query(SyncState).first()
        if ss:
            anterior = ss.ultimo_codigo
            ss.ultimo_codigo = CODIGO_MINIMO - 1
            ss.status = "idle"
            ss.erro = None
            db.commit()
            logger.info(f"🔧 Reset histórico: {anterior} → {CODIGO_MINIMO - 1}")
        else:
            ss = SyncState(ultimo_codigo=CODIGO_MINIMO - 1, status="idle")
            db.add(ss)
            db.commit()
    finally:
        db.close()
    background_tasks.add_task(etl.executar_sync_incremental)
    return {
        "message": f"Marcador redefinido para {CODIGO_MINIMO}. Sync iniciada.",
        "codigo_inicial": CODIGO_MINIMO,
        "aviso": "Processo pode levar 15-30 min. Dados existentes preservados.",
    }
