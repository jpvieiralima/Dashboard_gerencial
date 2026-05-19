from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, and_, or_, case
from app.models import Chamado, Atendente, Cliente, Prioridade, Categoria, TipoChamado, Filial


def build_filters(params: dict):
    filters = []
    if params.get("data_inicio"):
        try:
            dt = datetime.strptime(params["data_inicio"], "%Y-%m-%d")
            filters.append(Chamado.data_abertura >= dt)
        except Exception:
            pass
    if params.get("data_fim"):
        try:
            dt = datetime.strptime(params["data_fim"], "%Y-%m-%d")
            dt = dt.replace(hour=23, minute=59, second=59)
            filters.append(Chamado.data_abertura <= dt)
        except Exception:
            pass
    if params.get("cliente_id"):
        try:
            filters.append(Chamado.cliente_id == int(params["cliente_id"]))
        except Exception:
            pass
    if params.get("atendente_id"):
        try:
            filters.append(Chamado.atendente_id == int(params["atendente_id"]))
        except Exception:
            pass
    if params.get("filial_id"):
        try:
            filters.append(Chamado.filial_id == int(params["filial_id"]))
        except Exception:
            pass
    if params.get("categoria_id"):
        try:
            filters.append(Chamado.categoria_id == int(params["categoria_id"]))
        except Exception:
            pass
    if params.get("prioridade_id"):
        try:
            filters.append(Chamado.prioridade_id == int(params["prioridade_id"]))
        except Exception:
            pass
    if params.get("tipo_chamado_id"):
        try:
            filters.append(Chamado.tipo_chamado_id == int(params["tipo_chamado_id"]))
        except Exception:
            pass
    if params.get("status"):
        filters.append(Chamado.status_descricao.ilike(f"%{params['status']}%"))
    if params.get("sla_status"):
        filters.append(Chamado.sla_status == params["sla_status"])
    if params.get("encerrado") is not None:
        val = params["encerrado"]
        if val in ("true", "1", True):
            filters.append(Chamado.encerrado == True)
        elif val in ("false", "0", False):
            filters.append(Chamado.encerrado == False)
    return filters


def get_kpis(db: Session, params: dict):
    filters = build_filters(params)
    q = db.query(Chamado)
    if filters:
        q = q.filter(*filters)

    total = q.count()
    abertos = q.filter(Chamado.encerrado == False, Chamado.cancelado == False).count()
    encerrados = q.filter(Chamado.encerrado == True).count()
    violados = q.filter(Chamado.sla_violado == True).count()
    dentro_prazo = q.filter(Chamado.sla_status.in_(["DENTRO", "PROXIMO"])).count()
    reabertos = q.filter(Chamado.reaberto == True).count()

    base_q = db.query(Chamado)
    if filters:
        base_q = base_q.filter(*filters)

    tma_result = base_q.with_entities(func.avg(Chamado.tma_minutos)).filter(
        Chamado.tma_minutos.isnot(None), Chamado.tma_minutos > 0
    ).scalar()
    tme_result = base_q.with_entities(func.avg(Chamado.tme_minutos)).filter(
        Chamado.tme_minutos.isnot(None), Chamado.tme_minutos > 0,
        Chamado.tme_minutos < 43200
    ).scalar()

    com_sla = dentro_prazo + violados
    taxa_dentro_sla = round((dentro_prazo / com_sla) * 100, 1) if com_sla > 0 else None
    taxa_reabertura = round((reabertos / total) * 100, 1) if total > 0 else 0
    tma_horas = round(tma_result / 60, 1) if tma_result else None
    tme_min = round(tme_result, 0) if tme_result else None

    # FCR — chamados encerrados no mesmo dia de abertura
    fcr_mesmo_dia = base_q.filter(
        Chamado.data_abertura.isnot(None),
        Chamado.data_encerramento.isnot(None),
        Chamado.encerrado == True,
        func.date(Chamado.data_abertura) == func.date(Chamado.data_encerramento),
    ).count()
    fcr_percentual = round((fcr_mesmo_dia / total) * 100, 1) if total > 0 else None

    return {
        "total": total,
        "abertos": abertos,
        "encerrados": encerrados,
        "pendentes": abertos,
        "violados": violados,
        "dentro_prazo": dentro_prazo,
        "taxa_dentro_sla": taxa_dentro_sla,
        "tma_horas": tma_horas,
        "tme_min": tme_min,
        "reabertos": reabertos,
        "taxa_reabertura": taxa_reabertura,
        "backlog": abertos,
        "fcr_percentual": fcr_percentual,
        "fcr_mesmo_dia": fcr_mesmo_dia,
    }


