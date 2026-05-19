"""
Testes unitários — Motor de SLA Comercial (padrão Softdesk).

Cobertura:
  - Janela comercial: 08:00–12:00 e 13:12–18:00
  - Pausa de almoço: 12:00–13:12 não contabilizada
  - Dias úteis: seg–sex apenas
  - Feriados nacionais brasileiros
  - Chamados que cruzam finais de semana
  - Chamados abertos antes do almoço e fechados depois
  - Chamados que cruzam múltiplos dias úteis
  - Desconto de suspensão via _calcular_campos_derivados
  - Modelo progressivo: atualizar_sla_progressivo
  - Helpers de timezone e parse

Execução:
    cd backend-python
    python -m pytest tests/test_sla_comercial.py -v
"""

import pytest
from datetime import datetime, date, timedelta
from unittest.mock import MagicMock

from app.sla.service import (
    calcular_horas_uteis,
    _horas_uteis_entre,
    _to_brt_naive,
    _is_dia_util,
    _is_status_ativo,
    _classificar_status,
    _parse_hms_para_segundos,
    _calcular_campos_derivados,
    atualizar_sla_progressivo,
    SLA_LIMITES_HORAS,
    PERIODOS_UTEIS,
)


# ─── Fixtures de feriados ──────────────────────────────────────────────────────

FERIADOS: set[date] = {
    # 2026
    date(2026, 1, 1),   # Confraternização Universal (quinta)
    date(2026, 2, 16),  # Carnaval — segunda
    date(2026, 2, 17),  # Carnaval — terça
    date(2026, 4, 3),   # Sexta-feira Santa
    date(2026, 4, 21),  # Tiradentes (terça)
    date(2026, 5, 1),   # Dia do Trabalho (sexta)
    date(2026, 6, 4),   # Corpus Christi (quinta)
    date(2026, 9, 7),   # Independência (segunda)
    date(2026, 10, 12), # N. S. Aparecida (segunda)
    date(2026, 11, 2),  # Finados (segunda)
    date(2026, 11, 15), # Proclamação da República (domingo — não afeta)
    date(2026, 11, 20), # Consciência Negra (sexta)
    date(2026, 12, 25), # Natal (sexta)
    # 2025
    date(2025, 1, 1),
    date(2025, 3, 3),
    date(2025, 3, 4),
    date(2025, 4, 18),
    date(2025, 4, 21),
    date(2025, 5, 1),
    date(2025, 6, 19),
    date(2025, 9, 7),
    date(2025, 10, 12),
    date(2025, 11, 2),
    date(2025, 11, 20),
    date(2025, 12, 25),
}

FERIADOS_VAZIO: set[date] = set()


# ═══════════════════════════════════════════════════════════════════════════════
#  1. Helpers básicos
# ═══════════════════════════════════════════════════════════════════════════════

