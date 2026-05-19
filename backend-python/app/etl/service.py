import logging
import os
import threading
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.models import (
    Chamado, Atendente, Cliente, Filial, Categoria,
    Prioridade, TipoChamado, Atividade, SyncState
)
from app.database import SessionLocal
from app.etl import softdesk as api
from dateutil import parser as dateparser

logger = logging.getLogger(__name__)

# Importado do motor SLA para ter fonte única de verdade
SLA_MAP = {"Crítica": 4, "Alta": 8, "Média": 16, "Baixa": 24}
_sync_lock = threading.Lock()
is_running = False

BRT = ZoneInfo("America/Sao_Paulo")


def _agora_brt() -> datetime:
    """Retorna datetime naive representando o momento atual em Brasília."""
    return datetime.now(BRT).replace(tzinfo=None)


def parse_data(data_str, hora_str=None) -> Optional[datetime]:
    """
    Converte strings de data/hora da API Softdesk em datetime naive BRT.

    A API retorna sempre horários em BRT sem informação de fuso. Mantemos
    os datetimes como naive BRT para consistência com as comparações de SLA.
    """
    if not data_str:
        return None
    try:
        full = f"{data_str} {hora_str}" if hora_str else data_str
        for fmt in [
            "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
            "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
        ]:
            try:
                return datetime.strptime(full.strip(), fmt)
            except ValueError:
                continue
        parsed = dateparser.parse(full)
        # dateutil pode retornar aware datetime; normalizamos para naive BRT
        if parsed and parsed.tzinfo is not None:
            return parsed.astimezone(BRT).replace(tzinfo=None)
        return parsed
    except Exception:
        return None


def _parse_hms_para_segundos(hms: Optional[str]) -> int:
    """Converte 'HH:MM:SS' ou 'HH:MM' em segundos inteiros."""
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


def _is_ativo(status_val) -> bool:
    if status_val is None:
        return True
    if isinstance(status_val, bool):
        return status_val
    if isinstance(status_val, (int, float)):
        try:
            return int(status_val) == 1
        except (ValueError, TypeError):
            return True
    if isinstance(status_val, str):
        s = status_val.strip().lower()
        if s in {"1", "ativo", "active", "sim", "yes", "true"}:
            return True
        if s in {"0", "inativo", "inactive", "nao", "no", "false"}:
            return False
        try:
            return int(float(s)) == 1
        except (ValueError, TypeError):
            return True
    if isinstance(status_val, dict):
        codigo = status_val.get("codigo") or status_val.get("code")
        descricao = (status_val.get("descricao") or "").lower()
        if codigo is not None:
            try:
                return int(codigo) == 1
            except (ValueError, TypeError):
                pass
        return descricao in {"ativo", "active"}
    return True


def upsert_atendente(db, raw):
    if not raw or not raw.get("codigo"):
        return None
    try:
        codigo = raw["codigo"]
        ativo = _is_ativo(raw.get("status"))
        obj = db.query(Atendente).filter_by(codigo=codigo).first()
        if obj:
            obj.nome = raw.get("nome") or obj.nome
            obj.login = raw.get("login") or obj.login
            obj.email = raw.get("email") or obj.email
            obj.ativo = ativo
        else:
            obj = Atendente(
                codigo=codigo,
                codigo_integracao=raw.get("codigo_integracao") or None,
                nome=raw.get("nome") or "Desconhecido",
                login=raw.get("login") or None,
                email=raw.get("email") or None,
                telefone=raw.get("telefone") or None,
                celular=raw.get("celular") or None,
                ramal=raw.get("ramal") or None,
                ativo=ativo,
            )
            db.add(obj)
        db.flush()
        return obj.id
    except Exception as e:
        logger.error(f"Erro upsert atendente {raw.get('codigo')}: {e}")
        db.rollback()
        return None


def upsert_cliente(db, raw):
    if not raw or not raw.get("codigo"):
        return None
    try:
        codigo = raw["codigo"]
        obj = db.query(Cliente).filter_by(codigo=codigo).first()
        if obj:
            obj.nome = raw.get("nome") or obj.nome
        else:
            obj = Cliente(
                codigo=codigo,
                codigo_integracao=raw.get("codigo_integracao") or None,
                nome=raw.get("nome") or "Desconhecido",
                ativo=True,
            )
            db.add(obj)
        db.flush()
        return obj.id
    except Exception as e:
        logger.error(f"Erro upsert cliente {raw.get('codigo')}: {e}")
        db.rollback()
        return None


