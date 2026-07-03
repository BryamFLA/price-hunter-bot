"""
Super VIPI Scraper
Site: supervipi.com.br
Estratégia: busca na seção de ofertas do site.
"""

import re
import logging
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BASE_URL = "https://supervipi.com.br"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


class SuperVipiScraper:

    async def search(self, query: dict, store: dict, config: dict) -> list:
        produto = query["produto"]
        results = await self._search_site(produto)
        return results

    async def _search_site(self, produto: str) -> list:
        """Tenta buscar na vitrine/ofertas do Super VIPI."""
        urls = [
            f"{BASE_URL}/vitrine",
            f"{BASE_URL}/ofertas",
            f"{BASE_URL}/produtos",
        ]

        for url in urls:
            try:
                async with httpx.AsyncClient(timeout=10, headers=HEADERS) as client:
                    resp = await client.get(url)
                    if resp.status_code != 200:
                        continue

                soup = BeautifulSoup(resp.text, "html.parser")
                results = self._parse_page(soup, produto, url)
                if results:
                    return results

            except Exception as e:
                logger.debug(f"SuperVIPI {url}: {e}")

        # Fallback: Google com nome da loja
        return await self._google_fallback(produto)

    def _parse_page(self, soup: BeautifulSoup, produto: str, source_url: str) -> list:
        results = []
        produto_lower = produto.lower()

        # Seletores genéricos para páginas de supermercado
        candidates = soup.select(
            "div.produto, div.product, div.item, article, .oferta-item, li.produto"
        )

        for item in candidates:
            text = item.get_text().lower()
            palavras = [p for p in produto_lower.split() if len(p) > 3]
            if not any(p in text for p in palavras):
                continue

            preco_match = re.search(r"R\$\s*(\d{1,4}[,.]?\d{0,2})", item.get_text())
            if not preco_match:
                continue

            preco = self._parse_price(preco_match.group(1))
            if preco is None:
                continue

            nome_el = item.select_one("h2, h3, h4, .nome, .title, p strong")
            nome = nome_el.get_text().strip() if nome_el else produto

            results.append({
                "loja": "Super VIPI",
                "nome_produto": nome[:80],
                "preco": preco,
                "unidade": None,
                "url": source_url,
                "fonte": "supervipi_site",
            })

        return results

    async def _google_fallback(self, produto: str) -> list:
        query = f'"{produto}" "Super VIPI" OR "VIPI" "Francisco Beltrão" preço'
        url = "https://www.google.com/search"
        params = {"q": query, "hl": "pt-BR", "gl": "br", "num": "5"}

        try:
            async with httpx.AsyncClient(timeout=10, headers=HEADERS) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")
            results = []
            for snippet in soup.select("div.VwiC3b")[:3]:
                text = snippet.get_text()
                preco_match = re.search(r"R\$\s*(\d+[,.]?\d*)", text)
                if preco_match:
                    preco = self._parse_price(preco_match.group(1))
                    if preco:
                        results.append({
                            "loja": "Super VIPI",
                            "nome_produto": produto,
                            "preco": preco,
                            "unidade": None,
                            "url": BASE_URL,
                            "fonte": "google_snippet",
                        })
            return results

        except Exception as e:
            logger.debug(f"SuperVIPI Google fallback: {e}")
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