class TestHelpers:

    def test_parse_hms_segundos_completo(self):
        assert _parse_hms_para_segundos("01:30:00") == 5400

    def test_parse_hms_segundos_sem_segundos(self):
        assert _parse_hms_para_segundos("00:29") == 1740

    def test_parse_hms_segundos_zero(self):
        assert _parse_hms_para_segundos("00:00:00") == 0

    def test_parse_hms_segundos_none(self):
        assert _parse_hms_para_segundos(None) == 0

    def test_parse_hms_segundos_invalido(self):
        assert _parse_hms_para_segundos("abc") == 0

    def test_to_brt_naive_ja_naive(self):
        dt = datetime(2026, 5, 15, 10, 0)
        assert _to_brt_naive(dt) == dt

    def test_to_brt_naive_none(self):
        assert _to_brt_naive(None) is None

    def test_is_dia_util_segunda(self):
        assert _is_dia_util(date(2026, 5, 18), FERIADOS_VAZIO) is True  # segunda

    def test_is_dia_util_sabado(self):
        assert _is_dia_util(date(2026, 5, 16), FERIADOS_VAZIO) is False  # sábado

    def test_is_dia_util_domingo(self):
        assert _is_dia_util(date(2026, 5, 17), FERIADOS_VAZIO) is False  # domingo

    def test_is_dia_util_feriado(self):
        # Tiradentes 2026 = 21/04 (terça-feira)
        assert _is_dia_util(date(2026, 4, 21), FERIADOS) is False

    def test_status_ativo_em_atendimento(self):
        assert _is_status_ativo("Em Atendimento") is True
        assert _is_status_ativo("em atendimento") is True

    def test_status_ativo_aguardando(self):
        assert _is_status_ativo("Aguardando retorno do usuário") is False

    def test_status_ativo_vazio(self):
        assert _is_status_ativo("") is False

    def test_classificar_status_encerrado(self):
        assert _classificar_status("Concluído") == "encerrado"
        assert _classificar_status("cancelado") == "encerrado"
        assert _classificar_status("Fechado - Resolvido") == "encerrado"

    def test_classificar_status_pausado(self):
        assert _classificar_status("Aguardando retorno") == "pausado"

    def test_classificar_status_ativo(self):
        assert _classificar_status("Em Atendimento") == "ativo"


# ═══════════════════════════════════════════════════════════════════════════════
#  2. Janela comercial e almoço
# ═══════════════════════════════════════════════════════════════════════════════

class TestJanelaComercial:

    def test_manha_completa(self):
        """08:00–12:00 = 4h exatas."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 8, 0),
            datetime(2026, 5, 18, 12, 0),
            FERIADOS_VAZIO,
        )
        assert r == 4.0

    def test_tarde_completa(self):
        """13:12–18:00 = 4h48min = 4.8h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 13, 12),
            datetime(2026, 5, 18, 18, 0),
            FERIADOS_VAZIO,
        )
        assert r == 4.8

    def test_dia_util_completo(self):
        """08:00–18:00 = 8.8h (exclui 1h12min de almoço)."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 8, 0),
            datetime(2026, 5, 18, 18, 0),
            FERIADOS_VAZIO,
        )
        assert r == 8.8

    def test_almoco_nao_conta(self):
        """08:00–14:00 = 4h (manhã) + 0h48min (tarde de 13:12 a 14:00) = 4.8h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 8, 0),
            datetime(2026, 5, 18, 14, 0),
            FERIADOS_VAZIO,
        )
        # 12:00-13:12 não conta; 13:12-14:00 = 48min = 0.8h; total = 4.8h
        assert r == pytest.approx(4.8, abs=0.001)

    def test_abertura_durante_almoco(self):
        """Chamado aberto às 12:30 (durante almoço) começa a contar às 13:12."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 12, 30),
            datetime(2026, 5, 18, 15, 12),
            FERIADOS_VAZIO,
        )
        # 13:12–15:12 = 2h
        assert r == pytest.approx(2.0, abs=0.001)

    def test_abertura_antes_comercial(self):
        """Chamado aberto às 07:00 — conta só a partir das 08:00."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 7, 0),
            datetime(2026, 5, 18, 10, 0),
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(2.0, abs=0.001)

    def test_encerramento_apos_comercial(self):
        """Chamado encerrado às 19:00 — conta só até 18:00."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 16, 0),
            datetime(2026, 5, 18, 19, 0),
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(2.0, abs=0.001)

    def test_inicio_igual_fim(self):
        """Intervalo zero → 0h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 10, 0),
            datetime(2026, 5, 18, 10, 0),
            FERIADOS_VAZIO,
        )
        assert r == 0.0

    def test_inicio_maior_que_fim(self):
        """Intervalo invertido → 0h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 12, 0),
            datetime(2026, 5, 18, 10, 0),
            FERIADOS_VAZIO,
        )
        assert r == 0.0


# ═══════════════════════════════════════════════════════════════════════════════
#  3. Chamado cruzando dia do chamado #19446 (caso real)
# ═══════════════════════════════════════════════════════════════════════════════

class TestChamado19446:
    """
    Chamado aberto 14/05/2026 (quarta) às 16:02:44.
    SLA de resolução: Alta = 8h úteis.
    Suspensão: 00:29:59 ≈ 1799s.

    Deadline calculado pelo Softdesk: 15/05 às 15:44 (inclui extensão por suspensão).
    """

    ABERTURA = datetime(2026, 5, 14, 16, 2, 44)
    SUSPENSAO_SEG = 1799  # 00:29:59

    def test_horas_uteis_dia1_ate_fim_expediente(self):
        """14/05 16:02:44 → 18:00 = 1h57m16s ≈ 1.954h."""
        r = calcular_horas_uteis(
            self.ABERTURA,
            datetime(2026, 5, 14, 18, 0),
            FERIADOS,
        )
        assert r == pytest.approx(1.954, abs=0.01)

    def test_horas_uteis_dia_completo_15_05(self):
        """15/05 é quinta normal: 8.8h úteis."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 15, 8, 0),
            datetime(2026, 5, 15, 18, 0),
            FERIADOS,
        )
        assert r == 8.8

    def test_horas_uteis_abertura_ate_14h26(self):
        """Abertura 14/05 16:02:44 até 15/05 14:26 ≈ 7.19h bruto."""
        r = calcular_horas_uteis(
            self.ABERTURA,
            datetime(2026, 5, 15, 14, 26),
            FERIADOS,
        )
        # Dia 1: ~1.954h | Dia 2 manhã: 4h | Dia 2 tarde 13:12–14:26: ~1.233h ≈ 7.19h
        assert r == pytest.approx(7.19, abs=0.05)

    def test_desconto_suspensao_resulta_dentro_do_sla(self):
        """
        7.19h bruto − 0.50h suspensão ≈ 6.69h líquido.
        6.69 / 8.0 = 83.6% → PROXIMO (não VIOLADO).
        """
        bruto_seg   = int(7.19 * 3600)
        liquido_seg = max(0, bruto_seg - self.SUSPENSAO_SEG)
        horas       = liquido_seg / 3600.0
        percentual  = round((horas / 8.0) * 100, 2)

        assert horas      == pytest.approx(6.69, abs=0.05)
        assert percentual == pytest.approx(83.6, abs=1.0)
        assert percentual < 100.0