def upsert_filial(db, raw, cliente_id):
    if not raw or not raw.get("codigo"):
        return None
    try:
        codigo = raw["codigo"]
        obj = db.query(Filial).filter_by(codigo=codigo).first()
        if obj:
            obj.descricao = raw.get("descricao") or obj.descricao
        else:
            obj = Filial(
                codigo=codigo,
                descricao=raw.get("descricao") or "Desconhecida",
                cnpj=raw.get("cnpj") or None,
                cliente_id=cliente_id,
            )
            db.add(obj)
        db.flush()
        return obj.id
    except Exception as e:
        logger.error(f"Erro upsert filial {raw.get('codigo')}: {e}")
        db.rollback()
        return None


def upsert_categoria(db, raw):
    if not raw or not raw.get("codigo"):
        return None
    try:
        codigo = raw["codigo"]
        obj = db.query(Categoria).filter_by(codigo=codigo).first()
        if obj:
            obj.descricao = raw.get("descricao") or obj.descricao
        else:
            obj = Categoria(
                codigo=codigo,
                descricao=raw.get("descricao") or "Desconhecida",
                descricao_completa=raw.get("descricao_completa") or None,
            )
            db.add(obj)
        db.flush()
        return obj.id
    except Exception as e:
        logger.error(f"Erro upsert categoria {raw.get('codigo')}: {e}")
        db.rollback()
        return None


def upsert_prioridade(db, raw):
    if not raw or not raw.get("codigo"):
        return None
    try:
        codigo = raw["codigo"]
        descricao = raw.get("descricao") or "Desconhecida"
        obj = db.query(Prioridade).filter_by(codigo=codigo).first()
        if obj:
            obj.descricao = descricao
        else:
            obj = Prioridade(
                codigo=codigo,
                descricao=descricao,
                sla_horas=SLA_MAP.get(descricao),
            )
            db.add(obj)
        db.flush()
        return obj.id
    except Exception as e:
        logger.error(f"Erro upsert prioridade {raw.get('codigo')}: {e}")
        db.rollback()
        return None


def upsert_tipo_chamado(db, raw):
    if not raw or not raw.get("codigo"):
        return None
    try:
        codigo = raw["codigo"]
        obj = db.query(TipoChamado).filter_by(codigo=codigo).first()
        if obj:
            obj.descricao = raw.get("descricao") or obj.descricao
        else:
            obj = TipoChamado(
                codigo=codigo,
                descricao=raw.get("descricao") or "Desconhecido",
            )
            db.add(obj)
        db.flush()
        return obj.id
    except Exception as e:
        logger.error(f"Erro upsert tipo chamado {raw.get('codigo')}: {e}")
        db.rollback()
        return None


TME_OUTLIER_MAX = 43200  # 30 dias em minutos


def _calcular_tma(atividades: list) -> Optional[int]:
    """Calcula TMA: soma de todos os tempos de atividade (em minutos).
    Cada atividade tem um campo 'tempo' retornado pela API no formato "HH:MM".
    """
    if not atividades:
        return None

    total_minutos = 0
    for ativ in atividades:
        tempo_str = ativ.get("tempo", "")
        if not tempo_str:
            continue
        try:
            partes = tempo_str.split(":")
            if len(partes) == 2:
                horas = int(partes[0])
                minutos = int(partes[1])
                total_minutos += horas * 60 + minutos
            elif len(partes) == 3:
                horas = int(partes[0])
                minutos = int(partes[1])
                total_minutos += horas * 60 + minutos
        except (ValueError, IndexError):
            pass

    return total_minutos if total_minutos > 0 else None


def _calcular_tme(data_abertura, atividades: list) -> Optional[int]:
    """Calcula TME (Tempo Médio de Espera) = tempo da abertura até a primeira atividade.

    Tenta usar hora_inicio, depois hora da primeira atividade para maior precisão.
    Retorna minutos ou None se não for possível calcular.
    Aplica filtro de outlier: máximo 43200 minutos (30 dias).
    """
    if not data_abertura or not atividades:
        return None

    primeira = atividades[0]
    data_str = primeira.get("data")
    if not data_str:
        return None

    # Tenta hora_inicio primeiro (mais preciso), depois hora
    hora_str = primeira.get("hora_inicio") or primeira.get("hora")
    data_ativ = parse_data(data_str, hora_str)

    if not data_ativ or data_ativ <= data_abertura:
        return None

    diff = int((data_ativ - data_abertura).total_seconds() / 60)
    if diff <= 0 or diff > TME_OUTLIER_MAX:
        return None

    return diff


_feriados_cache = None
_feriados_cache_ts = None


