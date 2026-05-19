"""
Testes da arquitetura de SLA progressivo com acumulação por status.

Execute: python -m pytest tests/test_sla_progressivo.py -v
"""
from datetime import datetime, timedelta
import pytest
from unittest.mock import MagicMock
from app.sla.service import (
    calcular_horas_uteis,
    atualizar_sla_progressivo,
    _classificar_status,
    _normalizar_status,
)

FERIADOS = set()


# ─── Testes de horário com dois períodos ──────────────────────────────────────

class TestHorarioDoisPeriodos:

    def test_dia_completo_8h48min(self):
        """08:00–18:00 = 4h manhã + 4h48min tarde = 8,8h."""
        result = calcular_horas_uteis(
            datetime(2026, 5, 7, 8, 0),
            datetime(2026, 5, 7, 18, 0),
            FERIADOS
        )
        assert result == 8.8

    def test_almoco_zero(self):
        """12:00–13:12 = 0h (pausa almoço)."""
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 12, 0),
            datetime(2026, 5, 7, 13, 12),
            FERIADOS
        ) == 0.0

    def test_manha_completa(self):
        """08:00–12:00 = 4h."""
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 8, 0),
            datetime(2026, 5, 7, 12, 0),
            FERIADOS
        ) == 4.0

    def test_tarde_completa(self):
        """13:12–18:00 = 4h48min = 4,8h."""
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 13, 12),
            datetime(2026, 5, 7, 18, 0),
            FERIADOS
        ) == 4.8

    def test_atravessa_almoco(self):
        """11:00–14:00 = 1h (manhã) + 0h48min (tarde) = 1,8h."""
        result = calcular_horas_uteis(
            datetime(2026, 5, 7, 11, 0),
            datetime(2026, 5, 7, 14, 0),
            FERIADOS
        )
        assert result == 1.8

    def test_sabado_zero(self):
        """Sábado 09/05/2026 = 0h."""
        assert calcular_horas_uteis(
            datetime(2026, 5, 9, 8, 0),
            datetime(2026, 5, 9, 18, 0),
            FERIADOS
        ) == 0.0

    def test_fim_semana_excluido(self):
        """Sex 08:00 → Seg 18:00 = 8.8h (sex) + 8.8h (seg) = 17.6h."""
        result = calcular_horas_uteis(
            datetime(2026, 5, 8, 8, 0),   # Sexta
            datetime(2026, 5, 11, 18, 0),  # Segunda
            FERIADOS
        )
        assert result == 17.6

    def test_feriado_excluido(self):
        """Feriado = 0h."""
        from datetime import date
        feriados = {date(2026, 5, 7)}
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 8, 0),
            datetime(2026, 5, 7, 18, 0),
            feriados
        ) == 0.0

    def test_inicio_igual_fim(self):
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 10, 0),
            datetime(2026, 5, 7, 10, 0),
            FERIADOS
        ) == 0.0

    def test_fim_antes_inicio(self):
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 14, 0),
            datetime(2026, 5, 7, 10, 0),
            FERIADOS
        ) == 0.0

    def test_antes_horario_comercial(self):
        """06:00–08:00 = 0h (antes do expediente)."""
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 6, 0),
            datetime(2026, 5, 7, 8, 0),
            FERIADOS
        ) == 0.0

    def test_apos_horario_comercial(self):
        """19:00–21:00 = 0h (após expediente)."""
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 19, 0),
            datetime(2026, 5, 7, 21, 0),
            FERIADOS
        ) == 0.0

    def test_semana_completa(self):
        """Seg 08:00 → Sex 18:00 = 5 × 8.8h = 44h."""
        result = calcular_horas_uteis(
            datetime(2026, 5, 4, 8, 0),   # Segunda
            datetime(2026, 5, 8, 18, 0),  # Sexta
            FERIADOS
        )
        assert result == 44.0

    def test_chamado_19365_aproximado(self):
        """Chamado real #19365: Alta (8h), 11:58, ~58% às ~17:50."""
        horas = calcular_horas_uteis(
            datetime(2026, 5, 7, 11, 58),
            datetime(2026, 5, 7, 17, 50),
            FERIADOS
        )
        percentual = (horas / 8.0) * 100
        # 11:58→12:00 = 2min + 13:12→17:50 = 4h38min = 4.633h → total ~4.667h → 58.3%
        assert 57.0 <= percentual <= 60.0, f"Esperado ~58.3%, obtido {percentual:.1f}%"

    def test_intervalo_meia_hora(self):
        """10:00–10:30 = 0.5h."""
        assert calcular_horas_uteis(
            datetime(2026, 5, 7, 10, 0),
            datetime(2026, 5, 7, 10, 30),
            FERIADOS
        ) == 0.5


