import logging
import os
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.database import create_tables, SessionLocal
from app.models import SyncState, Usuario, Feriado
from app.auth.dependencies import hash_password
from app.auth.router import router as auth_router
from app.auth.router_users import router as usuarios_router
from app.dashboard.router import router as dashboard_router
from app.etl.router import router as etl_router
from app.etl import service as etl_service
from app.sla.service import recalcular_sla_todos, inicializar_sla_historico
from app.etl.service import recalcular_tme_chamados_sem_dados
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

def _validate_env():
    """Validate critical environment variables at startup."""
    jwt_secret = os.getenv("JWT_SECRET", "")
    if not jwt_secret or jwt_secret in ("dashboard-secret-change-me", "dashboard-secret-2024"):
        logger.warning("⚠️  JWT_SECRET não configurado ou usando valor padrão inseguro!")
    if not os.getenv("SOFTDESK_URL"):
        logger.warning("⚠️  SOFTDESK_URL não configurada")
    if not os.getenv("SOFTDESK_HASH_API"):
        logger.warning("⚠️  SOFTDESK_HASH_API não configurada")

scheduler = AsyncIOScheduler()


def seed_inicial():
    db = SessionLocal()
    try:
        # Usuário admin
        admin = db.query(Usuario).filter_by(username="admin").first()
        if not admin:
            admin = Usuario(
                username="admin",
                password_hash=hash_password("admin123"),
                nome="Administrador",
                role="ADMIN",
                must_change_pw=True,
            )
            db.add(admin)
            logger.info("✅ Usuário admin criado (senha: admin123)")

        # SyncState
        ss = db.query(SyncState).first()
        if not ss:
            codigo_inicial = int(os.getenv("SOFTDESK_CODIGO_INICIAL", "14206"))
            ss = SyncState(ultimo_codigo=codigo_inicial, status="idle")
            db.add(ss)
            logger.info(f"✅ SyncState criado (código inicial: {codigo_inicial})")

        # Feriados nacionais completos (2024-2026)
        feriados_data = [
            # ── 2024 ──
            (datetime(2024,  1,  1), "Confraternização Universal"),
            (datetime(2024,  2, 12), "Carnaval (segunda)"),
            (datetime(2024,  2, 13), "Carnaval (terça)"),
            (datetime(2024,  3, 29), "Sexta-feira Santa"),
            (datetime(2024,  4, 21), "Tiradentes"),
            (datetime(2024,  5,  1), "Dia do Trabalho"),
            (datetime(2024,  5, 30), "Corpus Christi"),
            (datetime(2024,  9,  7), "Independência do Brasil"),
            (datetime(2024, 10, 12), "Nossa Senhora Aparecida"),
            (datetime(2024, 11,  2), "Finados"),
            (datetime(2024, 11, 15), "Proclamação da República"),
            (datetime(2024, 11, 20), "Consciência Negra"),
            (datetime(2024, 12, 25), "Natal"),
            # ── 2025 ──
            (datetime(2025,  1,  1), "Confraternização Universal"),
            (datetime(2025,  3,  3), "Carnaval (segunda)"),
            (datetime(2025,  3,  4), "Carnaval (terça)"),
            (datetime(2025,  4, 18), "Sexta-feira Santa"),
            (datetime(2025,  4, 21), "Tiradentes"),
            (datetime(2025,  5,  1), "Dia do Trabalho"),
            (datetime(2025,  6, 19), "Corpus Christi"),
            (datetime(2025,  9,  7), "Independência do Brasil"),
            (datetime(2025, 10, 12), "Nossa Senhora Aparecida"),
            (datetime(2025, 11,  2), "Finados"),
            (datetime(2025, 11, 15), "Proclamação da República"),
            (datetime(2025, 11, 20), "Consciência Negra"),
            (datetime(2025, 12, 25), "Natal"),
            # ── 2026 ──
            (datetime(2026,  1,  1), "Confraternização Universal"),
            (datetime(2026,  2, 16), "Carnaval (segunda)"),
            (datetime(2026,  2, 17), "Carnaval (terça)"),
            (datetime(2026,  4,  3), "Sexta-feira Santa"),
            (datetime(2026,  4, 21), "Tiradentes"),
            (datetime(2026,  5,  1), "Dia do Trabalho"),
            (datetime(2026,  6,  4), "Corpus Christi"),
            (datetime(2026,  9,  7), "Independência do Brasil"),
            (datetime(2026, 10, 12), "Nossa Senhora Aparecida"),
            (datetime(2026, 11,  2), "Finados"),
            (datetime(2026, 11, 15), "Proclamação da República"),
            (datetime(2026, 11, 20), "Consciência Negra"),
            (datetime(2026, 12, 25), "Natal"),
        ]
        for data, desc in feriados_data:
            if not db.query(Feriado).filter_by(data=data).first():
                db.add(Feriado(data=data, descricao=desc))

        db.commit()
        logger.info("✅ Seed inicial concluído")
    except Exception as e:
        logger.error(f"Erro no seed: {e}")
        db.rollback()
    finally:
        db.close()