def _get_feriados_cached(db) -> set:
    global _feriados_cache, _feriados_cache_ts
    agora = datetime.utcnow()
    if _feriados_cache is not None and _feriados_cache_ts:
        if (agora - _feriados_cache_ts).total_seconds() < 3600:
            return _feriados_cache
    try:
        from app.models import Feriado
        feriados = db.query(Feriado.data).all()
        resultado = set()
        for row in feriados:
            val = row[0]
            if isinstance(val, datetime):
                resultado.add(val.date())
            else:
                resultado.add(val)
        _feriados_cache = resultado
        _feriados_cache_ts = agora
        return _feriados_cache
    except Exception:
        return set()



def processar_chamado_sync(raw: dict):
    if not raw or not raw.get("codigo"):
        return

    db = SessionLocal()
    try:
        atendente_id = upsert_atendente(db, raw.get("atendente") or {})
        cliente_id = upsert_cliente(db, raw.get("cliente") or {})
        filial_id = upsert_filial(db, raw.get("filial") or {}, cliente_id)
        categoria_id = upsert_categoria(db, raw.get("categoria") or {})
        prioridade_raw = raw.get("prioridade") or {}
        prioridade_id = upsert_prioridade(db, prioridade_raw)
        tipo_chamado_id = upsert_tipo_chamado(db, raw.get("tipo_chamado") or {})

        data_abertura = parse_data(raw.get("data_abertura"), raw.get("hora_abertura"))
        data_termino = parse_data(raw.get("data_termino_previsto"), raw.get("hora_termino_previsto"))
        data_encerramento = parse_data(raw.get("data_encerramento"), raw.get("hora_encerramento"))

        status = raw.get("status") or {}
        status_desc = status.get("descricao") or "Sem status"
        from app.sla.service import _classificar_status, _normalizar_status
        classificacao_status = _classificar_status(status_desc)
        encerrado = classificacao_status == "encerrado"
        cancelado = _normalizar_status(status_desc) == "cancelado"

        atividades = raw.get("atividades") or []
        tme_minutos = _calcular_tme(data_abertura, atividades)
        tma_minutos = _calcular_tma(atividades)

        sla_horas_limite = SLA_MAP.get(prioridade_raw.get("descricao", ""))
        feriados = _get_feriados_cached(db)
        agora_sync = _agora_brt()  # Brasília — consistente com os timestamps da API

        # ── Suspensões informadas pela API Softdesk ───────────────────────────
        suspensao_usuario_seg    = _parse_hms_para_segundos(
            raw.get("hr_total_suspensao_usuario")
        )
        suspensao_fornecedor_seg = _parse_hms_para_segundos(
            raw.get("hr_total_suspensao_fornecedor")
        )

        chamado = db.query(Chamado).filter_by(codigo=raw["codigo"]).first()
        if chamado:
            chamado.status_codigo = status.get("codigo")
            chamado.status_descricao = status_desc
            chamado.atendente_id = atendente_id
            chamado.cliente_id = cliente_id
            chamado.filial_id = filial_id
            chamado.categoria_id = categoria_id
            chamado.prioridade_id = prioridade_id
            chamado.tipo_chamado_id = tipo_chamado_id
            chamado.data_encerramento = data_encerramento
            chamado.data_termino_previsto = data_termino
            chamado.encerrado = encerrado
            chamado.cancelado = cancelado
            if tme_minutos:
                chamado.tme_minutos = tme_minutos
            if tma_minutos:
                chamado.tma_minutos = tma_minutos
            # Sempre atualiza suspensões com os valores mais recentes da API
            chamado.suspensao_usuario_segundos    = suspensao_usuario_seg
            chamado.suspensao_fornecedor_segundos = suspensao_fornecedor_seg
            chamado.synced_at = agora_sync
        else:
            chamado = Chamado(
                codigo=raw["codigo"],
                id_externo=raw.get("id") or None,
                titulo=raw.get("titulo") or "(sem título)",
                descricao=raw.get("descricao") or None,
                status_codigo=status.get("codigo"),
                status_descricao=status_desc,
                atendente_id=atendente_id,
                cliente_id=cliente_id,
                filial_id=filial_id,
                categoria_id=categoria_id,
                prioridade_id=prioridade_id,
                tipo_chamado_id=tipo_chamado_id,
                data_abertura=data_abertura,
                data_termino_previsto=data_termino,
                data_encerramento=data_encerramento,
                encerrado=encerrado,
                cancelado=cancelado,
                reaberto=False,
                primeiro_atendimento_resolveu=False,
                tme_minutos=tme_minutos,
                tma_minutos=tma_minutos,
                suspensao_usuario_segundos=suspensao_usuario_seg,
                suspensao_fornecedor_segundos=suspensao_fornecedor_seg,
                synced_at=agora_sync,
            )
            db.add(chamado)
            db.flush()

        # Flush para garantir que chamado tem id antes do SLA progressivo
        db.flush()

        # ── Suspensões no objeto antes do cálculo SLA ────────────────────────
        # Garante que _calcular_campos_derivados leia os valores atualizados
        chamado.suspensao_usuario_segundos    = suspensao_usuario_seg
        chamado.suspensao_fornecedor_segundos = suspensao_fornecedor_seg

        # ── SLA progressivo: acumular com base no status ──────────────────────
        from app.sla.service import atualizar_sla_progressivo
        atualizar_sla_progressivo(
            chamado=chamado,
            agora=agora_sync,
            feriados=feriados,
            sla_horas_limite=sla_horas_limite,
        )

        db.flush()

        for ativ in atividades:
            if not ativ or not ativ.get("codigo"):
                continue
            try:
                data_ativ = parse_data(ativ.get("data"))
                descricao_acao = ativ.get("descricao_acao") or {}
                ativ_obj = db.query(Atividade).filter_by(codigo=ativ["codigo"]).first()
                if ativ_obj:
                    ativ_obj.descricao = ativ.get("descricao") or ativ_obj.descricao
                else:
                    ativ_obj = Atividade(
                        codigo=ativ["codigo"],
                        chamado_id=chamado.id,
                        descricao=ativ.get("descricao") or None,
                        natureza=descricao_acao.get("ds_natureza_atividade_chamado") or None,
                        natureza_codigo=descricao_acao.get("cd_natureza_atividade_chamado") or None,
                        data=data_ativ,
                        hora_inicio=ativ.get("hora_inicio") or None,
                        hora_fim=ativ.get("hora") or None,
                        tempo=ativ.get("tempo") or None,
                        exibir_usuario=ativ.get("exibir_usuario") or False,
                    )
                    db.add(ativ_obj)
            except Exception as e:
                logger.debug(f"Erro atividade {ativ.get('codigo')}: {e}")
                continue

        db.commit()

    except Exception as e:
        db.rollback()
        logger.error(f"Erro ao processar chamado {raw.get('codigo')}: {e}")
    finally:
        db.close()


