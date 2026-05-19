"""
Testes de precisão do cálculo de SLA (atualizado para SLA progressivo).
Valida horas úteis com dois períodos e classificação de status.

Execute: python -m pytest tests/test_sla_precisao.py -v
"""
from datetime import datetime, date
import pytest
from app.sla.service import (
    calcular_horas_uteis,
    _classificar_status,
)


# ─── Testes de horas úteis (dois períodos: 08-12, 13:12-18) ─────────────────

class TestHorasUteis:

    def test_dia_util_completo_8h48(self):
        """Dia útil completo 08:00-18:00 = 8,8h (4h manhã + 4h48 tarde)."""
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 8, 0), datetime(2026, 1, 12, 18, 0), set()
        ) == 8.8

    def test_sabado_zero_horas(self):
        assert calcular_horas_uteis(
            datetime(2026, 1, 10, 8, 0), datetime(2026, 1, 10, 18, 0), set()
        ) == 0.0

    def test_domingo_zero_horas(self):
        assert calcular_horas_uteis(
            datetime(2026, 1, 11, 8, 0), datetime(2026, 1, 11, 18, 0), set()
        ) == 0.0

    def test_atravessa_fim_de_semana(self):
        """Sex 08:00 → Seg 18:00 = 8.8 + 8.8 = 17.6h."""
        result = calcular_horas_uteis(
            datetime(2026, 1, 9, 8, 0), datetime(2026, 1, 12, 18, 0), set()
        )
        assert result == 17.6

    def test_antes_horario_comercial(self):
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 5, 0), datetime(2026, 1, 12, 8, 0), set()
        ) == 0.0

    def test_apos_horario_comercial(self):
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 18, 0), datetime(2026, 1, 12, 23, 0), set()
        ) == 0.0

    def test_feriado_excluido(self):
        feriados = {date(2026, 1, 12)}
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 8, 0), datetime(2026, 1, 12, 18, 0), feriados
        ) == 0.0

    def test_semana_completa(self):
        """Seg 08:00 → Sex 18:00 = 5 × 8.8 = 44h."""
        result = calcular_horas_uteis(
            datetime(2026, 1, 12, 8, 0), datetime(2026, 1, 16, 18, 0), set()
        )
        assert result == 44.0

    def test_inicio_igual_fim_zero(self):
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 10, 0), datetime(2026, 1, 12, 10, 0), set()
        ) == 0.0

    def test_fim_antes_inicio_zero(self):
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 15, 0), datetime(2026, 1, 12, 10, 0), set()
        ) == 0.0

    def test_intervalo_meia_hora(self):
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 10, 0), datetime(2026, 1, 12, 10, 30), set()
        ) == 0.5

    def test_almoco_zero(self):
        """12:00–13:12 = pausa almoço = 0h."""
        assert calcular_horas_uteis(
            datetime(2026, 1, 12, 12, 0), datetime(2026, 1, 12, 13, 12), set()
        ) == 0.0

    def test_atravessa_almoco(self):
        """11:00–14:00 = 1h manhã + 0h48 tarde = 1.8h."""
        result = calcular_horas_uteis(
            datetime(2026, 1, 12, 11, 0), datetime(2026, 1, 12, 14, 0), set()
        )
        assert result == 1.8


# ─── Testes de classificação de status ───────────────────────────────────────

class TestClassificacaoStatus:

    def test_em_atendimento_ativo(self):
        assert _classificar_status("Em atendimento") == "ativo"

    def test_aberto_pausado(self):
        # "Aberto" não está em STATUS_SLA_ATIVO → pausado (SLA só corre em "Em Atendimento")
        assert _classificar_status("Aberto") == "pausado"

    def test_aguardando_cliente_pausado(self):
        assert _classificar_status("Aguardando cliente") == "pausado"

    def test_aguardando_solicitante_pausado(self):
        assert _classificar_status("Aguardando solicitante") == "pausado"

    def test_encaminhado_fornecedor_pausado(self):
        assert _classificar_status("Encaminhado para fornecedor") == "pausado"

    def test_suspenso_pausado(self):
        assert _classificar_status("Suspenso") == "pausado"

    def test_concluido_encerrado(self):
        assert _classificar_status("Concluído") == "encerrado"

    def test_cancelado_encerrado(self):
        assert _classificar_status("Cancelado") == "encerrado"

    def test_encerrado_encerrado(self):
        assert _classificar_status("Encerrado") == "encerrado"

    def test_fechado_pelo_usuario_encerrado(self):
        assert _classificar_status("Fechado pelo usuário") == "encerrado"

    def test_fechado_por_decurso_encerrado(self):
        assert _classificar_status("Fechado por decurso de prazo") == "encerrado"

    def test_fechado_pelo_admin_encerrado(self):
        assert _classificar_status("Fechado pelo administrador da área") == "encerrado"

    def test_case_insensitive(self):
        assert _classificar_status("EM ATENDIMENTO") == "ativo"
        assert _classificar_status("aguardando SOLICITANTE") == "pausado"
        assert _classificar_status("FECHADO pelo usuário") == "encerrado"