# ─── Testes de classificação de status ────────────────────────────────────────

class TestClassificacaoStatus:

    def test_em_atendimento_ativo(self):
        assert _classificar_status("Em Atendimento") == "ativo"

    def test_aberto_pausado(self):
        # "Aberto" não está em STATUS_SLA_ATIVO nem encerrado → pausado
        # (SLA só corre em "Em Atendimento" — padrão Softdesk)
        assert _classificar_status("Aberto") == "pausado"

    def test_aguardando_solicitante_pausado(self):
        assert _classificar_status("Aguardando Solicitante") == "pausado"

    def test_encaminhado_fornecedor_pausado(self):
        assert _classificar_status("Encaminhado para fornecedor") == "pausado"

    def test_concluido_encerrado(self):
        assert _classificar_status("Concluído") == "encerrado"

    def test_fechado_pelo_usuario_encerrado(self):
        assert _classificar_status("Fechado pelo usuário") == "encerrado"

    def test_fechado_por_decurso_encerrado(self):
        assert _classificar_status("Fechado por decurso de prazo") == "encerrado"

    def test_fechado_pelo_admin_encerrado(self):
        assert _classificar_status("Fechado pelo administrador da área") == "encerrado"

    def test_cancelado_encerrado(self):
        assert _classificar_status("Cancelado") == "encerrado"

    def test_desconhecido_pausado(self):
        # Status não mapeado → pausado (conservador: SLA não corre)
        assert _classificar_status("Status inventado XYZ") == "pausado"

    def test_vazio_ativo(self):
        assert _classificar_status("") == "ativo"


# ─── Testes de acumulação progressiva ────────────────────────────────────────

