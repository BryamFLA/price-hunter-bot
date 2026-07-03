"""
Mano Manfroi Scraper
Site: manomanfroi.com.br
Estratégia: busca na seção de ofertas/tabloide do site.
Se não tiver preços online, usa fallback para Google Shopping filtrado.
"""

import re
import logging
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BASE_URL = "https://manomanfroi.com.br"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


class ManoManfroiScraper:

    async def search(self, query: dict, store: dict, config: dict) -> list:
        produto = query["produto"]

        # Tenta buscar nas ofertas do site
        results = await self._search_ofertas(produto)

        if not results:
            # Fallback: Google com filtro da loja
            results = await self._google_fallback(produto)

        return results

    async def _search_ofertas(self, produto: str) -> list:
        """
        Tenta buscar na página de ofertas do Mano Manfroi.
        O site publica tabloides quinzenais.
        """
        urls_to_try = [
            f"{BASE_URL}/ofertas",
            f"{BASE_URL}/tabloide",
            f"{BASE_URL}/promocoes",
        ]

        for url in urls_to_try:
            try:
                async with httpx.AsyncClient(timeout=10, headers=HEADERS) as client:
                    resp = await client.get(url)
                    if resp.status_code != 200:
                        continue

                soup = BeautifulSoup(resp.text, "html.parser")
                results = self._parse_offers_page(soup, produto)
                if results:
                    return results

            except Exception as e:
                logger.debug(f"ManoManfroi {url}: {e}")
                continue

        return []

    def _parse_offers_page(self, soup: BeautifulSoup, produto: str) -> list:
        """
        Extrai produtos e preços da página de ofertas.
        Adaptável — tenta múltiplos seletores comuns.
        """
        results = []
        produto_lower = produto.lower()

        # Seletores comuns em sites de supermercado
        seletores = [
            "div.produto",
            "div.product-item",
            "div.oferta",
            "article.produto",
            ".product",
        ]

        items = []
        for sel in seletores:
            items = soup.select(sel)
            if items:
                break

        for item in items:
            # Verifica se o produto está no texto do item
            item_text = item.get_text().lower()
            if produto_lower not in item_text:
                # Tenta termos parciais
                palavras = produto_lower.split()
                if not any(p in item_text for p in palavras if len(p) > 3):
                    continue

            # Extrai preço
            preco_el = item.select_one(
                ".preco, .price, .valor, [class*='preco'], [class*='price']"
            )
            if not preco_el:
                # Tenta regex no texto do item
                preco_match = re.search(
                    r"R\$\s*(\d+[,.]?\d*)", item.get_text()
                )
                if not preco_match:
                    continue
                preco_str = preco_match.group(1)
            else:
                preco_str = preco_el.get_text()

            preco = self._parse_price(preco_str)
            if preco is None:
                continue

            # Extrai nome do produto
            nome_el = item.select_one(
                "h2, h3, .nome, .title, .produto-nome, [class*='nome']"
            )
            nome = nome_el.get_text().strip() if nome_el else produto

            results.append({
                "loja": "Mano Manfroi",
                "nome_produto": nome[:80],
                "preco": preco,
                "unidade": None,
                "url": BASE_URL + "/ofertas",
                "fonte": "mano_manfroi_site",
            })

        return results

    async def _google_fallback(self, produto: str) -> list:
        """
        Busca no Google com filtro 'site:manomanfroi.com.br' ou
        'Mano Manfroi Francisco Beltrão <produto>'.
        """
        query = f'"{produto}" "Mano Manfroi" Francisco Beltrão preço'
        url = "https://www.google.com/search"
        params = {"q": query, "hl": "pt-BR", "gl": "br", "num": "5"}

        try:
            async with httpx.AsyncClient(timeout=10, headers=HEADERS) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")

            # Tenta encontrar preços nos snippets
            results = []
            for snippet in soup.select("div.VwiC3b")[:3]:
                text = snippet.get_text()
                preco_match = re.search(r"R\$\s*(\d+[,.]?\d*)", text)
                if preco_match:
                    preco = self._parse_price(preco_match.group(1))
                    if preco:
                        results.append({
                            "loja": "Mano Manfroi",
                            "nome_produto": produto,
                            "preco": preco,
                            "unidade": None,
                            "url": BASE_URL,
                            "fonte": "google_snippet",
                        })
            return results

        except Exception as e:
            logger.debug(f"ManoManfroi Google fallback: {e}")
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
