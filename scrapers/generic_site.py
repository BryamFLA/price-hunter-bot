"""
Generic Site Scraper
Usado para lojas sem scraper dedicado (Ítalo, Brazão, etc.)
Tenta buscar no site da loja se tiver, senão usa Google com nome da loja.
"""

import re
import logging
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


class GenericSiteScraper:

    async def search(self, query: dict, store: dict, config: dict) -> list:
        produto = query["produto"]
        loja_nome = store["nome"]
        base_url = config.get("base_url")

        results = []

        # Se tem site, tenta scraping direto
        if base_url:
            results = await self._search_site(produto, base_url, loja_nome)

        # Fallback sempre via Google
        if not results:
            results = await self._google_fallback(produto, loja_nome)

        return results

    async def _search_site(self, produto: str, base_url: str, loja: str) -> list:
        urls = [
            f"{base_url}/ofertas",
            f"{base_url}/produtos",
            f"{base_url}/busca?q={produto.replace(' ', '+')}",
            f"{base_url}/search?q={produto.replace(' ', '+')}",
        ]

        for url in urls:
            try:
                async with httpx.AsyncClient(timeout=8, headers=HEADERS) as client:
                    resp = await client.get(url)
                    if resp.status_code != 200:
                        continue

                soup = BeautifulSoup(resp.text, "html.parser")
                results = self._extract_prices(soup, produto, loja, url)
                if results:
                    return results

            except Exception as e:
                logger.debug(f"{loja} {url}: {e}")

        return []

    def _extract_prices(
        self, soup: BeautifulSoup, produto: str, loja: str, source_url: str
    ) -> list:
        results = []
        produto_lower = produto.lower()
        palavras = [p for p in produto_lower.split() if len(p) > 3]

        candidates = soup.select(
            "div.produto, div.product, div.item, .oferta, article, li.produto, "
            ".product-item, .card-produto, .item-produto"
        )

        for item in candidates:
            text = item.get_text()
            text_lower = text.lower()

            if not any(p in text_lower for p in palavras):
                continue

            preco_match = re.search(r"R\$\s*(\d{1,4}[,.]?\d{0,2})", text)
            if not preco_match:
                continue

            preco = self._parse_price(preco_match.group(1))
            if preco is None:
                continue

            nome_el = item.select_one(
                "h2, h3, h4, .nome, .title, .product-name, .produto-nome"
            )
            nome = nome_el.get_text().strip() if nome_el else produto

            results.append({
                "loja": loja,
                "nome_produto": nome[:80],
                "preco": preco,
                "unidade": None,
                "url": source_url,
                "fonte": "generic_site",
            })

        return results

    async def _google_fallback(self, produto: str, loja: str) -> list:
        """Busca no Google com nome da loja + produto + Francisco Beltrão."""
        query = f'"{produto}" "{loja}" "Francisco Beltrão" preço R$'
        url = "https://www.google.com/search"
        params = {"q": query, "hl": "pt-BR", "gl": "br", "num": "5"}

        try:
            async with httpx.AsyncClient(timeout=10, headers=HEADERS) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")
            results = []
            for snippet in soup.select("div.VwiC3b")[:2]:
                text = snippet.get_text()
                preco_match = re.search(r"R\$\s*(\d+[,.]?\d*)", text)
                if preco_match:
                    preco = self._parse_price(preco_match.group(1))
                    if preco:
                        results.append({
                            "loja": loja,
                            "nome_produto": produto,
                            "preco": preco,
                            "unidade": None,
                            "url": None,
                            "fonte": "google_snippet",
                        })
            return results

        except Exception as e:
            logger.debug(f"{loja} Google fallback: {e}")
            return []

    def _parse_price(self, price_str: str) -> float | None:
        if not price_str:
            return None
        cleaned = re.sub(r"[^\d,.]", "", price_str)
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            value = float(cleaned)
            return value if 0.1 < value < 99999 else None
        except (ValueError, TypeError):
            return None
