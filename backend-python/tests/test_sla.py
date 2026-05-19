"""
Testes unitários para calcular_horas_uteis com dois períodos diários.
Execução: python -m pytest tests/test_sla.py -v
"""
import pytest
from datetime import datetime, date
from app.sla.service import calcular_horas_uteis


# Feriados de teste
FERIADOS = {
    date(2025, 1, 1),   # Confraternização
    date(2025, 12, 25),  # Natal
    date(2026, 2, 16),   # Carnaval
    date(2026, 2, 17),   # Carnaval
}


class TestCalcularHorasUteis:
    """Testes para calcular_horas_uteis com dois períodos (08-12, 13:12-18)."""

    def test_mesmo_dia_util_manha(self):
        """08:00 a 12:00 = 4h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 8, 0), datetime(2025, 3, 10, 12, 0), FERIADOS
        )
        assert resultado == 4.0

    def test_mesmo_dia_util_dia_inteiro(self):
        """08:00 a 18:00 = 8.8h (4h manhã + 4.8h tarde)."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 8, 0), datetime(2025, 3, 10, 18, 0), FERIADOS
        )
        assert resultado == 8.8

    def test_dois_dias_uteis(self):
        """Segunda 08:00 a terça 18:00 = 17.6h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 8, 0), datetime(2025, 3, 11, 18, 0), FERIADOS
        )
        assert resultado == 17.6

    def test_pula_fim_de_semana(self):
        """Sexta 08:00 a segunda 18:00 = 17.6h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 7, 8, 0), datetime(2025, 3, 10, 18, 0), FERIADOS
        )
        assert resultado == 17.6

    def test_feriado_nao_conta(self):
        """01/01/2025 (quarta, feriado) não conta."""
        resultado = calcular_horas_uteis(
            datetime(2024, 12, 31, 8, 0), datetime(2025, 1, 2, 18, 0), FERIADOS
        )
        # terça (8.8h) + quarta feriado (0h) + quinta (8.8h) = 17.6h
        assert resultado == 17.6

    def test_carnaval_2026_nao_conta(self):
        """Carnaval 2026 (16 e 17 de fevereiro) não conta."""
        resultado = calcular_horas_uteis(
            datetime(2026, 2, 13, 8, 0), datetime(2026, 2, 18, 18, 0), FERIADOS
        )
        # sexta (8.8h) + sáb (0) + dom (0) + seg feriado (0) + ter feriado (0) + qua (8.8h) = 17.6h
        assert resultado == 17.6

    def test_antes_do_horario_comercial(self):
        """06:00-12:00 → conta 08:00-12:00 = 4h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 6, 0), datetime(2025, 3, 10, 12, 0), FERIADOS
        )
        assert resultado == 4.0

    def test_apos_horario_comercial(self):
        """08:00-20:00 → conta até 18:00 = 8.8h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 8, 0), datetime(2025, 3, 10, 20, 0), FERIADOS
        )
        assert resultado == 8.8

    def test_inicio_igual_fim(self):
        dt = datetime(2025, 3, 10, 10, 0)
        assert calcular_horas_uteis(dt, dt, FERIADOS) == 0.0

    def test_inicio_apos_fim(self):
        assert calcular_horas_uteis(
            datetime(2025, 3, 11, 10, 0), datetime(2025, 3, 10, 10, 0), FERIADOS
        ) == 0.0

    def test_semana_inteira(self):
        """Segunda a sexta, 08:00 a 18:00 = 5 × 8.8h = 44h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 8, 0), datetime(2025, 3, 14, 18, 0), FERIADOS
        )
        assert resultado == 44.0

    def test_limite_730_dias(self):
        """Não estoura com intervalo muito grande."""
        resultado = calcular_horas_uteis(
            datetime(2020, 1, 1, 8, 0), datetime(2025, 12, 31, 18, 0), FERIADOS
        )
        assert resultado > 0

    def test_minutos_fracionados(self):
        """09:30 a 11:45 = 2.25h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 9, 30), datetime(2025, 3, 10, 11, 45), FERIADOS
        )
        assert resultado == 2.25

    def test_sem_feriados(self):
        """Funciona com set vazio de feriados."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 8, 0), datetime(2025, 3, 10, 18, 0), set()
        )
        assert resultado == 8.8

    def test_almoco_nao_conta(self):
        """12:00-13:12 = 0h (pausa almoço)."""
        assert calcular_horas_uteis(
            datetime(2025, 3, 10, 12, 0), datetime(2025, 3, 10, 13, 12), FERIADOS
        ) == 0.0

    def test_atravessa_almoco(self):
        """11:00-14:00 = 1h (manhã) + 0.8h (tarde) = 1.8h."""
        resultado = calcular_horas_uteis(
            datetime(2025, 3, 10, 11, 0), datetime(2025, 3, 10, 14, 0), FERIADOS
        )
        assert resultado == 1.8