async def executar_sync_incremental():
    global is_running
    if not _sync_lock.acquire(blocking=False):
        logger.warning("Sync já em execução, pulando...")
        return
    is_running = True
    db = SessionLocal()
    try:
        CODIGO_MINIMO = int(os.getenv("SOFTDESK_CODIGO_INICIAL", "14206"))
        sync_state = db.query(SyncState).first()
        if not sync_state:
            sync_state = SyncState(ultimo_codigo=CODIGO_MINIMO - 1)
            db.add(sync_state)
            db.commit()

        # Se o marcador está acima do mínimo (após um reset), respeitar
        if sync_state.ultimo_codigo < CODIGO_MINIMO - 1:
            sync_state.ultimo_codigo = CODIGO_MINIMO - 1
            db.commit()
            logger.info(f"🔧 Código ajustado para {CODIGO_MINIMO}")

        sync_state.status = "running"
        db.commit()

        from_codigo = sync_state.ultimo_codigo + 1
        logger.info(f"🔄 Sync incremental a partir do código {from_codigo}")

        await atualizar_pendentes()

        async def on_found(chamado):
            processar_chamado_sync(chamado)

        def on_progress(current, found):
            logger.info(f"  Encontrados: {found} (atual: {current})")

        result = await api.scan_chamados(from_codigo, on_found, on_progress)

        db2 = SessionLocal()
        try:
            ss = db2.query(SyncState).first()
            if ss:
                ss.ultimo_codigo = result["ultimo_codigo"]
                ss.ultima_execucao = datetime.utcnow()
                ss.total_chamados = db2.query(Chamado).count()
                ss.status = "idle"
                ss.erro = None
                db2.commit()
        finally:
            db2.close()

        logger.info(f"✅ Sync concluída. {result['encontrados']} novos chamados processados.")

    except Exception as e:
        logger.error(f"❌ Erro na sync: {e}")
        try:
            db2 = SessionLocal()
            ss = db2.query(SyncState).first()
            if ss:
                ss.status = "error"
                ss.erro = str(e)
                db2.commit()
            db2.close()
        except Exception:
            pass
    finally:
        is_running = False
        _sync_lock.release()
        db.close()