# ═══════════════════════════════════════════════════════════════════════════════
#  4. Finais de semana
# ═══════════════════════════════════════════════════════════════════════════════

class TestFinaisDeSemana:

    def test_sexta_para_segunda_pula_fim_de_semana(self):
        """Sexta 08:00 → segunda 18:00 = 2 × 8.8h = 17.6h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 15, 8, 0),   # sexta
            datetime(2026, 5, 18, 18, 0),   # segunda
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(17.6, abs=0.001)

    def test_sexta_tarde_para_segunda_manha(self):
        """Sexta 16:00 → segunda 10:00 = 2h + 2h = 4h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 15, 16, 0),  # sexta 16:00
            datetime(2026, 5, 18, 10, 0),  # segunda 10:00
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(4.0, abs=0.001)

    def test_sabado_nao_conta(self):
        """Chamado criado sábado às 10:00 e consultado no mesmo dia às 15:00 = 0h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 16, 10, 0),  # sábado
            datetime(2026, 5, 16, 15, 0),  # sábado
            FERIADOS_VAZIO,
        )
        assert r == 0.0

    def test_domingo_nao_conta(self):
        """Chamado consultado domingo = 0h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 17, 8, 0),   # domingo
            datetime(2026, 5, 17, 18, 0),  # domingo
            FERIADOS_VAZIO,
        )
        assert r == 0.0

    def test_tres_dias_uteis(self):
        """Seg 08:00 → qua 18:00 = 3 × 8.8h = 26.4h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 8, 0),   # segunda
            datetime(2026, 5, 20, 18, 0),  # quarta
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(26.4, abs=0.001)

    def test_semana_completa(self):
        """Seg 08:00 → sex 18:00 = 5 × 8.8h = 44h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 8, 0),   # segunda
            datetime(2026, 5, 22, 18, 0),  # sexta
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(44.0, abs=0.001)

    def test_cruzando_dois_fins_de_semana(self):
        """
        Seg 08:00 → seg seguinte 18:00 = 6 dias úteis (Seg–Sex + Seg) = 52.8h.
        O intervalo de 7 dias calendário contém 2 fins de semana mas apenas
        6 dias úteis: Seg/Ter/Qua/Qui/Sex da semana 1 + Seg da semana 2.
        """
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 8, 0),   # segunda
            datetime(2026, 5, 25, 18, 0),  # segunda seguinte
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(52.8, abs=0.001)

    def test_duas_semanas_completas(self):
        """Seg 08:00 → sex+1 semana 18:00 = 10 dias úteis = 88h."""
        r = calcular_horas_uteis(
            datetime(2026, 5, 18, 8, 0),   # segunda
            datetime(2026, 5, 29, 18, 0),  # sexta da semana seguinte
            FERIADOS_VAZIO,
        )
        assert r == pytest.approx(88.0, abs=0.001)


