from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import Optional
from io import BytesIO
from app.database import get_db
from app.auth.dependencies import require_auth
from app.dashboard import service as svc

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def get_params(
    data_inicio: Optional[str] = Query(None),
    data_fim: Optional[str] = Query(None),
    cliente_id: Optional[str] = Query(None),
    atendente_id: Optional[str] = Query(None),
    filial_id: Optional[str] = Query(None),
    categoria_id: Optional[str] = Query(None),
    prioridade_id: Optional[str] = Query(None),
    tipo_chamado_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    sla_status: Optional[str] = Query(None),
    encerrado: Optional[str] = Query(None),
):
    return {
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "cliente_id": cliente_id,
        "atendente_id": atendente_id,
        "filial_id": filial_id,
        "categoria_id": categoria_id,
        "prioridade_id": prioridade_id,
        "tipo_chamado_id": tipo_chamado_id,
        "status": status,
        "sla_status": sla_status,
        "encerrado": encerrado,
    }


@router.get("/kpis")
def kpis(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_kpis(db, params)


@router.get("/status")
def status_dist(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_distribuicao_status(db, params)


@router.get("/prioridade")
def prioridade(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_distribuicao_prioridade(db, params)


@router.get("/serie-diaria")
def serie_diaria(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_serie_diaria(db, params)


@router.get("/serie-mensal")
def serie_mensal(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_serie_mensal(db, params)


@router.get("/ranking-atendentes")
def ranking_atendentes(
    limit: int = Query(10),
    params=Depends(get_params),
    db: Session = Depends(get_db),
    user=Depends(require_auth)
):
    return svc.get_ranking_atendentes(db, params, limit)


@router.get("/ranking-clientes")
def ranking_clientes(
    limit: int = Query(10),
    params=Depends(get_params),
    db: Session = Depends(get_db),
    user=Depends(require_auth)
):
    return svc.get_ranking_clientes(db, params, limit)


@router.get("/heatmap")
def heatmap(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_heatmap(db, params)


@router.get("/metricas-prioridade")
def metricas_prioridade(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_metricas_prioridade(db, params)


@router.get("/chamados")
def chamados(
    page: int = Query(1),
    page_size: int = Query(50),
    busca: Optional[str] = Query(None, description="Busca por numero do chamado ou titulo"),
    params=Depends(get_params),
    db: Session = Depends(get_db),
    user=Depends(require_auth)
):
    if busca:
        params["busca"] = busca
    return svc.get_chamados_paginado(db, params, page, page_size)


@router.get("/filtros")
def filtros(db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_filtros_disponiveis(db)


@router.get("/sla-risco")
def sla_risco(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_sla_risco(db, params)


@router.get("/indicadores-mensais/{ano}")
def indicadores_mensais(ano: int, db: Session = Depends(get_db), user=Depends(require_auth)):
    return svc.get_indicadores_mensais(db, ano)


@router.get("/comparativo-anual")
def comparativo_anual(
    ano_atual: int = Query(...),
    ano_anterior: int = Query(...),
    db: Session = Depends(get_db),
    user=Depends(require_auth),
):
    return svc.get_comparativo_anual(db, ano_atual, ano_anterior)


@router.get("/chamados-por-dia-anual")
def chamados_por_dia_anual(
    ano: int = Query(..., ge=2024, le=2030),
    mes: Optional[int] = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
    user=Depends(require_auth),
):
    """Retorna chamados abertos vs encerrados por dia com filtro de ano e mês opcional."""
    return svc.get_chamados_por_dia_anual(db, ano, mes)


@router.get("/fcr")
def fcr(params=Depends(get_params), db: Session = Depends(get_db), user=Depends(require_auth)):
    """FCR — First Contact Resolution."""
    return svc.get_fcr(db, params)


@router.get("/relatorio-excel")
def relatorio_excel(
    data_inicio: str = Query(...),
    data_fim: str = Query(...),
    db: Session = Depends(get_db),
    user=Depends(require_auth),
):
    """Gera relatório em Excel (.xlsx) com apenas métricas gerais do período."""
    from datetime import datetime as dt
    from app.models import Chamado

    try:
        inicio = dt.strptime(data_inicio, "%Y-%m-%d")
        fim = dt.strptime(data_fim, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
    except ValueError:
        raise HTTPException(status_code=400, detail="Datas inválidas (formato: YYYY-MM-DD)")

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        raise HTTPException(status_code=500, detail="openpyxl não instalado")

    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório"

    header_fill = PatternFill(start_color="16A69F", end_color="16A69F", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    label_font = Font(bold=True, size=11)
    value_font = Font(size=11, bold=True)

    # Título
    ws["A1"] = "DASHBOARD GERENCIAL — RELATÓRIO DE MÉTRICAS"
    ws["A1"].font = Font(bold=True, size=14)
    ws.merge_cells("A1:C1")
    ws["A2"] = f"Período: {data_inicio} a {data_fim}"
    ws["A2"].font = Font(size=11, color="666666")
    ws.merge_cells("A2:C2")

    from sqlalchemy import func as sqlfunc

    # Dados
    total_chamados = db.query(Chamado).filter(
        Chamado.data_abertura >= inicio, Chamado.data_abertura <= fim
    ).count()
    encerrados = db.query(Chamado).filter(
        Chamado.data_encerramento.isnot(None),
        Chamado.data_encerramento >= inicio, Chamado.data_encerramento <= fim,
        Chamado.encerrado == True,
    ).count()
    sla_dentro = db.query(Chamado).filter(
        Chamado.data_abertura >= inicio, Chamado.data_abertura <= fim,
        Chamado.sla_status == "DENTRO",
    ).count()
    sla_proximo = db.query(Chamado).filter(
        Chamado.data_abertura >= inicio, Chamado.data_abertura <= fim,
        Chamado.sla_status == "PROXIMO",
    ).count()
    sla_violado = db.query(Chamado).filter(
        Chamado.data_abertura >= inicio, Chamado.data_abertura <= fim,
        Chamado.sla_status == "VIOLADO",
    ).count()
    avg_tma = db.query(sqlfunc.avg(Chamado.tma_minutos)).filter(
        Chamado.data_abertura >= inicio, Chamado.data_abertura <= fim,
        Chamado.tma_minutos.isnot(None), Chamado.tma_minutos > 0,
    ).scalar()
    avg_tme = db.query(sqlfunc.avg(Chamado.tme_minutos)).filter(
        Chamado.data_abertura >= inicio, Chamado.data_abertura <= fim,
        Chamado.tme_minutos.isnot(None), Chamado.tme_minutos > 0,
    ).scalar()
    fcr_mesmo_dia = db.query(Chamado).filter(
        Chamado.data_abertura >= inicio, Chamado.data_abertura <= fim,
        Chamado.data_encerramento.isnot(None),
        Chamado.encerrado == True,
        sqlfunc.date(Chamado.data_abertura) == sqlfunc.date(Chamado.data_encerramento),
    ).count()
    fcr_pct = round((fcr_mesmo_dia / total_chamados * 100), 1) if total_chamados > 0 else 0

    # ─── Seção 1: Métricas gerais ────────────────────────────
    row = 4
    ws.cell(row=row, column=1, value="MÉTRICAS GERAIS").font = header_font
    ws.cell(row=row, column=1).fill = header_fill
    ws.cell(row=row, column=2).fill = header_fill
    ws.cell(row=row, column=3).fill = header_fill
    ws.merge_cells(f"A{row}:C{row}")
    row += 1

    metricas_gerais = [
        ("Total de chamados", total_chamados),
        ("Chamados encerrados", encerrados),
        ("Taxa de resolução", f"{round(encerrados / total_chamados * 100, 1) if total_chamados > 0 else 0}%"),
        ("FCR (First Contact Resolution)", f"{fcr_pct}%"),
    ]
    for label, valor in metricas_gerais:
        ws.cell(row=row, column=1, value=label).font = label_font
        ws.cell(row=row, column=2, value=str(valor)).font = value_font
        ws.cell(row=row, column=2).alignment = Alignment(horizontal="right")
        row += 1

    # ─── Seção 2: Análise de SLA ─────────────────────────────
    row += 1
    ws.cell(row=row, column=1, value="ANÁLISE DE SLA").font = header_font
    ws.cell(row=row, column=1).fill = header_fill
    ws.cell(row=row, column=2).fill = header_fill
    ws.cell(row=row, column=3).fill = header_fill
    ws.merge_cells(f"A{row}:C{row}")
    row += 1

    sla_metricas = [
        ("SLA — Dentro do prazo", sla_dentro),
        ("SLA — Próximo (80–99%)", sla_proximo),
        ("SLA — Violado (≥100%)", sla_violado),
        ("Taxa de SLA ok", f"{round((sla_dentro / total_chamados * 100), 1) if total_chamados > 0 else 0}%"),
    ]
    for label, valor in sla_metricas:
        ws.cell(row=row, column=1, value=label).font = label_font
        ws.cell(row=row, column=2, value=str(valor)).font = value_font
        ws.cell(row=row, column=2).alignment = Alignment(horizontal="right")
        row += 1

    # ─── Seção 3: Tempos médios ──────────────────────────────
    row += 1
    ws.cell(row=row, column=1, value="TEMPOS MÉDIOS").font = header_font
    ws.cell(row=row, column=1).fill = header_fill
    ws.cell(row=row, column=2).fill = header_fill
    ws.cell(row=row, column=3).fill = header_fill
    ws.merge_cells(f"A{row}:C{row}")
    row += 1

    tma_min_val = round(avg_tma, 0) if avg_tma else 0
    tme_min_val = round(avg_tme, 0) if avg_tme else 0
    tempos = [
        ("TMA (Tempo Médio de Atendimento)", f"{int(tma_min_val)} minutos"),
        ("TMA em horas", f"{round(tma_min_val / 60, 2)} horas" if tma_min_val else "—"),
        ("TME (Tempo Médio de Espera)", f"{int(tme_min_val)} minutos"),
        ("TME em horas", f"{round(tme_min_val / 60, 2)} horas" if tme_min_val else "—"),
    ]
    for label, valor in tempos:
        ws.cell(row=row, column=1, value=label).font = label_font
        ws.cell(row=row, column=2, value=str(valor)).font = value_font
        ws.cell(row=row, column=2).alignment = Alignment(horizontal="right")
        row += 1

    # Larguras de coluna
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 10

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=relatorio_{data_inicio}_a_{data_fim}.xlsx"}
    )