def get_distribuicao_status(db: Session, params: dict):
    filters = build_filters(params)
    q = db.query(
        Chamado.status_descricao,
        func.count(Chamado.id).label("total")
    )
    if filters:
        q = q.filter(*filters)
    rows = q.group_by(Chamado.status_descricao).order_by(func.count(Chamado.id).desc()).all()
    return [{"status": r.status_descricao or "Sem status", "total": r.total} for r in rows]


def get_distribuicao_prioridade(db: Session, params: dict):
    filters = build_filters(params)
    q = db.query(Prioridade.descricao, func.count(Chamado.id).label("total"))\
        .join(Prioridade, Chamado.prioridade_id == Prioridade.id)
    if filters:
        q = q.filter(*filters)
    rows = q.group_by(Prioridade.descricao).all()
    return [{"prioridade": r.descricao, "total": r.total} for r in rows]


def get_serie_diaria(db: Session, params: dict):
    filters = build_filters(params)
    q = db.query(Chamado.data_abertura, Chamado.encerrado, Chamado.sla_violado)\
        .filter(Chamado.data_abertura.isnot(None))
    if filters:
        q = q.filter(*filters)
    chamados = q.all()

    por_dia = {}
    for c in chamados:
        dia = c.data_abertura.strftime("%Y-%m-%d")
        if dia not in por_dia:
            por_dia[dia] = {"data": dia, "abertos": 0, "encerrados": 0, "violados": 0}
        por_dia[dia]["abertos"] += 1
        if c.encerrado:
            por_dia[dia]["encerrados"] += 1
        if c.sla_violado:
            por_dia[dia]["violados"] += 1

    return sorted(por_dia.values(), key=lambda x: x["data"])


def get_serie_mensal(db: Session, params: dict):
    filters = build_filters(params)
    q = db.query(Chamado.data_abertura, Chamado.encerrado, Chamado.sla_violado, Chamado.tma_minutos)\
        .filter(Chamado.data_abertura.isnot(None))
    if filters:
        q = q.filter(*filters)
    chamados = q.all()

    MESES_PT = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"]
    por_mes = {}
    for c in chamados:
        mes = c.data_abertura.strftime("%Y-%m")
        if mes not in por_mes:
            m = c.data_abertura.month
            y = c.data_abertura.year
            por_mes[mes] = {"mes": mes, "label": f"{MESES_PT[m-1]}/{str(y)[2:]}", "abertos": 0, "encerrados": 0, "violados": 0, "_soma_tma": 0, "_count_tma": 0}
        por_mes[mes]["abertos"] += 1
        if c.encerrado:
            por_mes[mes]["encerrados"] += 1
        if c.sla_violado:
            por_mes[mes]["violados"] += 1
        if c.tma_minutos:
            por_mes[mes]["_soma_tma"] += c.tma_minutos
            por_mes[mes]["_count_tma"] += 1

    result = []
    for v in sorted(por_mes.values(), key=lambda x: x["mes"]):
        tma = round(v["_soma_tma"] / v["_count_tma"] / 60, 1) if v["_count_tma"] > 0 else None
        result.append({"mes": v["mes"], "label": v["label"], "abertos": v["abertos"], "encerrados": v["encerrados"], "violados": v["violados"], "tma_horas": tma})
    return result


def get_ranking_atendentes(db: Session, params: dict, limit: int = 10):
    """Ranking dinâmico respeitando todos os filtros ativos."""
    filters = build_filters(params)
    q = db.query(
        Chamado.atendente_id,
        Atendente.nome,
        func.count(Chamado.id).label("total"),
        func.avg(Chamado.tma_minutos).label("avg_tma"),
        func.avg(Chamado.sla_percentual).label("avg_sla"),
    ).join(Atendente, Chamado.atendente_id == Atendente.id)\
     .filter(Chamado.atendente_id.isnot(None), Atendente.ativo == True)
    if filters:
        q = q.filter(*filters)
    rows = q.group_by(Chamado.atendente_id, Atendente.nome)\
            .order_by(func.count(Chamado.id).desc()).limit(limit).all()

    return [
        {
            "atendente_id": r.atendente_id,
            "nome": r.nome,
            "total": r.total,
            "tma_horas": round(r.avg_tma / 60, 1) if r.avg_tma else None,
            "sla_percentual_medio": round(r.avg_sla, 1) if r.avg_sla else None,
        }
        for r in rows
    ]