# ═══════════════════════════════════════════════════════════════════════════════
#  5. Feriados nacionais
# ═══════════════════════════════════════════════════════════════════════════════

class TestFeriados:

    def test_tiradentes_2026(self):
        """21/04/2026 (terça) = feriado → não conta."""
        r = calcular_horas_uteis(
            datetime(2026, 4, 20, 8, 0),   # segunda antes
            datetime(2026, 4, 22, 18, 0),  # quarta depois
            FERIADOS,
        )
        # Seg (8.8h) + Ter feriado (0h) + Qua (8.8h) = 17.6h
        assert r == pytest.approx(17.6, abs=0.001)

    def test_confraternizacao_2026(self):
        """01/01/2026 (quinta) = feriado → não conta."""
        r = calcular_horas_uteis(
            datetime(2025, 12, 31, 8, 0),  # quarta
            datetime(2026, 1, 2, 18, 0),   # sexta
            FERIADOS,
        )
        # Qua (8.8h) + Qui feriado (0h) + Sex (8.8h) = 17.6h
        assert r == pytest.approx(17.6, abs=0.001)

    def test_carnaval_2026(self):
        """16–17/02/2026 (seg–ter) = feriado → não contam."""
        r = calcular_horas_uteis(
            datetime(2026, 2, 13, 8, 0),   # sexta antes
            datetime(2026, 2, 18, 18, 0),  # quarta depois
            FERIADOS,
        )
        # Sex (8.8h) + Seg feriado (0h) + Ter feriado (0h) + Qua (8.8h) = 17.6h
        assert r == pytest.approx(17.6, abs=0.001)

    def test_natal_2026(self):
        """25/12/2026 (sexta) = feriado → não conta."""
        r = calcular_horas_uteis(
            datetime(2026, 12, 24, 8, 0),  # quinta
            datetime(2026, 12, 25, 18, 0), # sexta feriado
            FERIADOS,
        )
        # Qui (8.8h) + Sex feriado (0h) = 8.8h
        assert r == pytest.approx(8.8, abs=0.001)

    def test_sem_feriados_conta_normalmente(self):
        """Sem lista de feriados: 01/01/2026 conta normalmente."""
        r = calcular_horas_uteis(
            datetime(2026, 1, 1, 8, 0),
            datetime(2026, 1, 1, 18, 0),
            FERIADOS_VAZIO,  # sem feriados
        )
        assert r == pytest.approx(8.8, abs=0.001)

    def test_corpus_christi_2026(self):
        """04/06/2026 (quinta) = feriado → não conta."""
        r = calcular_horas_uteis(
            datetime(2026, 6, 3, 8, 0),    # quarta
            datetime(2026, 6, 5, 18, 0),   # sexta
            FERIADOS,
        )
        # Qua (8.8h) + Qui feriado (0h) + Sex (8.8h) = 17.6h
        assert r == pytest.approx(17.6, abs=0.001)