class TestAcumulacaoProgressiva:

    def _make_chamado(self, status="Em Atendimento", abertura=None):
        """Cria um mock de Chamado para testes."""
        c = MagicMock()
        c.codigo = 99999
        c.status_descricao = status
        c.data_abertura = abertura or datetime(2026, 5, 7, 10, 0)
        c.data_encerramento = None
        c.sla_segundos_acumulados = None
        c.sla_status_anterior = None
        c.sla_ultima_sync = None
        c.sla_horas_uteis = None
        c.sla_percentual = None
        c.sla_status = None
        c.sla_violado = False
        return c

    def test_primeira_sync_inicializa_sem_acumular(self):
        """Na primeira sync, apenas inicializa sem acumular."""
        chamado = self._make_chamado()
        agora = datetime(2026, 5, 7, 10, 30)
        atualizar_sla_progressivo(chamado, agora, FERIADOS, sla_horas_limite=8)
        # Primeira sync não acumula — apenas inicializa
        assert chamado.sla_segundos_acumulados == 0.0
        assert chamado.sla_status_anterior == "Em Atendimento"
        assert chamado.sla_ultima_sync == agora

    def test_status_ativo_acumula(self):
        """Status ativo por 30min → acumula 0,5h."""
        chamado = self._make_chamado()
        t0 = datetime(2026, 5, 7, 10, 0)
        t1 = datetime(2026, 5, 7, 10, 30)

        # Pré-inicializado (simula primeira sync já feita)
        chamado.sla_segundos_acumulados = 0.0
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = t0

        # Sync após 30 minutos
        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        assert abs(chamado.sla_horas_uteis - 0.5) < 0.01
        assert chamado.sla_percentual == pytest.approx(6.25, abs=0.1)
        assert chamado.sla_status == "DENTRO"

    def test_status_pausado_nao_acumula(self):
        """Status pausado por 2h → NÃO acumula SLA."""
        chamado = self._make_chamado(status="Aguardando Solicitante")
        t0 = datetime(2026, 5, 7, 10, 0)
        t1 = datetime(2026, 5, 7, 11, 30)  # 1.5h depois

        chamado.sla_segundos_acumulados = 3600.0  # 1h já acumulada antes
        chamado.sla_status_anterior = "Aguardando Solicitante"
        chamado.sla_ultima_sync = t0

        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        # Deve continuar com apenas 1h — não acumulou
        assert abs(chamado.sla_horas_uteis - 1.0) < 0.01

    def test_mudanca_ativo_para_pausado_acumula_ate_mudanca(self):
        """
        Chamado estava ativo, mudou para pausado.
        Deve acumular o tempo da última sync até agora.
        """
        chamado = self._make_chamado(status="Aguardando Solicitante")
        t0 = datetime(2026, 5, 7, 10, 0)
        t1 = datetime(2026, 5, 7, 10, 30)  # 30min depois

        # Na sync anterior estava ativo
        chamado.sla_segundos_acumulados = 0.0
        chamado.sla_status_anterior = "Em Atendimento"  # ← era ativo
        chamado.sla_ultima_sync = t0

        # Agora chegou pausado
        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        # Deve ter acumulado os 30min em que estava ativo
        assert abs(chamado.sla_horas_uteis - 0.5) < 0.01
        # E agora o status anterior é o pausado
        assert chamado.sla_status_anterior == "Aguardando Solicitante"

    def test_reativacao_retoma_acumulacao(self):
        """
        Chamado pausado volta para ativo.
        Na sync do retorno, não acumula o tempo pausado.
        """
        chamado = self._make_chamado(status="Em Atendimento")
        t0 = datetime(2026, 5, 7, 14, 0)
        t1 = datetime(2026, 5, 7, 14, 30)

        # Na sync anterior estava pausado
        chamado.sla_segundos_acumulados = 3600.0  # 1h acumulada antes da pausa
        chamado.sla_status_anterior = "Aguardando Solicitante"  # ← pausado
        chamado.sla_ultima_sync = t0

        # Agora voltou para ativo
        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        # Não deve ter acumulado o tempo pausado — continua em 1h
        assert abs(chamado.sla_horas_uteis - 1.0) < 0.01
        assert chamado.sla_status_anterior == "Em Atendimento"

    def test_reativacao_depois_acumula(self):
        """
        Após reativação, a próxima sync acumula normalmente.
        """
        chamado = self._make_chamado(status="Em Atendimento")
        t0 = datetime(2026, 5, 7, 14, 0)
        t1 = datetime(2026, 5, 7, 14, 30)
        t2 = datetime(2026, 5, 7, 15, 0)

        # Simulando: pausado → ativo
        chamado.sla_segundos_acumulados = 3600.0  # 1h
        chamado.sla_status_anterior = "Aguardando Solicitante"
        chamado.sla_ultima_sync = t0

        # Sync 1: reativação (não acumula tempo pausado)
        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)
        assert abs(chamado.sla_horas_uteis - 1.0) < 0.01

        # Sync 2: já ativo, acumula 30min
        atualizar_sla_progressivo(chamado, t2, FERIADOS, sla_horas_limite=8)
        assert abs(chamado.sla_horas_uteis - 1.5) < 0.01

    def test_sla_violado_apos_limite(self):
        """Chamado ativo que ultrapassou o limite deve marcar VIOLADO."""
        chamado = self._make_chamado()
        # Já tem 8h acumuladas (limite Alta)
        chamado.sla_segundos_acumulados = 8.0 * 3600
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = datetime(2026, 5, 7, 8, 0)

        t1 = datetime(2026, 5, 7, 8, 1)  # 1 minuto depois
        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        assert chamado.sla_status == "VIOLADO"
        assert chamado.sla_violado is True

    def test_proximo_do_sla(self):
        """Chamado com 85% do SLA deve marcar PROXIMO."""
        chamado = self._make_chamado()
        chamado.sla_segundos_acumulados = 6.8 * 3600  # 85% de 8h
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = datetime(2026, 5, 7, 10, 0)

        t1 = datetime(2026, 5, 7, 10, 0, 1)  # quase instantâneo
        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        assert chamado.sla_status == "PROXIMO"
        assert chamado.sla_violado is False

    def test_cancelado_sempre_na(self):
        """Cancelado → status NA independente do acumulado."""
        chamado = self._make_chamado(status="Cancelado")
        chamado.sla_segundos_acumulados = 5.0 * 3600
        chamado.sla_status_anterior = "Cancelado"
        chamado.sla_ultima_sync = datetime(2026, 5, 7, 10, 0)

        atualizar_sla_progressivo(chamado, datetime(2026, 5, 7, 11, 0), FERIADOS, 8)

        assert chamado.sla_status == "NA"
        assert chamado.sla_violado is False

    def test_sem_limite_sempre_na(self):
        """Sem limite de SLA → status NA."""
        chamado = self._make_chamado()
        chamado.sla_segundos_acumulados = 0.0
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = datetime(2026, 5, 7, 10, 0)

        atualizar_sla_progressivo(chamado, datetime(2026, 5, 7, 11, 0), FERIADOS,
                                   sla_horas_limite=None)

        assert chamado.sla_status == "NA"

    def test_nao_acumula_fora_horario(self):
        """Status ativo das 19:00 às 20:00 → não acumula (fora do horário)."""
        chamado = self._make_chamado()
        t0 = datetime(2026, 5, 7, 19, 0)
        t1 = datetime(2026, 5, 7, 20, 0)

        chamado.sla_segundos_acumulados = 0.0
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = t0

        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        assert chamado.sla_horas_uteis == 0.0

    def test_nao_acumula_no_almoco(self):
        """Status ativo das 12:00 às 13:12 → não acumula (almoço)."""
        chamado = self._make_chamado()
        t0 = datetime(2026, 5, 7, 12, 0)
        t1 = datetime(2026, 5, 7, 13, 12)

        chamado.sla_segundos_acumulados = 0.0
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = t0

        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        assert chamado.sla_horas_uteis == 0.0

    def test_nao_acumula_fim_semana(self):
        """Status ativo de sábado a domingo → 0h."""
        chamado = self._make_chamado()
        t0 = datetime(2026, 5, 9, 10, 0)   # Sábado
        t1 = datetime(2026, 5, 10, 18, 0)  # Domingo

        chamado.sla_segundos_acumulados = 0.0
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = t0

        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)

        assert chamado.sla_horas_uteis == 0.0

    def test_cenario_completo_com_pausa(self):
        """
        Cenário do problema original:
        - Aberto às 10:00, ativo
        - Sync 10:30 → status mudou para Aguardando (acumula 30min)
        - Sync 14:00 → ainda pausado (0)
        - Sync 14:00 → retomou ativo (0)
        - Sync 16:00 → ativo (acumula 2h)
        Total: 0.5h + 2h = 2.5h
        """
        chamado = self._make_chamado(status="Em Atendimento")

        # Primeira sync inicializa
        t0 = datetime(2026, 5, 7, 10, 0)
        chamado.sla_segundos_acumulados = 0.0
        chamado.sla_status_anterior = "Em Atendimento"
        chamado.sla_ultima_sync = t0

        # Sync às 10:30 — status mudou para pausado (acumula 30min de ativo)
        chamado.status_descricao = "Aguardando Solicitante"
        t1 = datetime(2026, 5, 7, 10, 30)
        atualizar_sla_progressivo(chamado, t1, FERIADOS, sla_horas_limite=8)
        assert abs(chamado.sla_horas_uteis - 0.5) < 0.01

        # Sync às 14:00 — retomou ativo (não acumula tempo pausado)
        chamado.status_descricao = "Em Atendimento"
        t2 = datetime(2026, 5, 7, 14, 0)
        atualizar_sla_progressivo(chamado, t2, FERIADOS, sla_horas_limite=8)
        assert abs(chamado.sla_horas_uteis - 0.5) < 0.01  # Sem mudança

        # Sync às 16:00 — ativo por 2h (acumula 2h)
        chamado.status_descricao = "Em Atendimento"
        t3 = datetime(2026, 5, 7, 16, 0)
        atualizar_sla_progressivo(chamado, t3, FERIADOS, sla_horas_limite=8)
        assert abs(chamado.sla_horas_uteis - 2.5) < 0.01

        # Percentual: 2.5/8 = 31.25%
        assert chamado.sla_percentual == pytest.approx(31.25, abs=0.1)
        assert chamado.sla_status == "DENTRO"

    def test_limites_sla_corretos(self):
        """Verifica os limites de SLA definidos."""
        from app.sla.service import SLA_LIMITES_HORAS
        assert SLA_LIMITES_HORAS["Crítica"] == 4
        assert SLA_LIMITES_HORAS["Alta"] == 8
        assert SLA_LIMITES_HORAS["Média"] == 16
        assert SLA_LIMITES_HORAS["Baixa"] == 24
