"""
Google Shopping Scraper
Usa SerpAPI (free tier: 100 buscas/mês) ou scraping direto como fallback.
Filtra resultados para Francisco Beltrão / PR quando possível.
"""

import re
import logging
import httpx
from bs4 import BeautifulSoup
from config.settings import SERPAPI_KEY

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


class GoogleShoppingScraper:

    async def search(self, query: dict, store: dict, config: dict) -> list:
        produto = query["produto"]

        if SERPAPI_KEY:
            return await self._search_serpapi(produto)
        else:
            return await self._search_direct(produto)

    # ── SerpAPI (recomendado, 100 req/mês grátis) ─────────────────────────────

    async def _search_serpapi(self, produto: str) -> list:
        """
        Usa SerpAPI para buscar no Google Shopping.
        Cadastro gratuito em: https://serpapi.com/
        """
        params = {
            "engine": "google_shopping",
            "q": f"{produto} Francisco Beltrão",
            "location": "Francisco Beltrão, Paraná, Brazil",
            "hl": "pt",
            "gl": "br",
            "api_key": SERPAPI_KEY,
        }

        try:
            async with httpx.AsyncClient(timeout=12) as client:
                resp = await client.get("https://serpapi.com/search", params=params)
                resp.raise_for_status()
                data = resp.json()

            results = []
            for item in data.get("shopping_results", [])[:5]:
                price_raw = item.get("price", "")
                preco = self._parse_price(price_raw)
                if preco is None:
                    continue

                results.append({
                    "loja": item.get("source", "Online"),
                    "nome_produto": item.get("title", produto),
                    "preco": preco,
                    "unidade": None,
                    "url": item.get("link"),
                    "fonte": "google_shopping",
                })
            return results

        except Exception as e:
            logger.error(f"SerpAPI erro: {e}")
            return []

    # ── Scraping direto (fallback sem API key) ─────────────────────────────────

    async def _search_direct(self, produto: str) -> list:
        """
        Scraping direto do Google Shopping.
        ATENÇÃO: viola ToS do Google. Use SerpAPI para produção.
        """
        url = "https://www.google.com/search"
        params = {
            "q": f"{produto} preço",
            "tbm": "shop",
            "hl": "pt-BR",
            "gl": "br",
        }

        try:
            async with httpx.AsyncClient(timeout=12, headers=HEADERS) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")
            results = []

            # Seletores do Google Shopping (podem mudar com atualizações do Google)
            for item in soup.select("div.sh-dgr__grid-result")[:5]:
                title_el = item.select_one("h3.tAxDx")
                price_el = item.select_one("span.a8Pemb")
                store_el = item.select_one("div.aULzUe")

                if not price_el:
                    continue

                preco = self._parse_price(price_el.get_text())
                if preco is None:
                    continue

                results.append({
                    "loja": store_el.get_text() if store_el else "Online",
                    "nome_produto": title_el.get_text() if title_el else produto,
                    "preco": preco,
                    "unidade": None,
                    "url": None,
                    "fonte": "google_shopping_direct",
                })

            return results

        except Exception as e:
            logger.error(f"Google Shopping direto erro: {e}")
            return []

    def _parse_price(self, price_str: str) -> float | None:
        """Converte 'R$ 12,90' → 12.90"""
        if not price_str:
            return None
        cleaned = re.sub(r"[^\d,.]", "", price_str)
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            value = float(cleaned)
            return value if 0.1 < value < 99999 else None
        except (ValueError, TypeError):
            return None