# ═══════════════════════════════════════════════════════════════════════════════
#  6. _calcular_campos_derivados — desconto de suspensão
# ═══════════════════════════════════════════════════════════════════════════════

class TestCalcularCamposDerivados:

    def _make_chamado(self, acumulado_seg: int, suspensao_usuario_seg: int = 0,
                      suspensao_fornecedor_seg: int = 0, status: str = "Em Atendimento"):
        ch = MagicMock()
        ch.sla_segundos_acumulados      = acumulado_seg
        ch.suspensao_usuario_segundos   = suspensao_usuario_seg
        ch.suspensao_fornecedor_segundos = suspensao_fornecedor_seg
        ch.status_descricao             = status
        return ch

    def test_sem_suspensao_dentro(self):
        """5h / 8h = 62.5% → DENTRO."""
        ch = self._make_chamado(acumulado_seg=5 * 3600)
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_status    == "DENTRO"
        assert ch.sla_violado   is False
        assert ch.sla_percentual == pytest.approx(62.5, abs=0.01)

    def test_com_suspensao_resulta_dentro(self):
        """7h acumulado − 0.5h suspensão = 6.5h. 6.5/8 = 81.25% → PROXIMO."""
        ch = self._make_chamado(
            acumulado_seg=7 * 3600,
            suspensao_usuario_seg=1800,  # 30min
        )
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_status    == "PROXIMO"
        assert ch.sla_violado   is False
        assert ch.sla_percentual == pytest.approx(81.25, abs=0.01)

    def test_acumulado_maior_que_sla_sem_suspensao(self):
        """9h acumulado / 8h = 112.5% → VIOLADO."""
        ch = self._make_chamado(acumulado_seg=9 * 3600)
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_status  == "VIOLADO"
        assert ch.sla_violado is True

    def test_suspensao_zera_violacao(self):
        """9h acumulado − 1.5h suspensão = 7.5h. 7.5/8 = 93.75% → PROXIMO."""
        ch = self._make_chamado(
            acumulado_seg=9 * 3600,
            suspensao_usuario_seg=int(1.5 * 3600),
        )
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_status  == "PROXIMO"
        assert ch.sla_violado is False

    def test_suspensao_nao_vai_negativa(self):
        """Suspensão maior que acumulado → 0h (nunca negativo)."""
        ch = self._make_chamado(
            acumulado_seg=1800,
            suspensao_usuario_seg=3600,
        )
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_horas_uteis == 0.0
        assert ch.sla_percentual  == 0.0
        assert ch.sla_status      == "DENTRO"

    def test_cancelado_retorna_na(self):
        ch = self._make_chamado(acumulado_seg=5 * 3600, status="cancelado")
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_status  == "NA"
        assert ch.sla_violado is False

    def test_sem_limite_retorna_na(self):
        ch = self._make_chamado(acumulado_seg=5 * 3600)
        _calcular_campos_derivados(ch, None)
        assert ch.sla_status  == "NA"
        assert ch.sla_violado is False

    def test_limite_zero_retorna_na(self):
        ch = self._make_chamado(acumulado_seg=5 * 3600)
        _calcular_campos_derivados(ch, 0.0)
        assert ch.sla_status  == "NA"

    def test_proximo_exato_80_pct(self):
        """6.4h / 8h = 80.0% → PROXIMO (limiar inferior)."""
        ch = self._make_chamado(acumulado_seg=int(6.4 * 3600))
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_status == "PROXIMO"

    def test_violado_exato_100_pct(self):
        """8.0h / 8h = 100% → VIOLADO (limiar)."""
        ch = self._make_chamado(acumulado_seg=8 * 3600)
        _calcular_campos_derivados(ch, 8.0)
        assert ch.sla_status  == "VIOLADO"
        assert ch.sla_violado is True


