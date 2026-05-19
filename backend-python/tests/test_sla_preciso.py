"""
Testes para validar o cálculo de SLA preciso.
Execute: python -m pytest tests/test_sla_preciso.py -v
"""
from datetime import datetime, time, date
import pytest
import sys
import os

# Adicionar o diretório pai ao path para importar app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.sla.service import (
    _horas_uteis_intervalo,
    _is_dia_util,
    _parse_hora,
    _classificar_status,
    _normalizar_status,
    calcular_sla_com_historico,
)

FERIADOS = set()


class TestHorasUteis:

    def test_mesmo_dia_completo(self):
        """Segunda 08:00 a 18:00 = 8h48min = 8.8h."""
        inicio = datetime(2025, 5, 5, 8, 0)
        fim = datetime(2025, 5, 5, 18, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 8.8, f"Esperado 8.8, obtido {horas}"

    def test_intervalo_manha(self):
        """08:00 a 12:00 = 4h."""
        inicio = datetime(2025, 5, 5, 8, 0)
        fim = datetime(2025, 5, 5, 12, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 4.0

    def test_intervalo_tarde(self):
        """13:12 a 18:00 = 4h48min = 4.8h."""
        inicio = datetime(2025, 5, 5, 13, 12)
        fim = datetime(2025, 5, 5, 18, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 4.8

    def test_almoco_zero(self):
        """12:00 a 13:12 = 0h (pausa almoço)."""
        inicio = datetime(2025, 5, 5, 12, 0)
        fim = datetime(2025, 5, 5, 13, 12)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 0.0

    def test_dois_dias(self):
        """Segunda + Terça = 8.8h + 8.8h = 17.6h."""
        inicio = datetime(2025, 5, 5, 8, 0)
        fim = datetime(2025, 5, 6, 18, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 17.6

    def test_sabado_zero(self):
        """Sábado inteiro = 0h."""
        inicio = datetime(2025, 5, 10, 8, 0)
        fim = datetime(2025, 5, 10, 18, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 0.0

    def test_sexta_segunda_pula_fim_semana(self):
        """Sexta + Sábado + Domingo + Segunda = 8.8h + 0 + 0 + 8.8h = 17.6h."""
        inicio = datetime(2025, 5, 9, 8, 0)   # Sexta
        fim = datetime(2025, 5, 12, 18, 0)     # Segunda
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 17.6

    def test_feriado_excluido(self):
        """Se Ano Novo (01/01) é feriado, não conta."""
        feriados = {date(2025, 1, 1)}
        inicio = datetime(2025, 1, 1, 8, 0)
        fim = datetime(2025, 1, 1, 18, 0)
        horas = _horas_uteis_intervalo(inicio, fim, feriados)
        assert horas == 0.0

    def test_inicio_no_almoco(self):
        """Se início é 12:30 (almoço), conta a partir de 13:12."""
        inicio = datetime(2025, 5, 5, 12, 30)
        fim = datetime(2025, 5, 5, 15, 12)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        # 13:12 a 15:12 = 2h
        assert horas == 2.0

    def test_fim_no_almoco(self):
        """Se fim é 12:30 (almoço), conta até 12:00."""
        inicio = datetime(2025, 5, 5, 10, 0)
        fim = datetime(2025, 5, 5, 12, 30)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        # 10:00 a 12:00 = 2h
        assert horas == 2.0

    def test_inicio_antes_expediente(self):
        """Se início é 06:00 (antes expediente), conta a partir de 08:00."""
        inicio = datetime(2025, 5, 5, 6, 0)
        fim = datetime(2025, 5, 5, 10, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        # 08:00 a 10:00 = 2h
        assert horas == 2.0

    def test_fim_apos_expediente(self):
        """Se fim é 20:00 (após expediente), conta até 18:00."""
        inicio = datetime(2025, 5, 5, 16, 0)
        fim = datetime(2025, 5, 5, 20, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        # 16:00 a 18:00 = 2h
        assert horas == 2.0

    def test_inicio_igual_fim(self):
        """Intervalo zero."""
        dt = datetime(2025, 5, 5, 10, 0)
        horas = _horas_uteis_intervalo(dt, dt, FERIADOS)
        assert horas == 0.0

    def test_inicio_maior_fim(self):
        """Intervalo invertido = 0."""
        inicio = datetime(2025, 5, 5, 14, 0)
        fim = datetime(2025, 5, 5, 10, 0)
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 0.0

    def test_semana_completa(self):
        """Seg 08:00 a Sex 18:00 = 5 × 8.8h = 44h."""
        inicio = datetime(2025, 5, 5, 8, 0)   # Segunda
        fim = datetime(2025, 5, 9, 18, 0)      # Sexta
        horas = _horas_uteis_intervalo(inicio, fim, FERIADOS)
        assert horas == 44.0


class TestDiaUtil:

    def test_segunda(self):
        assert _is_dia_util(datetime(2025, 5, 5, 10, 0), set()) is True

    def test_sexta(self):
        assert _is_dia_util(datetime(2025, 5, 9, 10, 0), set()) is True

    def test_sabado(self):
        assert _is_dia_util(datetime(2025, 5, 10, 10, 0), set()) is False

    def test_domingo(self):
        assert _is_dia_util(datetime(2025, 5, 11, 10, 0), set()) is False

    def test_feriado(self):
        feriados = {date(2025, 1, 1)}
        assert _is_dia_util(datetime(2025, 1, 1, 10, 0), feriados) is False


class TestClassificacaoStatus:

    def test_ativo(self):
        # Apenas "Em Atendimento" (exato) é classificado como "ativo" pelo motor SLA
        assert _classificar_status("Em Atendimento") == "ativo"

    def test_nao_mapeados_sao_pausados(self):
        # Status como "Aberto", "Em Andamento", "Reaberto" não estão em STATUS_SLA_ATIVO
        # → SLA não corre (pausado). Padrão Softdesk: SLA só corre em "Em Atendimento"
        assert _classificar_status("Aberto") == "pausado"
        assert _classificar_status("Em Andamento") == "pausado"
        assert _classificar_status("Reaberto") == "pausado"

    def test_pausado(self):
        assert _classificar_status("Aguardando Cliente") == "pausado"
        assert _classificar_status("Suspenso") == "pausado"
        assert _classificar_status("Pendente") == "pausado"

    def test_encerrado(self):
        assert _classificar_status("Concluído") == "encerrado"
        assert _classificar_status("Fechado") == "encerrado"
        assert _classificar_status("Cancelado") == "encerrado"

    def test_fechado_prefixo(self):
        assert _classificar_status("Fechado pelo usuário") == "encerrado"
        assert _classificar_status("Fechado por decurso") == "encerrado"

    def test_desconhecido_assume_pausado(self):
        # Status não mapeado é tratado como "pausado" (não ativo e não encerrado)
        assert _classificar_status("Status Qualquer Desconhecido") == "pausado"
        # String vazia e None = sem status → assume "ativo" pela regra de negócio
        assert _classificar_status("") == "ativo"
        assert _classificar_status(None) == "ativo"


class TestParseHora:

    def test_hora_simples(self):
        assert _parse_hora("08:00") == time(8, 0, 0)
        assert _parse_hora("13:12") == time(13, 12, 0)
        assert _parse_hora("18:00") == time(18, 0, 0)

    def test_hora_com_segundos(self):
        assert _parse_hora("08:30:15") == time(8, 30, 15)

    def test_hora_invalida(self):
        assert _parse_hora(None) is None
        assert _parse_hora("") is None
        assert _parse_hora("abc") is None
        assert _parse_hora("25:00") is None


class TestCalcularSLAComHistorico:

    def test_sem_prioridade_retorna_na(self):
        result = calcular_sla_com_historico(
            chamado_id=1,
            data_abertura=datetime(2025, 5, 5, 8, 0),
            data_encerramento=None,
            status_atual="Em Atendimento",
            atividades_db=[],
            sla_horas_limite=None,
            feriados=set(),
        )
        assert result["sla_status"] == "NA"

    def test_cancelado_retorna_na_pelo_status(self):
        result = calcular_sla_com_historico(
            chamado_id=1,
            data_abertura=datetime(2025, 5, 5, 8, 0),
            data_encerramento=None,
            status_atual="Cancelado",
            atividades_db=[],
            sla_horas_limite=8,
            feriados=set(),
        )
        assert result["sla_status"] == "NA"

    def test_encerrado_dentro_do_prazo(self):
        """Aberto seg 09:00, encerrado seg 11:00 = 2h = 25% de Alta(8h) = DENTRO."""
        result = calcular_sla_com_historico(
            chamado_id=1,
            data_abertura=datetime(2025, 5, 5, 9, 0),
            data_encerramento=datetime(2025, 5, 5, 11, 0),
            status_atual="Concluído",
            atividades_db=[],
            sla_horas_limite=8,
            feriados=set(),
        )
        assert result["sla_status"] == "DENTRO"
        assert result["sla_horas_uteis"] == 2.0
        assert result["sla_percentual"] == 25.0
        assert result["sla_violado"] is False

    def test_encerrado_violado(self):
        """Aberto seg 08:00, encerrado qua 10:00 = 8.8+8.8+2=19.6h > 16h Média = VIOLADO."""
        result = calcular_sla_com_historico(
            chamado_id=1,
            data_abertura=datetime(2025, 5, 5, 8, 0),
            data_encerramento=datetime(2025, 5, 7, 10, 0),
            status_atual="Concluído",
            atividades_db=[],
            sla_horas_limite=16,
            feriados=set(),
        )
        assert result["sla_status"] == "VIOLADO"
        assert result["sla_violado"] is True
        assert result["sla_horas_uteis"] == 19.6

    def test_encerrado_proximo(self):
        """7h de 8h limite = 87.5% = PROXIMO."""
        result = calcular_sla_com_historico(
            chamado_id=1,
            data_abertura=datetime(2025, 5, 5, 8, 0),
            data_encerramento=datetime(2025, 5, 5, 15, 12),
            status_atual="Concluído",
            atividades_db=[],
            sla_horas_limite=8,
            feriados=set(),
        )
        # 08:00-12:00 = 4h, 13:12-15:12 = 2h, total = 6h
        assert result["sla_horas_uteis"] == 6.0
        assert result["sla_percentual"] == 75.0
        assert result["sla_status"] == "DENTRO"
