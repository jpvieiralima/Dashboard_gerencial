"""
Motor de SLA Comercial — compatível com o padrão Softdesk.

Regras de negócio:
  - Dias úteis: segunda a sexta-feira
  - Janela comercial: 08:00–18:00 (horário de Brasília)
  - Intervalo de almoço: 12:00–13:12 pausado (não conta)
  - Feriados nacionais brasileiros: excluídos
  - Timezone: America/Sao_Paulo (BRT / BRST) — sempre travado no fuso de Brasília

Modelo de acumulação progressiva:
  - A cada sync (≤5 min), acumula tempo útil apenas quando status = "Em Atendimento"
  - Pausa quando status sai de "Em Atendimento"
  - Retoma quando volta para "Em Atendimento"
  - Desconto explícito de suspensão (hr_total_suspensao_usuario da API)
  - Chamados antigos: congelados no valor calculado na importação

Limites de SLA por prioridade (horas úteis):
  Crítica = 4h, Alta = 8h, Média = 16h, Baixa = 24h
  DENTRO (0–79%), PRÓXIMO (80–99%), VIOLADO (≥100%), NA (cancelado/sem prioridade)
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, time, date
from typing import Optional
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

# ── Timezone ─────────────────────────────────────────────────────────────────
BRT = ZoneInfo("America/Sao_Paulo")


def _agora_brt() -> datetime:
    """Retorna datetime naive representando o momento atual em Brasília."""
    return datetime.now(BRT).replace(tzinfo=None)


def _to_brt_naive(dt: datetime) -> datetime:
    """
    Converte um datetime para naive BRT.
    Se já for naive (vindo do banco ou da API), assume que é BRT e retorna como está.
    Se for aware (UTC ou outro fuso), converte para BRT e remove tzinfo.
    """
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(BRT).replace(tzinfo=None)
    # Datetime naive → assume que já representa horário de Brasília
    return dt


# ── Janela comercial ──────────────────────────────────────────────────────────
# Softdesk padrão: 08:00–12:00 (manhã) + 13:12–18:00 (tarde)
# O intervalo 12:00–13:12 é a pausa de almoço — não conta para o SLA.
PERIODOS_UTEIS: list[tuple[time, time]] = [
    (time(8, 0, 0),  time(12, 0, 0)),    # Manhã:  08:00–12:00 = 4h
    (time(13, 12, 0), time(18, 0, 0)),   # Tarde: 13:12–18:00 = 4h48min
]

HORAS_UTEIS_DIA = 8.8  # 4h + 4h48min
LIMITE_DIAS = 730      # Segurança: não calcular além de 2 anos

# ── Limites de SLA por prioridade (horas úteis) ───────────────────────────────
SLA_LIMITES_HORAS: dict[str, float] = {
    "Crítica": 4.0, "Critica": 4.0,
    "Alta": 8.0,
    "Média": 16.0,  "Media": 16.0,
    "Baixa": 24.0,
}

# ── Status onde o SLA CORRE ───────────────────────────────────────────────────
STATUS_SLA_ATIVO: set[str] = {"em atendimento"}

# ── Status encerrados ─────────────────────────────────────────────────────────
STATUS_SLA_ENCERRADO: set[str] = {
    "concluído", "concluido", "cancelado", "fechado", "encerrado",
    "resolvido", "finalizado", "solucionado",
}

PREFIXOS_ENCERRADO: tuple[str, ...] = ("fechado",)


# ═════════════════════════════════════════════════════════════════════════════
#  Helpers de status
# ═════════════════════════════════════════════════════════════════════════════

def _normalizar_status(status: str) -> str:
    return (status or "").lower().strip()

_normalizar = _normalizar_status  # alias legado


def _is_status_ativo(status: str) -> bool:
    return _normalizar_status(status) in STATUS_SLA_ATIVO


def _classificar_status(status: str) -> str:
    """Retorna 'ativo', 'pausado' ou 'encerrado'."""
    s = _normalizar_status(status)
    if not s:
        return "ativo"
    for prefixo in PREFIXOS_ENCERRADO:
        if s.startswith(prefixo):
            return "encerrado"
    if s in STATUS_SLA_ENCERRADO:
        return "encerrado"
    if s in STATUS_SLA_ATIVO:
        return "ativo"
    return "pausado"


classificar_status = _classificar_status  # alias público


def _is_dia_util(dt: datetime | date, feriados: set[date]) -> bool:
    d = dt.date() if isinstance(dt, datetime) else dt
    if d.weekday() >= 5:          # sábado=5, domingo=6
        return False
    return d not in feriados


# ═════════════════════════════════════════════════════════════════════════════
#  Núcleo de cálculo: horas úteis entre dois datetimes
# ═════════════════════════════════════════════════════════════════════════════

def _horas_uteis_entre(
    inicio: datetime,
    fim: datetime,
    feriados: set[date],
) -> float:
    """
    Calcula horas úteis comerciais entre dois datetimes (ambos naive BRT).

    Janela: segunda–sexta, 08:00–12:00 e 13:12–18:00 (excluindo feriados).
    O intervalo 12:00–13:12 (almoço) não é contabilizado.

    Retorna float em horas, arredondado em 4 casas decimais.
    """
    inicio = _to_brt_naive(inicio)
    fim    = _to_brt_naive(fim)

    if not inicio or not fim or inicio >= fim:
        return 0.0

    # Limite de segurança: não iterar além de LIMITE_DIAS dias
    fim_real = min(fim, inicio + timedelta(days=LIMITE_DIAS))

    total_segundos = 0.0
    cursor = inicio.date()
    fim_date = fim_real.date()

    while cursor <= fim_date:
        if _is_dia_util(cursor, feriados):
            for p_ini, p_fim in PERIODOS_UTEIS:
                janela_ini = datetime.combine(cursor, p_ini)
                janela_fim = datetime.combine(cursor, p_fim)
                real_ini = max(inicio, janela_ini)
                real_fim = min(fim_real, janela_fim)
                if real_fim > real_ini:
                    total_segundos += (real_fim - real_ini).total_seconds()
        cursor += timedelta(days=1)

    return round(total_segundos / 3600.0, 4)


# Alias público (mantém compatibilidade com testes existentes)
calcular_horas_uteis      = _horas_uteis_entre
_horas_uteis_intervalo    = _horas_uteis_entre  # alias legado test_sla_preciso


def _parse_hms_para_segundos(hms: str | None) -> int:
    """Converte string 'HH:MM:SS' ou 'HH:MM' em segundos inteiros."""
    if not hms:
        return 0
    try:
        partes = hms.strip().split(":")
        h = int(partes[0])
        m = int(partes[1]) if len(partes) > 1 else 0
        s = int(partes[2]) if len(partes) > 2 else 0
        return h * 3600 + m * 60 + s
    except (ValueError, IndexError):
        return 0


def _safe_int(val: object) -> int:
    """Converte val para int; retorna 0 para None, MagicMock ou tipos não numéricos."""
    if isinstance(val, (int, float)):
        return int(val)
    return 0


# ═════════════════════════════════════════════════════════════════════════════
#  Campos derivados: percentual, status, violado
# ═════════════════════════════════════════════════════════════════════════════

def _calcular_campos_derivados(
    chamado,
    sla_horas_limite: float | None,
) -> None:
    """
    Preenche sla_horas_uteis, sla_percentual, sla_status, sla_violado
    a partir de sla_segundos_acumulados (já líquido de suspensões).
    """
    if not sla_horas_limite:
        chamado.sla_horas_uteis = None
        chamado.sla_percentual  = None
        chamado.sla_status      = "NA"
        chamado.sla_violado     = False
        return

    if _normalizar_status(chamado.status_descricao or "") == "cancelado":
        chamado.sla_status  = "NA"
        chamado.sla_violado = False
        return

    # Segundos brutos acumulados pelo modelo progressivo
    acumulado_bruto = int(chamado.sla_segundos_acumulados or 0)

    # Desconto de suspensão informado pela API do Softdesk.
    # _safe_int protege contra MagicMock em testes e None em produção.
    suspensao  = _safe_int(getattr(chamado, "suspensao_usuario_segundos",    0))
    suspensao += _safe_int(getattr(chamado, "suspensao_fornecedor_segundos", 0))

    # Tempo líquido (nunca negativo)
    acumulado_liquido = max(0, acumulado_bruto - suspensao)

    horas      = acumulado_liquido / 3600.0
    percentual = round((horas / sla_horas_limite) * 100, 2)

    chamado.sla_horas_uteis = round(horas, 4)
    chamado.sla_percentual  = percentual

    if percentual >= 100:
        chamado.sla_status  = "VIOLADO"
        chamado.sla_violado = True
    elif percentual >= 80:
        chamado.sla_status  = "PROXIMO"
        chamado.sla_violado = False
    else:
        chamado.sla_status  = "DENTRO"
        chamado.sla_violado = False


# ═════════════════════════════════════════════════════════════════════════════
#  Função principal — chamada a cada sync de cada chamado
# ═════════════════════════════════════════════════════════════════════════════

def atualizar_sla_progressivo(
    chamado,
    agora: datetime,
    feriados: set[date],
    sla_horas_limite: float | None,
) -> None:
    """
    Atualiza SLA de forma progressiva acumulativa (chamada a cada sync, ≤5 min).

    Acumula horas úteis (BRT) APENAS quando o status anterior era "Em Atendimento".
    O desconto de suspensão é aplicado em _calcular_campos_derivados via
    chamado.suspensao_usuario_segundos (preenchido pelo ETL antes desta chamada).

    Modifica o objeto chamado diretamente — sem commit (o caller faz).
    """
    agora          = _to_brt_naive(agora)
    status_atual   = chamado.status_descricao or ""

    # ── Primeira sync: inicializar controles ─────────────────────────────────
    if chamado.sla_ultima_sync is None:
        chamado.sla_segundos_acumulados = 0
        chamado.sla_status_anterior     = status_atual
        chamado.sla_ultima_sync         = agora
        _calcular_campos_derivados(chamado, sla_horas_limite)
        logger.debug("Chamado %s: primeira sync — SLA inicializado", chamado.codigo)
        return

    # ── Acumular se estava em atendimento ────────────────────────────────────
    status_anterior = chamado.sla_status_anterior or ""
    ultima_sync     = _to_brt_naive(chamado.sla_ultima_sync)

    if chamado.sla_segundos_acumulados is None:
        chamado.sla_segundos_acumulados = 0

    if _is_status_ativo(status_anterior):
        horas_intervalo   = _horas_uteis_entre(ultima_sync, agora, feriados)
        segundos_intervalo = int(horas_intervalo * 3600)
        chamado.sla_segundos_acumulados += segundos_intervalo

        if segundos_intervalo > 30:
            logger.debug(
                "Chamado %s: +%.4fh (%s → %s)",
                chamado.codigo, horas_intervalo, status_anterior, status_atual,
            )
    # Status anterior ≠ ativo → SLA estava pausado → não soma

    # ── Atualizar controles ──────────────────────────────────────────────────
    chamado.sla_status_anterior = status_atual
    chamado.sla_ultima_sync     = agora

    _calcular_campos_derivados(chamado, sla_horas_limite)


# ═════════════════════════════════════════════════════════════════════════════
#  Congelamento de chamados antigos (executado UMA VEZ na implantação)
# ═════════════════════════════════════════════════════════════════════════════

def congelar_chamados_antigos(batch_size: int = 500) -> dict:
    """
    Calcula e congela o SLA de chamados que nunca passaram pelo progressivo.

    Para chamados encerrados: horas úteis(abertura → encerramento) menos suspensão.
    Para chamados ativos/pausados: horas úteis(abertura → agora) menos suspensão.
    """
    from app.database import SessionLocal
    from app.models import Chamado, Prioridade, Feriado

    db    = SessionLocal()
    stats = {"total": 0, "congelados": 0, "erros": 0}

    try:
        feriados = _carregar_feriados(db)
        prioridades = {p.id: p for p in db.query(Prioridade).all()}
        agora = _agora_brt()

        chamados = db.query(Chamado).filter(
            Chamado.sla_ultima_sync.is_(None)
        ).all()

        stats["total"] = len(chamados)
        if not chamados:
            logger.info("✅ Nenhum chamado antigo para congelar")
            return stats

        logger.info("🔄 Congelando SLA de %d chamados antigos...", len(chamados))

        for i, chamado in enumerate(chamados):
            try:
                sla_limite    = _sla_limite_para(chamado, prioridades)
                classificacao = _classificar_status(chamado.status_descricao or "")

                chamado.encerrado = classificacao == "encerrado"
                chamado.cancelado = _normalizar_status(chamado.status_descricao or "") == "cancelado"

                if not chamado.data_abertura:
                    chamado.sla_segundos_acumulados = 0
                    chamado.sla_status_anterior     = chamado.status_descricao
                    chamado.sla_ultima_sync         = agora
                    _calcular_campos_derivados(chamado, sla_limite)
                    stats["congelados"] += 1
                    continue

                fim = (
                    _to_brt_naive(chamado.data_encerramento)
                    if classificacao == "encerrado" and chamado.data_encerramento
                    else agora
                )

                horas = _horas_uteis_entre(
                    _to_brt_naive(chamado.data_abertura), fim, feriados
                )
                chamado.sla_segundos_acumulados = int(horas * 3600)
                chamado.sla_status_anterior     = chamado.status_descricao
                chamado.sla_ultima_sync         = agora

                _calcular_campos_derivados(chamado, sla_limite)
                stats["congelados"] += 1

            except Exception as exc:
                logger.debug("Erro ao congelar SLA chamado %s: %s", chamado.codigo, exc)
                stats["erros"] += 1

            if (i + 1) % batch_size == 0:
                db.commit()
                logger.info("  Congelados: %d/%d...", i + 1, stats["total"])

        db.commit()
        _log_distribuicao_sla(db)
        logger.info(
            "✅ Chamados antigos congelados: %d, %d erros",
            stats["congelados"], stats["erros"],
        )
        return stats

    except Exception as exc:
        logger.error("❌ Erro ao congelar SLA: %s", exc)
        db.rollback()
        raise
    finally:
        db.close()


# ═════════════════════════════════════════════════════════════════════════════
#  Recálculo completo (reset + recongelar)
# ═════════════════════════════════════════════════════════════════════════════

def recalcular_sla_todos(batch_size: int = 500) -> dict:
    """Reseta todos os chamados e recongela do zero."""
    from app.database import SessionLocal
    from app.models import Chamado

    db = SessionLocal()
    try:
        db.query(Chamado).update({
            Chamado.sla_ultima_sync:         None,
            Chamado.sla_segundos_acumulados: 0,
        })
        db.commit()
        logger.warning("🔄 SLA resetado — recongelando todos os chamados...")
    finally:
        db.close()

    return congelar_chamados_antigos(batch_size)


def recalcular_sla_chamado_individual(chamado_id: int) -> None:
    """Recalcula SLA de um único chamado (reset + recongelar)."""
    from app.database import SessionLocal
    from app.models import Chamado, Prioridade, Feriado

    db = SessionLocal()
    try:
        chamado = db.query(Chamado).filter_by(id=chamado_id).first()
        if not chamado:
            return

        feriados    = _carregar_feriados(db)
        prioridades = {p.id: p for p in db.query(Prioridade).all()}
        sla_limite  = _sla_limite_para(chamado, prioridades)
        agora       = _agora_brt()

        classificacao     = _classificar_status(chamado.status_descricao or "")
        chamado.encerrado = classificacao == "encerrado"
        chamado.cancelado = _normalizar_status(chamado.status_descricao or "") == "cancelado"

        if chamado.data_abertura:
            fim = (
                _to_brt_naive(chamado.data_encerramento)
                if classificacao == "encerrado" and chamado.data_encerramento
                else agora
            )
            horas = _horas_uteis_entre(
                _to_brt_naive(chamado.data_abertura), fim, feriados
            )
            chamado.sla_segundos_acumulados = int(horas * 3600)
        else:
            chamado.sla_segundos_acumulados = 0

        chamado.sla_status_anterior = chamado.status_descricao
        chamado.sla_ultima_sync     = agora
        _calcular_campos_derivados(chamado, sla_limite)
        db.commit()

    except Exception as exc:
        logger.error("Erro SLA chamado %s: %s", chamado_id, exc)
        db.rollback()
    finally:
        db.close()


# ── Compatibilidade com main.py ───────────────────────────────────────────────

def inicializar_sla_historico(batch_size: int = 500) -> dict:
    return congelar_chamados_antigos(batch_size)


# ═════════════════════════════════════════════════════════════════════════════
#  Helpers internos
# ═════════════════════════════════════════════════════════════════════════════

def _carregar_feriados(db) -> set[date]:
    from app.models import Feriado
    resultado: set[date] = set()
    for row in db.query(Feriado.data).all():
        val = row[0]
        resultado.add(val.date() if isinstance(val, datetime) else val)
    return resultado


def _sla_limite_para(chamado, prioridades: dict) -> float | None:
    if not chamado.prioridade_id:
        return None
    p = prioridades.get(chamado.prioridade_id)
    if not p:
        return None
    return SLA_LIMITES_HORAS.get(p.descricao)


# ═════════════════════════════════════════════════════════════════════════════
#  API de compatibilidade (usada em testes legados)
# ═════════════════════════════════════════════════════════════════════════════

def _parse_hora(valor: str | None) -> time | None:
    """Converte string 'HH:MM' ou 'HH:MM:SS' em time. Retorna None se inválido."""
    if not valor:
        return None
    try:
        partes = valor.strip().split(":")
        h = int(partes[0])
        m = int(partes[1]) if len(partes) > 1 else 0
        s = int(partes[2]) if len(partes) > 2 else 0
        return time(h, m, s)
    except (ValueError, IndexError):
        return None


def calcular_sla_com_historico(
    chamado_id: int,
    data_abertura: datetime,
    data_encerramento: datetime | None,
    status_atual: str,
    atividades_db: list,
    sla_horas_limite: float | None,
    feriados: set[date],
) -> dict:
    """
    Calcula SLA a partir dos parâmetros brutos do chamado.

    Usado por testes e endpoints que precisam de um cálculo pontual
    sem passar pelo modelo progressivo acumulativo.

    Retorna dict com: sla_status, sla_horas_uteis, sla_percentual, sla_violado.
    """
    # Sem limite definido ou cancelado → NA
    if not sla_horas_limite:
        return {"sla_status": "NA", "sla_horas_uteis": None,
                "sla_percentual": None, "sla_violado": False}

    if _normalizar_status(status_atual) == "cancelado":
        return {"sla_status": "NA", "sla_horas_uteis": None,
                "sla_percentual": None, "sla_violado": False}

    if not data_abertura:
        return {"sla_status": "NA", "sla_horas_uteis": 0.0,
                "sla_percentual": 0.0, "sla_violado": False}

    fim = _to_brt_naive(data_encerramento) if data_encerramento else _agora_brt()
    horas = _horas_uteis_entre(_to_brt_naive(data_abertura), fim, feriados)
    percentual = round((horas / sla_horas_limite) * 100, 2)

    if percentual >= 100:
        status, violado = "VIOLADO", True
    elif percentual >= 80:
        status, violado = "PROXIMO", False
    else:
        status, violado = "DENTRO", False

    return {
        "sla_status":      status,
        "sla_horas_uteis": round(horas, 4),
        "sla_percentual":  percentual,
        "sla_violado":     violado,
    }


def _log_distribuicao_sla(db) -> None:
    from app.models import Chamado
    from sqlalchemy import func
    try:
        rows  = db.query(Chamado.sla_status, func.count(Chamado.id)).group_by(Chamado.sla_status).all()
        total = sum(r[1] for r in rows)
        logger.warning("📊 Distribuição de SLA:")
        for status, count in rows:
            pct = round(100.0 * count / total, 1) if total else 0
            logger.warning("   %s: %d (%.1f%%)", status or "NULL", count, pct)
    except Exception as exc:
        logger.debug("Erro ao logar distribuição: %s", exc)