def get_ranking_clientes(db: Session, params: dict, limit: int = 10):
    """Ranking dinâmico respeitando todos os filtros ativos."""
    filters = build_filters(params)
    q = db.query(
        Chamado.cliente_id,
        Cliente.nome,
        func.count(Chamado.id).label("total"),
        func.sum(case((Chamado.encerrado == True, 1), else_=0)).label("encerrados"),
        func.avg(Chamado.sla_percentual).label("avg_sla"),
    ).join(Cliente, Chamado.cliente_id == Cliente.id)\
     .filter(Chamado.cliente_id.isnot(None))
    if filters:
        q = q.filter(*filters)
    rows = q.group_by(Chamado.cliente_id, Cliente.nome)\
            .order_by(func.count(Chamado.id).desc()).limit(limit).all()

    return [
        {
            "cliente_id": r.cliente_id,
            "nome": r.nome,
            "total": r.total,
            "encerrados": r.encerrados or 0,
            "sla_percentual_medio": round(r.avg_sla, 1) if r.avg_sla else None,
        }
        for r in rows
    ]


def get_heatmap(db: Session, params: dict):
    filters = build_filters(params)
    q = db.query(Chamado.data_abertura).filter(Chamado.data_abertura.isnot(None))
    if filters:
        q = q.filter(*filters)
    chamados = q.all()

    DIAS = ["Dom","Seg","Ter","Qua","Qui","Sex","Sáb"]
    matrix = [[0] * 24 for _ in range(7)]
    for (dt,) in chamados:
        dia_ajustado = (dt.weekday() + 1) % 7
        matrix[dia_ajustado][dt.hour] += 1

    result = []
    for d in range(7):
        for h in range(24):
            result.append({"dia": DIAS[d], "hora": h, "valor": matrix[d][h]})
    return result


def get_metricas_prioridade(db: Session, params: dict):
    filters = build_filters(params)
    prioridades = db.query(Prioridade).all()
    result = []
    for p in prioridades:
        q = db.query(func.count(Chamado.id)).filter(Chamado.prioridade_id == p.id)
        if filters:
            q = q.filter(*filters)
        total = q.scalar()

        q2 = db.query(func.avg(Chamado.tma_minutos)).filter(
            Chamado.prioridade_id == p.id,
            Chamado.tma_minutos.isnot(None),
            Chamado.encerrado == True
        )
        if filters:
            q2 = q2.filter(*filters)
        avg_tma = q2.scalar()

        result.append({
            "prioridade": p.descricao,
            "total": total or 0,
            "tma_horas": round(avg_tma / 60, 2) if avg_tma else None,
            "sla_horas_ideal": p.sla_horas,
        })
    return result


