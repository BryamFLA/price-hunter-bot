"""
Orquestra os 3 estágios do PriceHunter:
  1. Clarificação  — conversa com Claude até entender o produto
  2. Busca         — fetch do conteúdo das lojas
  3. Análise       — Claude extrai preços do conteúdo bruto
"""

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import anthropic

from config.settings import CLAUDE_API_KEY, CLAUDE_MODEL
from core import conversation

logger = logging.getLogger(__name__)

_client = anthropic.AsyncAnthropic(api_key=CLAUDE_API_KEY)

_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
_CLARIFY_SYSTEM = (_PROMPTS_DIR / "clarify.txt").read_text(encoding="utf-8")
_ANALYZE_SYSTEM = (_PROMPTS_DIR / "analyze.txt").read_text(encoding="utf-8")


@dataclass
class PipelineResult:
    status: str  # "question" | "searching" | "done" | "no_results" | "error"
    text: Optional[str] = None          # pergunta ou mensagem de status
    produto: Optional[str] = None       # produto identificado
    results: list[dict] = field(default_factory=list)  # resultados finais


# ── Estágio 1: Clarificação ───────────────────────────────────────────────────

async def _call_clarify(messages: list[dict]) -> dict:
    """
    Chama Claude com o histórico da conversa.
    Retorna {"status": "question", "texto": "..."} ou {"status": "ready", "produto": "..."}.
    """
    response = await _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=256,
        system=_CLARIFY_SYSTEM,
        messages=messages,
    )
    raw = response.content[0].text.strip()
    logger.debug(f"Clarify response: {raw}")

    # Tenta parsear JSON diretamente
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Tenta extrair JSON embutido no texto
    match = re.search(r"\{.*?\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Fallback: trata como pergunta com o texto bruto
    logger.warning(f"Clarify retornou formato inesperado: {raw}")
    return {"status": "question", "texto": raw}


# ── Estágio 3: Análise ────────────────────────────────────────────────────────

async def _call_analyze(produto: str, store_contents: list[dict]) -> list[dict]:
    """
    Envia produto + conteúdo das lojas ao Claude.
    Retorna lista de resultados com preços.
    """
    # Monta bloco de conteúdo por loja
    blocos = []
    for item in store_contents:
        blocos.append(f"=== {item['loja']} ===\n{item['conteudo']}")
    conteudo_lojas = "\n\n".join(blocos)

    system = _ANALYZE_SYSTEM.format(
        produto=produto,
        conteudo_lojas=conteudo_lojas,
    )

    response = await _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": f"Buscar: {produto}"}],
    )
    raw = response.content[0].text.strip()
    logger.debug(f"Analyze response: {raw}")

    # Remove possível markdown ```json ... ```
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        results = json.loads(raw)
        if isinstance(results, list):
            return results
    except json.JSONDecodeError:
        logger.error(f"Analyze retornou JSON inválido: {raw}")

    return []


# ── Ponto de entrada principal ────────────────────────────────────────────────

async def process_message(chat_id: int, user_text: str) -> PipelineResult:
    """
    Processa uma mensagem do usuário pelo pipeline completo.
    Gerencia o estado de conversa internamente.
    """
    # Estágio 1: adiciona mensagem e chama Claude para clarificação
    conversation.add_message(chat_id, "user", user_text)
    messages = conversation.get_messages(chat_id)

    try:
        clarify_result = await _call_clarify(messages)
    except Exception as e:
        logger.error(f"Erro na clarificação: {e}")
        conversation.clear(chat_id)
        return PipelineResult(status="error", text="Erro ao conectar com a IA. Tente novamente.")

    if clarify_result.get("status") == "question":
        question_text = clarify_result.get("texto", "Pode me dar mais detalhes?")
        conversation.add_message(chat_id, "assistant", json.dumps(clarify_result))
        return PipelineResult(status="question", text=question_text)

    # Status "ready" — Claude entendeu o produto
    produto = clarify_result.get("produto", user_text)
    conversation.clear(chat_id)

    # Estágio 2: busca conteúdo das lojas
    from core.fetcher import fetch_all
    store_contents = await fetch_all()

    if not store_contents:
        return PipelineResult(
            status="no_results",
            produto=produto,
            text=(
                f"Entendi que você quer *{produto}*.\n\n"
                "Ainda não há sites de promoções configurados para as lojas. "
                "Assim que você preencher os links ou WhatsApps no `stores.json`, "
                "farei a busca automaticamente!"
            ),
        )

    # Estágio 3: Claude analisa o conteúdo e extrai os preços
    try:
        results = await _call_analyze(produto, store_contents)
    except Exception as e:
        logger.error(f"Erro na análise: {e}")
        return PipelineResult(status="error", text="Erro ao analisar os resultados. Tente novamente.")

    if not results:
        return PipelineResult(
            status="no_results",
            produto=produto,
            text=f"Não encontrei *{produto}* nas promoções de hoje.",
        )

    return PipelineResult(status="done", produto=produto, results=results)