# ═══════════════════════════════════════════════════════════════════════════════
#  7. atualizar_sla_progressivo — acumulação incremental
# ═══════════════════════════════════════════════════════════════════════════════

class TestAtualizarSlaProgressivo:

    def _make_chamado(
        self,
        status: str = "Em Atendimento",
        status_anterior: str | None = None,
        ultima_sync: datetime | None = None,
        acumulado: float = 0.0,
        suspensao: int = 0,
    ):
        ch = MagicMock()
        ch.codigo                         = 99999
        ch.status_descricao               = status
        ch.sla_status_anterior            = status_anterior
        ch.sla_ultima_sync                = ultima_sync
        ch.sla_segundos_acumulados        = acumulado
        ch.suspensao_usuario_segundos     = suspensao
        ch.suspensao_fornecedor_segundos  = 0
        return ch

    def test_primeira_sync_inicializa(self):
        ch   = self._make_chamado(ultima_sync=None)
        agora = datetime(2026, 5, 18, 9, 0)
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_segundos_acumulados == 0
        assert ch.sla_status_anterior     == "Em Atendimento"
        assert ch.sla_ultima_sync         == agora

    def test_acumula_quando_estava_em_atendimento(self):
        """Status anterior = Em Atendimento → acumula 1h."""
        ultima = datetime(2026, 5, 18, 9, 0)
        agora  = datetime(2026, 5, 18, 10, 0)
        ch = self._make_chamado(
            status="Em Atendimento",
            status_anterior="Em Atendimento",
            ultima_sync=ultima,
            acumulado=0,
        )
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_segundos_acumulados == pytest.approx(3600, abs=10)

    def test_nao_acumula_quando_estava_pausado(self):
        """Status anterior = Aguardando → não acumula."""
        ultima = datetime(2026, 5, 18, 9, 0)
        agora  = datetime(2026, 5, 18, 10, 0)
        ch = self._make_chamado(
            status="Em Atendimento",
            status_anterior="Aguardando retorno do usuário",
            ultima_sync=ultima,
            acumulado=0,
        )
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_segundos_acumulados == 0

    def test_status_anterior_atualizado(self):
        """Após sync, sla_status_anterior deve refletir o status atual."""
        ultima = datetime(2026, 5, 18, 9, 0)
        agora  = datetime(2026, 5, 18, 10, 0)
        ch = self._make_chamado(
            status="Aguardando retorno do usuário",
            status_anterior="Em Atendimento",
            ultima_sync=ultima,
        )
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_status_anterior == "Aguardando retorno do usuário"
        assert ch.sla_ultima_sync     == agora

    def test_nao_acumula_fora_do_horario_comercial(self):
        """Intervalo das 19:00 às 20:00 (fora do horário) → 0 segundos."""
        ultima = datetime(2026, 5, 18, 19, 0)
        agora  = datetime(2026, 5, 18, 20, 0)
        ch = self._make_chamado(
            status="Em Atendimento",
            status_anterior="Em Atendimento",
            ultima_sync=ultima,
        )
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_segundos_acumulados == 0

    def test_nao_acumula_no_fim_de_semana(self):
        """Intervalo sábado → não acumula."""
        ultima = datetime(2026, 5, 16, 9, 0)   # sábado 09:00
        agora  = datetime(2026, 5, 16, 12, 0)  # sábado 12:00
        ch = self._make_chamado(
            status="Em Atendimento",
            status_anterior="Em Atendimento",
            ultima_sync=ultima,
        )
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_segundos_acumulados == 0

    def test_acumulo_cruza_almoco(self):
        """11:00–14:00: manhã 1h + tarde (13:12–14:00) 48min = 1.8h."""
        ultima = datetime(2026, 5, 18, 11, 0)
        agora  = datetime(2026, 5, 18, 14, 0)
        ch = self._make_chamado(
            status="Em Atendimento",
            status_anterior="Em Atendimento",
            ultima_sync=ultima,
        )
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_segundos_acumulados == pytest.approx(1.8 * 3600, abs=30)

    def test_acumulo_cruza_fim_de_semana(self):
        """Sexta 17:00 → segunda 09:00 = 1h sexta + 1h segunda = 2h."""
        ultima = datetime(2026, 5, 15, 17, 0)  # sexta 17h
        agora  = datetime(2026, 5, 18, 9, 0)   # segunda 9h
        ch = self._make_chamado(
            status="Em Atendimento",
            status_anterior="Em Atendimento",
            ultima_sync=ultima,
        )
        atualizar_sla_progressivo(ch, agora, FERIADOS_VAZIO, 8.0)

        assert ch.sla_segundos_acumulados == pytest.approx(2 * 3600, abs=30)


