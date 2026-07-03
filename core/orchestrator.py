"""
Search Orchestrator
Dispara todas as buscas em paralelo e consolida resultados ordenados por preço.
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Optional
from scrapers.google_shopping import GoogleShoppingScraper
from scrapers.mano_manfroi import ManoManfroiScraper
from scrapers.supervipi import SuperVipiScraper
from scrapers.generic_site import GenericSiteScraper
from core import cache as cache_module

logger = logging.getLogger(__name__)

# Caminho para o arquivo de lojas persistido
_STORES_FILE = Path(__file__).parent.parent / "config" / "stores.json"

# Lojas padrão (fallback quando stores.json não existe)
_DEFAULT_STORES = [
    {
        "id": "mano_manfroi",
        "nome": "Mano Manfroi",
        "bairro": "Vila Nova / São Miguel / Pinheirinho",
        "tipo": "Supermercado",
        "ativo": True,
        "scraper": "ManoManfroiScraper",
        "base_url": "https://manomanfroi.com.br",
    },
    {
        "id": "super_vipi",
        "nome": "Super VIPI",
        "bairro": "Centro",
        "tipo": "Supermercado",
        "ativo": True,
        "scraper": "SuperVipiScraper",
        "base_url": "https://supervipi.com.br",
    },
    {
        "id": "italo",
        "nome": "Ítalo Supermercados",
        "bairro": "Centro / Pinheirinho",
        "tipo": "Supermercado",
        "ativo": True,
        "scraper": "GenericSiteScraper",
        "base_url": "https://www.italosupermercados.com.br",
    },
    {
        "id": "brazao",
        "nome": "Brazão Supermercado",
        "bairro": "Av. Luiz Antônio Faedo",
        "tipo": "Supermercado",
        "ativo": True,
        "scraper": "GenericSiteScraper",
        "base_url": None,
    },
    {
        "id": "google_shopping",
        "nome": "Google Shopping",
        "bairro": "Online",
        "tipo": "Agregador",
        "ativo": True,
        "scraper": "GoogleShoppingScraper",
        "base_url": None,
    },
]


def _load_stores() -> list:
    """
    Carrega lojas de config/stores.json se existir.
    Caso contrário retorna as lojas padrão hard-coded.
    """
    if _STORES_FILE.exists():
        try:
            stores = json.loads(_STORES_FILE.read_text(encoding="utf-8"))
            logger.info(f"Lojas carregadas de {_STORES_FILE} ({len(stores)} lojas)")
            return stores
        except Exception as e:
            logger.warning(f"Falha ao ler {_STORES_FILE}: {e} — usando lojas padrão")
    return list(_DEFAULT_STORES)


def _store_to_internal(store: dict) -> dict:
    """
    Normaliza o formato da loja para o formato interno do orchestrator.
    stores.json usa `base_url` como campo direto; internamente usa `config: {base_url}`.
    """
    s = dict(store)
    if "config" not in s:
        s["config"] = {"base_url": s.get("base_url")}
    return s


# Carregado uma vez na inicialização — para recarregar use SearchOrchestrator.reload_stores()
STORES = _load_stores()

# Timeout por scraper (segundos)
SEARCH_TIMEOUT = 15


class SearchOrchestrator:
    def __init__(self):
        self.scrapers = {
            "ManoManfroiScraper": ManoManfroiScraper(),
            "SuperVipiScraper": SuperVipiScraper(),
            "GenericSiteScraper": GenericSiteScraper(),
            "GoogleShoppingScraper": GoogleShoppingScraper(),
        }
        self._stores = [_store_to_internal(s) for s in _load_stores()]

    def reload_stores(self) -> None:
        """Recarrega lojas do arquivo stores.json (ou padrão). Útil após manage_stores.py."""
        self._stores = [_store_to_internal(s) for s in _load_stores()]
        logger.info(f"Lojas recarregadas: {len(self._stores)} lojas")

    def get_store_list(self) -> list:
        return [
            {k: v for k, v in s.items() if k not in ("scraper", "config", "base_url")}
            for s in self._stores
        ]

    async def search(self, query: dict) -> list:
        """
        Dispara todas as buscas em paralelo.
        Retorna lista de resultados ordenados por preço (mais barato primeiro).
        """
        # Verifica cache antes de buscar
        cached = await cache_module.get(query)
        if cached is not None:
            logger.info(f"Cache hit: '{query['produto']}'")
            return cached

        tasks = []
        store_map = {}

        for store in self._stores:
            if not store["ativo"]:
                continue

            scraper = self.scrapers.get(store["scraper"])
            if not scraper:
                continue

            config = store.get("config", {})
            task = asyncio.create_task(
                self._search_with_timeout(scraper, query, store, config)
            )
            tasks.append(task)
            store_map[id(task)] = store["nome"]

        if not tasks:
            return []

        # Executa em paralelo, captura erros individuais
        raw_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Consolida
        all_results = []
        for i, result in enumerate(raw_results):
            if isinstance(result, Exception):
                logger.warning(f"Scraper falhou: {result}")
                continue
            if result:
                all_results.extend(result)

        # Remove duplicatas (mesmo produto, mesma loja, mesmo preço)
        seen = set()
        unique = []
        for r in all_results:
            key = (r["loja"], round(r["preco"], 2), r.get("nome_produto", "")[:20])
            if key not in seen:
                seen.add(key)
                unique.append(r)

        # Ordena por preço
        unique.sort(key=lambda x: x["preco"])

        # Salva no cache
        if unique:
            await cache_module.set(query, unique)

        return unique

    async def _search_with_timeout(
        self, scraper, query: dict, store: dict, config: dict
    ) -> list:
        """Executa um scraper com timeout."""
        try:
            result = await asyncio.wait_for(
                scraper.search(query, store, config),
                timeout=SEARCH_TIMEOUT,
            )
            return result or []
        except asyncio.TimeoutError:
            logger.warning(f"Timeout em {store['nome']}")
            return []
        except Exception as e:
            logger.error(f"Erro em {store['nome']}: {e}")
            return []
