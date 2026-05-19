"""
Cliente HTTP para a API Softdesk.

Garantias de resiliência:
  - Retry automático com back-off exponencial (3 tentativas por requisição).
  - Timeout configurável por chamada (padrão 30s; aumentado para dossiers).
  - scan_chamados() isola falhas por chamado — um payload inválido (ex: #17126)
    não interrompe o loop: o erro é logado e a varredura continua.
  - Rate-limit (HTTP 429) aguarda 10s antes de retentar.
  - Consecutive-null stop: encerra após MAX_NULOS IDs consecutivos sem resposta.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Callable, Awaitable, Optional

import httpx

logger = logging.getLogger(__name__)

SOFTDESK_URL  = os.getenv("SOFTDESK_URL", "").rstrip("/")
SOFTDESK_HASH = os.getenv("SOFTDESK_HASH_API", "")

# Timeouts (segundos)
_TIMEOUT_DEFAULT  = 30.0   # requisições gerais
_TIMEOUT_DOSSIE   = 60.0   # dossier de chamado pode ter payload grande
_RETRY_COUNT      = 3
_RETRY_BACKOFF    = 2      # segundos base para back-off exponencial
_RATE_LIMIT_WAIT  = 10     # segundos ao receber HTTP 429
_SCAN_SLEEP       = 0.3    # pausa entre chamados para não sobrecarregar a API
MAX_NULOS         = 10     # IDs consecutivos sem resposta → fim da varredura


def _headers() -> dict[str, str]:
    return {"hash-api": SOFTDESK_HASH, "Accept": "application/json"}


async def _api_get(
    endpoint: str,
    timeout: float = _TIMEOUT_DEFAULT,
    retries: int = _RETRY_COUNT,
) -> Optional[dict | list]:
    """
    GET genérico com retry e back-off.

    Retorna o conteúdo de `objeto` em caso de sucesso.
    Retorna None para 404/400 ou após esgotar tentativas.
    Levanta exceção apenas se o caller precisar distinguir falha de 'não existe'.
    """
    url = f"{SOFTDESK_URL}/api/api.php/{endpoint}"

    for attempt in range(retries):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(url, headers=_headers())

            if resp.status_code == 429:
                logger.warning("Rate-limit — aguardando %ds antes de retentar (%s)", _RATE_LIMIT_WAIT, url)
                await asyncio.sleep(_RATE_LIMIT_WAIT)
                continue  # não conta como tentativa

            if resp.status_code in (400, 404):
                return None  # recurso não encontrado — não é erro

            if not resp.is_success:
                logger.warning("HTTP %d para %s (tentativa %d/%d)", resp.status_code, url, attempt + 1, retries)
                if attempt < retries - 1:
                    await asyncio.sleep(_RETRY_BACKOFF ** attempt)
                    continue
                return None

            data = resp.json()
            return data.get("objeto")

        except httpx.TimeoutException:
            logger.warning("Timeout na tentativa %d/%d: %s", attempt + 1, retries, url)
            if attempt < retries - 1:
                await asyncio.sleep(_RETRY_BACKOFF ** attempt)

        except httpx.RequestError as exc:
            logger.warning("Erro de rede na tentativa %d/%d: %s — %s", attempt + 1, retries, url, exc)
            if attempt < retries - 1:
                await asyncio.sleep(_RETRY_BACKOFF ** attempt)

        except Exception as exc:
            logger.error("Erro inesperado ao consumir %s: %s", url, exc, exc_info=True)
            if attempt < retries - 1:
                await asyncio.sleep(_RETRY_BACKOFF ** attempt)

    logger.error("❌ Falha após %d tentativas: %s", retries, url)
    return None


async def get_chamado(codigo: int) -> Optional[dict]:
    """
    Busca o dossier completo de um chamado.

    Usa timeout estendido (_TIMEOUT_DOSSIE) pois o payload pode ser grande
    (histórico de atividades, e-mails, etc.).

    Retorna None se o chamado não existir ou em caso de falha irrecuperável.
    """
    data = await _api_get(
        f"chamado?RetornaDossie&chamado={codigo}",
        timeout=_TIMEOUT_DOSSIE,
    )
    if isinstance(data, list):
        return data[0] if data else None
    return data


async def get_atendentes() -> list:
    data = await _api_get("atendente")
    return data if isinstance(data, list) else []


async def get_clientes() -> list:
    data = await _api_get("cliente")
    return data if isinstance(data, list) else []


async def scan_chamados(
    from_codigo: int,
    on_found: Callable[[dict], Awaitable[None]],
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> dict:
    """
    Varre códigos de chamados a partir de `from_codigo` até encontrar
    MAX_NULOS IDs consecutivos sem resposta.

    Resiliência por chamado:
      - Se `get_chamado` falhar → tratado como "não encontrado" (consecutivo +1).
      - Se `on_found` lançar exceção (payload inválido, erro de DB, etc.) →
        o erro é logado com o código do chamado e a varredura CONTINUA.
        O chamado problemático é marcado internamente para log; o consecutivo
        não é incrementado (o chamado existiu, só falhou ao processar).

    Retorna dict com `ultimo_codigo` e `encontrados`.
    """
    codigo           = from_codigo
    consecutive_nulos = 0
    encontrados      = 0
    erros_processamento: list[int] = []  # chamados que existem mas falharam

    logger.info("🔍 Scan iniciado a partir do código %d", from_codigo)

    while consecutive_nulos < MAX_NULOS:
        chamado: Optional[dict] = None

        # ── 1. Buscar chamado na API ─────────────────────────────────────────
        try:
            chamado = await get_chamado(codigo)
        except Exception as exc:
            # Falha na própria requisição HTTP (além dos retries internos)
            logger.error(
                "Falha irrecuperável ao buscar chamado %d: %s", codigo, exc
            )
            chamado = None

        # ── 2. Processar ou contar como nulo ─────────────────────────────────
        if not chamado:
            consecutive_nulos += 1
            logger.debug("Chamado %d: não encontrado (%d/%d nulos consecutivos)", codigo, consecutive_nulos, MAX_NULOS)
        else:
            consecutive_nulos = 0
            encontrados += 1

            # ── 3. Chamar callback — isolado para não matar o loop ───────────
            try:
                await on_found(chamado)
            except Exception as exc:
                erros_processamento.append(codigo)
                logger.error(
                    "❌ Erro ao processar chamado %d — ignorado, varredura continua. "
                    "Detalhe: %s",
                    codigo, exc,
                    exc_info=True,
                )

            if on_progress and encontrados % 10 == 0:
                on_progress(codigo, encontrados)

        codigo += 1
        await asyncio.sleep(_SCAN_SLEEP)

    ultimo_codigo = codigo - MAX_NULOS - 1

    if erros_processamento:
        logger.warning(
            "⚠️  %d chamado(s) com erro de processamento (existem na API mas falharam no ETL): %s",
            len(erros_processamento),
            erros_processamento,
        )

    logger.info(
        "✅ Scan concluído. Último código: %d | Encontrados: %d | Erros de processamento: %d",
        ultimo_codigo, encontrados, len(erros_processamento),
    )
    return {
        "ultimo_codigo":         ultimo_codigo,
        "encontrados":           encontrados,
        "erros_processamento":   erros_processamento,
    }