# ═══════════════════════════════════════════════════════════════════════════════
#  8. Limites de SLA por prioridade
# ═══════════════════════════════════════════════════════════════════════════════

class TestSlaLimites:

    def test_limites_configurados(self):
        assert SLA_LIMITES_HORAS["Crítica"] == 4.0
        assert SLA_LIMITES_HORAS["Alta"]    == 8.0
        assert SLA_LIMITES_HORAS["Média"]   == 16.0
        assert SLA_LIMITES_HORAS["Baixa"]   == 24.0

    def test_aliases_sem_acento(self):
        assert SLA_LIMITES_HORAS["Critica"] == 4.0
        assert SLA_LIMITES_HORAS["Media"]   == 16.0

    def test_prioridade_critica_4h(self):
        """4h de acumulado / 4h limite = 100% → VIOLADO."""
        ch = MagicMock()
        ch.sla_segundos_acumulados       = 4 * 3600
        ch.suspensao_usuario_segundos    = 0
        ch.suspensao_fornecedor_segundos = 0
        ch.status_descricao              = "Em Atendimento"
        _calcular_campos_derivados(ch, SLA_LIMITES_HORAS["Crítica"])
        assert ch.sla_status == "VIOLADO"

    def test_prioridade_baixa_24h(self):
        """20h de acumulado / 24h limite = 83.3% → PROXIMO."""
        ch = MagicMock()
        ch.sla_segundos_acumulados       = 20 * 3600
        ch.suspensao_usuario_segundos    = 0
        ch.suspensao_fornecedor_segundos = 0
        ch.status_descricao              = "Em Atendimento"
        _calcular_campos_derivados(ch, SLA_LIMITES_HORAS["Baixa"])
        assert ch.sla_status == "PROXIMO"


# ═══════════════════════════════════════════════════════════════════════════════
#  9. Periodos uteis (sanidade da configuração)
# ═══════════════════════════════════════════════════════════════════════════════

class TestPeriodosUteis:

    def test_dois_periodos_configurados(self):
        assert len(PERIODOS_UTEIS) == 2

    def test_periodo_manha(self):
        from datetime import time
        inicio, fim = PERIODOS_UTEIS[0]
        assert inicio == time(8, 0, 0)
        assert fim    == time(12, 0, 0)

    def test_periodo_tarde(self):
        from datetime import time
        inicio, fim = PERIODOS_UTEIS[1]
        assert inicio == time(13, 12, 0)
        assert fim    == time(18, 0, 0)

    def test_almoco_excluido(self):
        """12:00–13:12 (72min) não está em nenhum período."""
        from datetime import time
        almoco_ini = time(12, 0, 0)
        almoco_fim = time(13, 12, 0)
        for p_ini, p_fim in PERIODOS_UTEIS:
            # Nenhum período se sobrepõe com o intervalo de almoço
            assert not (p_ini < almoco_fim and p_fim > almoco_ini), \
                f"Período {p_ini}–{p_fim} se sobrepõe ao almoço {almoco_ini}–{almoco_fim}"
