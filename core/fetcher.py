"""
Busca o conteúdo das páginas de promoções das lojas.
Faz apenas GET e extrai texto — o Claude faz o parsing.
"""

import asyncio
import logging
import json
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

from config.settings import FETCH_TIMEOUT, MAX_CONTENT_CHARS

logger = logging.getLogger(__name__)

_STORES_FILE = Path(__file__).parent.parent / "config" / "stores.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


def load_stores() -> list[dict]:
    return json.loads(_STORES_FILE.read_text(encoding="utf-8"))


def _extract_text(html: str) -> str:
    """Extrai texto legível do HTML, removendo scripts e estilos."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    text = soup.get_text(separator=" ", strip=True)
    # Colapsa espaços múltiplos
    import re
    text = re.sub(r"\s{2,}", " ", text)
    return text[:MAX_CONTENT_CHARS]


async def _fetch_one(client: httpx.AsyncClient, store: dict) -> dict | None:
    """Busca o conteúdo de uma loja. Retorna None se não tiver site ou falhar."""
    url = store.get("site_promocoes")
    if not url:
        return None

    try:
        resp = await client.get(url, timeout=FETCH_TIMEOUT, follow_redirects=True)
        resp.raise_for_status()
        text = _extract_text(resp.text)
        if len(text) < 50:
            logger.warning(f"{store['nome']}: conteúdo muito curto ({len(text)} chars)")
            return None
        logger.info(f"{store['nome']}: {len(text)} chars extraídos de {url}")
        return {"loja": store["nome"], "conteudo": text}
    except Exception as e:
        logger.warning(f"{store['nome']}: falha ao buscar {url} — {e}")
        return None


async def fetch_all() -> list[dict]:
    """
    Busca conteúdo de todas as lojas ativas com site_promocoes configurado.
    Retorna lista de {"loja": str, "conteudo": str}.
    """
    stores = load_stores()
    active = [s for s in stores if s.get("ativo") and s.get("site_promocoes")]

    if not active:
        logger.info("Nenhuma loja com site_promocoes configurado")
        return []

    async with httpx.AsyncClient(headers=HEADERS) as client:
        tasks = [_fetch_one(client, store) for store in active]
        results = await asyncio.gather(*tasks)

    return [r for r in results if r is not None]