async def atualizar_pendentes():
    db = SessionLocal()
    try:
        cinco_min_atras = _agora_brt() - timedelta(minutes=5)
        pendentes = db.query(Chamado.codigo).filter(
            Chamado.encerrado == False,
            Chamado.cancelado == False,
            Chamado.synced_at <= cinco_min_atras,
        ).limit(100).all()

        if not pendentes:
            return

        logger.info(f"🔄 Atualizando {len(pendentes)} chamados pendentes...")
        for (codigo,) in pendentes:
            chamado = await api.get_chamado(codigo)
            if chamado:
                processar_chamado_sync(chamado)
    finally:
        db.close()


async def executar_sync_referencias():
    logger.info("🔄 Sincronizando referências...")
    db = SessionLocal()
    try:
        atendentes = await api.get_atendentes()
        for a in atendentes:
            if a and a.get("codigo"):
                upsert_atendente(db, a)
        db.commit()
        logger.info(f"  ✅ {len(atendentes)} atendentes sincronizados")

        clientes = await api.get_clientes()
        for c in clientes:
            if c and c.get("codigo"):
                upsert_cliente(db, c)
        db.commit()
        logger.info(f"  ✅ {len(clientes)} clientes sincronizados")
    except Exception as e:
        logger.error(f"Erro sync referências: {e}")
        db.rollback()
    finally:
        db.close()


async def executar_recalculo_sla():
    try:
        from app.sla.service import recalcular_sla_todos
        recalcular_sla_todos()
    except Exception as e:
        logger.error(f"Erro recálculo SLA: {e}")


def recalcular_tme_chamados_sem_dados():
    """Recalcula TME para chamados que não têm valor ou têm outlier.

    Busca a primeira atividade do banco e recalcula usando hora_inicio/hora.
    Retorna dict com estatísticas.
    """
    db = SessionLocal()
    try:
        chamados = db.query(Chamado).filter(
            or_(
                Chamado.tme_minutos.is_(None),
                Chamado.tme_minutos > TME_OUTLIER_MAX,
            ),
            Chamado.data_abertura.isnot(None),
        ).all()

        stats = {"total": len(chamados), "corrigidos": 0, "sem_atividade": 0, "erros": 0}
        for chamado in chamados:
            try:
                from app.models import Atividade as AtividadeModel
                primeira_ativ = db.query(AtividadeModel).filter_by(
                    chamado_id=chamado.id
                ).order_by(AtividadeModel.data.asc()).first()

                if not primeira_ativ or not primeira_ativ.data:
                    stats["sem_atividade"] += 1
                    continue

                hora_str = primeira_ativ.hora_inicio or primeira_ativ.hora_fim
                if hora_str:
                    data_ativ = parse_data(
                        primeira_ativ.data.strftime("%d/%m/%Y") if isinstance(primeira_ativ.data, datetime) else str(primeira_ativ.data),
                        hora_str
                    )
                else:
                    data_ativ = primeira_ativ.data

                if data_ativ and chamado.data_abertura and data_ativ > chamado.data_abertura:
                    diff = int((data_ativ - chamado.data_abertura).total_seconds() / 60)
                    if 0 < diff <= TME_OUTLIER_MAX:
                        chamado.tme_minutos = diff
                        stats["corrigidos"] += 1
                    elif diff > TME_OUTLIER_MAX:
                        chamado.tme_minutos = None
                        stats["corrigidos"] += 1
                else:
                    stats["sem_atividade"] += 1
            except Exception as e:
                logger.debug(f"Erro recalc TME chamado {chamado.codigo}: {e}")
                stats["erros"] += 1

        db.commit()
        logger.info(
            f"✅ Recálculo TME: {stats['corrigidos']} corrigidos, "
            f"{stats['sem_atividade']} sem atividade, {stats['erros']} erros "
            f"(de {stats['total']} total)"
        )
        return stats
    except Exception as e:
        logger.error(f"Erro recalcular TME: {e}")
        db.rollback()
        return {"total": 0, "corrigidos": 0, "sem_atividade": 0, "erros": 0}
    finally:
        db.close()


def get_status():
    db = SessionLocal()
    try:
        ss = db.query(SyncState).first()
        total = db.query(Chamado).count()
        atendentes = db.query(Atendente).count()
        clientes = db.query(Cliente).count()
        return {
            "ultimo_codigo": ss.ultimo_codigo if ss else 0,
            "ultima_execucao": ss.ultima_execucao if ss else None,
            "total_chamados": ss.total_chamados if ss else 0,
            "status": ss.status if ss else "idle",
            "erro": ss.erro if ss else None,
            "total_chamados_db": total,
            "total_atendentes": atendentes,
            "total_clientes": clientes,
            "is_running": is_running,
        }
    finally:
        db.close()