def _migrate_sla_progressivo():
    """
    Aplica migrations incrementais de SLA e estruturas auxiliares.

    Idempotente: usa ADD COLUMN IF NOT EXISTS / CREATE TABLE IF NOT EXISTS.
    """
    from sqlalchemy import text
    from app.database import engine
    try:
        with engine.connect() as conn:
            # ── Fase 1: SLA progressivo (implantação inicial) ─────────────────
            conn.execute(text("""
                ALTER TABLE chamados
                    ADD COLUMN IF NOT EXISTS sla_segundos_acumulados FLOAT DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS sla_status_anterior VARCHAR,
                    ADD COLUMN IF NOT EXISTS sla_ultima_sync TIMESTAMP;
            """))

            # ── Fase 2: Suspensões (valores autoritativos da API Softdesk) ────
            conn.execute(text("""
                ALTER TABLE chamados
                    ADD COLUMN IF NOT EXISTS suspensao_usuario_segundos INTEGER DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS suspensao_fornecedor_segundos INTEGER DEFAULT 0;
            """))

            # ── Fase 3: Histórico de status (base para SLA event-driven) ──────
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS status_historico (
                    id SERIAL PRIMARY KEY,
                    chamado_id INTEGER NOT NULL REFERENCES chamados(id),
                    status_de VARCHAR,
                    status_para VARCHAR NOT NULL,
                    data_hora TIMESTAMP NOT NULL,
                    fonte VARCHAR NOT NULL DEFAULT 'sync',
                    created_at TIMESTAMP DEFAULT NOW()
                );
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS ix_status_historico_chamado_id
                ON status_historico(chamado_id);
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS ix_status_historico_data_hora
                ON status_historico(chamado_id, data_hora);
            """))
            conn.commit()
        logger.info("✅ Migration SLA (progressivo + suspensões + status_historico) aplicada")
    except Exception as e:
        logger.warning(f"Migration SLA: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("🚀 Iniciando...")
    _validate_env()
    create_tables()
    _migrate_sla_progressivo()
    seed_inicial()

    # Agendamentos
    scheduler.add_job(etl_service.executar_sync_incremental, "interval", minutes=5, id="sync_incremental")
    scheduler.add_job(etl_service.executar_sync_referencias, "interval", hours=1, id="sync_refs")
    scheduler.start()
    logger.info("✅ Scheduler iniciado (sync a cada 5 min)")

    # Primeira sync após 10 segundos (referências + incremental)
    async def primeira_sync():
        await asyncio.sleep(10)
        logger.info("🔄 Sincronizando referências (atendentes/clientes)...")
        await etl_service.executar_sync_referencias()
        logger.info("🔄 Iniciando primeira sincronização incremental...")
        await etl_service.executar_sync_incremental()

        # Recalcular TME de chamados sem dados ou com outlier
        logger.info("🔄 Recalculando TME de chamados sem dados...")
        try:
            tme_stats = recalcular_tme_chamados_sem_dados()
            logger.info(
                f"✅ TME recálculo: {tme_stats['corrigidos']} corrigidos, "
                f"{tme_stats['sem_atividade']} sem atividade"
            )
        except Exception as e:
            logger.error(f"Erro no recálculo de TME: {e}")

    asyncio.create_task(primeira_sync())

    # Recálculo completo de SLA após estabilização (20s)
    async def recalcular_sla_completo():
        await asyncio.sleep(20)
        logger.warning("🕐 INICIANDO RECÁLCULO DE SLA COMPLETO...")
        try:
            stats = recalcular_sla_todos()
            logger.warning(
                f"✅ SLA recálculo: {stats['congelados']} congelados, "
                f"{stats['erros']} erros (de {stats['total']} total)"
            )
        except Exception as e:
            logger.error(f"Erro no recálculo de SLA: {e}")

    asyncio.create_task(recalcular_sla_completo())

    yield

    # Shutdown
    scheduler.shutdown()
    logger.info("👋 Servidor encerrado")


app = FastAPI(
    title="Dashboard Gerencial API",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv("FRONTEND_URL", "http://localhost:3000").split(",")
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

from fastapi.responses import JSONResponse
from fastapi import Request

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Erro interno do servidor"})

# Routers com prefixo /api
app.include_router(auth_router, prefix="/api")
app.include_router(usuarios_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(etl_router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Dashboard Gerencial API"}