def get_chamados_paginado(db: Session, params: dict, page: int = 1, page_size: int = 50):
    filters = build_filters(params)

    # Busca por numero ou titulo
    if params.get("busca"):
        termo = params["busca"].strip()
        if termo.isdigit():
            filters.append(Chamado.codigo == int(termo))
        else:
            filters.append(Chamado.titulo.ilike(f"%{termo}%"))

    q = db.query(Chamado)
    if filters:
        q = q.filter(*filters)

    total = q.count()
    chamados = q.options(
        joinedload(Chamado.atendente),
        joinedload(Chamado.cliente),
        joinedload(Chamado.filial),
        joinedload(Chamado.prioridade),
        joinedload(Chamado.categoria),
        joinedload(Chamado.tipo_chamado),
    ).order_by(Chamado.data_abertura.desc())\
        .offset((page - 1) * page_size).limit(page_size).all()

    result = []
    for c in chamados:
        result.append({
            "id": c.id,
            "codigo": c.codigo,
            "titulo": c.titulo,
            "status_descricao": c.status_descricao,
            "data_abertura": c.data_abertura.isoformat() if c.data_abertura else None,
            "data_encerramento": c.data_encerramento.isoformat() if c.data_encerramento else None,
            "data_termino_previsto": c.data_termino_previsto.isoformat() if c.data_termino_previsto else None,
            "encerrado": c.encerrado,
            "cancelado": c.cancelado,
            "sla_status": c.sla_status,
            "sla_violado": c.sla_violado,
            "sla_percentual": c.sla_percentual,
            "sla_horas_uteis": c.sla_horas_uteis,
            "tma_minutos": c.tma_minutos,
            "tme_minutos": c.tme_minutos,
            "atendente": c.atendente.nome if c.atendente else None,
            "cliente": c.cliente.nome if c.cliente else None,
            "filial": c.filial.descricao if c.filial else None,
            "prioridade": c.prioridade.descricao if c.prioridade else None,
            "categoria": c.categoria.descricao if c.categoria else None,
            "tipo": c.tipo_chamado.descricao if c.tipo_chamado else None,
        })
    return {
        "chamados": result,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


def get_filtros_disponiveis(db: Session):
    # Atendentes ativos que têm chamados
    atendentes = db.query(Atendente).filter_by(ativo=True).order_by(Atendente.nome).all()
    # Clientes que têm chamados
    clientes = db.query(Cliente).filter_by(ativo=True).order_by(Cliente.nome).all()
    prioridades = db.query(Prioridade).order_by(Prioridade.descricao).all()
    categorias = db.query(Categoria).order_by(Categoria.descricao).all()
    tipos = db.query(TipoChamado).order_by(TipoChamado.descricao).all()
    statuses = db.query(
        Chamado.status_descricao, func.count(Chamado.id).label("total")
    ).group_by(Chamado.status_descricao).order_by(func.count(Chamado.id).desc()).all()

    return {
        "atendentes": [{"id": a.id, "nome": a.nome, "codigo": a.codigo} for a in atendentes],
        "clientes": [{"id": c.id, "nome": c.nome, "codigo": c.codigo} for c in clientes],
        "prioridades": [{"id": p.id, "descricao": p.descricao, "codigo": p.codigo} for p in prioridades],
        "categorias": [{"id": c.id, "descricao": c.descricao, "codigo": c.codigo} for c in categorias],
        "tipos": [{"id": t.id, "descricao": t.descricao, "codigo": t.codigo} for t in tipos],
        "statuses": [{"descricao": s.status_descricao or "", "total": s.total} for s in statuses],
    }


def get_sla_risco(db: Session, params: dict):
    filters = build_filters(params)
    q = db.query(Chamado).filter(
        Chamado.encerrado == False,
        Chamado.sla_status.in_(["PROXIMO", "VIOLADO"])
    )
    if filters:
        q = q.filter(*filters)
    chamados = q.order_by(Chamado.sla_percentual.desc()).limit(50).all()

    result = []
    for c in chamados:
        result.append({
            "codigo": c.codigo,
            "titulo": c.titulo,
            "status_descricao": c.status_descricao,
            "sla_status": c.sla_status,
            "sla_percentual": c.sla_percentual,
            "sla_horas_uteis": c.sla_horas_uteis,
            "sla_violado": c.sla_violado,
            "data_abertura": c.data_abertura.isoformat() if c.data_abertura else None,
            "atendente": {"nome": c.atendente.nome} if c.atendente else None,
            "cliente": {"nome": c.cliente.nome} if c.cliente else None,
            "prioridade": {"descricao": c.prioridade.descricao, "sla_horas": c.prioridade.sla_horas} if c.prioridade else None,
        })
    return result


def get_indicadores_mensais(db: Session, ano: int):
    MESES_PT = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"]
    meses = []
    for mes in range(1, 13):
        inicio = datetime(ano, mes, 1)
        if mes == 12:
            fim = datetime(ano + 1, 1, 1)
        else:
            fim = datetime(ano, mes + 1, 1)

        q = db.query(Chamado).filter(Chamado.data_abertura >= inicio, Chamado.data_abertura < fim)
        total = q.count()
        encerrados = q.filter(Chamado.encerrado == True).count()
        violados = q.filter(Chamado.sla_violado == True).count()
        dentro = q.filter(Chamado.sla_status.in_(["DENTRO", "PROXIMO"])).count()
        reabertos = q.filter(Chamado.reaberto == True).count()

        avg_tma = db.query(func.avg(Chamado.tma_minutos)).filter(
            Chamado.data_abertura >= inicio, Chamado.data_abertura < fim,
            Chamado.tma_minutos.isnot(None), Chamado.encerrado == True
        ).scalar()
        avg_tme = db.query(func.avg(Chamado.tme_minutos)).filter(
            Chamado.data_abertura >= inicio, Chamado.data_abertura < fim,
            Chamado.tme_minutos.isnot(None), Chamado.tme_minutos > 0,
            Chamado.tme_minutos < 43200
        ).scalar()

        com_sla = dentro + violados
        taxa = round((dentro / com_sla) * 100, 1) if com_sla > 0 else None

        meses.append({
            "mes": mes,
            "label": f"{MESES_PT[mes-1]}/{str(ano)[2:]}",
            "total": total,
            "encerrados": encerrados,
            "taxa_resolucao_prazo": taxa,
            "tma_horas": round(avg_tma / 60, 2) if avg_tma else None,
            "tme_minutos": round(avg_tme, 0) if avg_tme else None,
            "chamados_reabertos": reabertos,
            "percentual_reabertos": round((reabertos / total) * 100, 1) if total > 0 else 0,
        })

    tot_total = sum(m["total"] for m in meses)
    tot_enc = sum(m["encerrados"] for m in meses)
    taxas_validas = [m["taxa_resolucao_prazo"] for m in meses if m["taxa_resolucao_prazo"] is not None]
    tmas_validos = [m["tma_horas"] for m in meses if m["tma_horas"] is not None]

    return {
        "ano": ano,
        "meses": meses,
        "totalizador": {
            "total": tot_total,
            "encerrados": tot_enc,
            "taxa_resolucao_prazo": round(sum(taxas_validas) / len(taxas_validas), 1) if taxas_validas else None,
            "tma_horas_medio": round(sum(tmas_validos) / len(tmas_validos), 2) if tmas_validos else None,
        }
    }


def get_comparativo_anual(db: Session, ano_atual: int, ano_anterior: int):
    """Comparativo ano-a-ano de indicadores principais."""
    MESES_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

    def _dados_ano(ano: int):
        meses = []
        total_ano = 0
        enc_ano = 0
        viol_ano = 0
        dentro_ano = 0
        soma_tma = 0
        count_tma = 0
        soma_tme = 0
        count_tme = 0

        for mes in range(1, 13):
            inicio = datetime(ano, mes, 1)
            fim = datetime(ano + 1, 1, 1) if mes == 12 else datetime(ano, mes + 1, 1)

            q = db.query(Chamado).filter(Chamado.data_abertura >= inicio, Chamado.data_abertura < fim)
            total = q.count()
            encerrados = q.filter(Chamado.encerrado == True).count()
            violados = q.filter(Chamado.sla_violado == True).count()
            dentro = q.filter(Chamado.sla_status.in_(["DENTRO", "PROXIMO"])).count()

            avg_tma = db.query(func.avg(Chamado.tma_minutos)).filter(
                Chamado.data_abertura >= inicio, Chamado.data_abertura < fim,
                Chamado.tma_minutos.isnot(None), Chamado.encerrado == True
            ).scalar()
            avg_tme = db.query(func.avg(Chamado.tme_minutos)).filter(
                Chamado.data_abertura >= inicio, Chamado.data_abertura < fim,
                Chamado.tme_minutos.isnot(None), Chamado.tme_minutos > 0,
                Chamado.tme_minutos < 43200
            ).scalar()

            com_sla = dentro + violados
            taxa = round((dentro / com_sla) * 100, 1) if com_sla > 0 else None

            meses.append({
                "mes": mes,
                "label": MESES_PT[mes - 1],
                "total": total,
                "encerrados": encerrados,
                "violados": violados,
                "taxa_sla": taxa,
                "tma_horas": round(avg_tma / 60, 2) if avg_tma else None,
                "tme_minutos": round(avg_tme, 0) if avg_tme else None,
            })

            total_ano += total
            enc_ano += encerrados
            viol_ano += violados
            dentro_ano += dentro
            if avg_tma:
                soma_tma += avg_tma
                count_tma += 1
            if avg_tme:
                soma_tme += avg_tme
                count_tme += 1

        com_sla_total = dentro_ano + viol_ano
        return {
            "ano": ano,
            "meses": meses,
            "totais": {
                "total": total_ano,
                "encerrados": enc_ano,
                "violados": viol_ano,
                "taxa_sla": round((dentro_ano / com_sla_total) * 100, 1) if com_sla_total > 0 else None,
                "tma_horas": round((soma_tma / count_tma) / 60, 2) if count_tma > 0 else None,
                "tme_minutos": round(soma_tme / count_tme, 0) if count_tme > 0 else None,
            }
        }

    def _variacao(atual, anterior):
        if atual is None or anterior is None or anterior == 0:
            return None
        return round(((atual - anterior) / anterior) * 100, 1)

    dados_atual = _dados_ano(ano_atual)
    dados_anterior = _dados_ano(ano_anterior)

    # Comparativo mês a mês
    comparativo_meses = []
    for i in range(12):
        m_atual = dados_atual["meses"][i]
        m_anterior = dados_anterior["meses"][i]
        comparativo_meses.append({
            "mes": m_atual["mes"],
            "label": m_atual["label"],
            "atual": m_atual,
            "anterior": m_anterior,
            "variacao": {
                "total": _variacao(m_atual["total"], m_anterior["total"]),
                "encerrados": _variacao(m_atual["encerrados"], m_anterior["encerrados"]),
                "tma_horas": _variacao(m_atual["tma_horas"], m_anterior["tma_horas"]),
                "tme_minutos": _variacao(m_atual["tme_minutos"], m_anterior["tme_minutos"]),
            }
        })

    return {
        "ano_atual": ano_atual,
        "ano_anterior": ano_anterior,
        "meses": comparativo_meses,
        "totais_atual": dados_atual["totais"],
        "totais_anterior": dados_anterior["totais"],
        "variacao_totais": {
            "total": _variacao(dados_atual["totais"]["total"], dados_anterior["totais"]["total"]),
            "encerrados": _variacao(dados_atual["totais"]["encerrados"], dados_anterior["totais"]["encerrados"]),
            "taxa_sla": _variacao(dados_atual["totais"]["taxa_sla"], dados_anterior["totais"]["taxa_sla"]),
            "tma_horas": _variacao(dados_atual["totais"]["tma_horas"], dados_anterior["totais"]["tma_horas"]),
            "tme_minutos": _variacao(dados_atual["totais"]["tme_minutos"], dados_anterior["totais"]["tme_minutos"]),
        }
    }


def get_chamados_por_dia_anual(db: Session, ano: int, mes: Optional[int] = None):
    """Retorna chamados abertos vs encerrados por dia com filtro de ano e mês opcional."""
    if mes and 1 <= mes <= 12:
        inicio = datetime(ano, mes, 1)
        if mes == 12:
            fim = datetime(ano + 1, 1, 1) - timedelta(seconds=1)
        else:
            fim = datetime(ano, mes + 1, 1) - timedelta(seconds=1)
    else:
        inicio = datetime(ano, 1, 1)
        fim = datetime(ano, 12, 31, 23, 59, 59)

    # Chamados abertos por dia (data_abertura)
    q_abertos = db.query(
        func.date(Chamado.data_abertura).label("data"),
        func.count(Chamado.id).label("total")
    ).filter(
        Chamado.data_abertura >= inicio,
        Chamado.data_abertura <= fim,
    ).group_by(func.date(Chamado.data_abertura)).all()

    # Chamados encerrados por dia (data_encerramento)
    q_encerrados = db.query(
        func.date(Chamado.data_encerramento).label("data"),
        func.count(Chamado.id).label("total")
    ).filter(
        Chamado.data_encerramento.isnot(None),
        Chamado.data_encerramento >= inicio,
        Chamado.data_encerramento <= fim,
    ).group_by(func.date(Chamado.data_encerramento)).all()

    abertos_dict = {str(r[0]): r[1] for r in q_abertos}
    encerrados_dict = {str(r[0]): r[1] for r in q_encerrados}

    # Gerar todos os dias do período
    result = []
    current = inicio.date()
    fim_date = fim.date()
    hoje = datetime.utcnow().date()

    while current <= fim_date and current <= hoje:
        data_str = current.isoformat()
        result.append({
            "data": data_str,
            "abertos": abertos_dict.get(data_str, 0),
            "encerrados": encerrados_dict.get(data_str, 0),
        })
        current += timedelta(days=1)

    return {"ano": ano, "mes": mes, "dias": result}


def get_fcr(db: Session, params: dict):
    """FCR — First Contact Resolution: % de chamados encerrados no mesmo dia de abertura."""
    filters = build_filters(params)
    q = db.query(Chamado).filter(Chamado.data_abertura.isnot(None))
    if filters:
        q = q.filter(*filters)

    total = q.count()
    if total == 0:
        return {"fcr_percentual": None, "fcr_total": 0, "fcr_mesmo_dia": 0}

    mesmo_dia = q.filter(
        Chamado.data_encerramento.isnot(None),
        Chamado.encerrado == True,
        func.date(Chamado.data_abertura) == func.date(Chamado.data_encerramento),
    ).count()

    return {
        "fcr_percentual": round((mesmo_dia / total) * 100, 2),
        "fcr_total": total,
        "fcr_mesmo_dia": mesmo_dia,
    }
