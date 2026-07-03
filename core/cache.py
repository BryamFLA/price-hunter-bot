"""
Cache de resultados de busca.
- Sem Redis: usa dicionário em memória (perdido ao reiniciar)
- Com Redis: persiste entre reinicializações
TTL padrão: 30 minutos (configurável em settings.py)
"""

import time
import hashlib
import json
import logging
from typing import Optional
from config.settings import CACHE_TTL

logger = logging.getLogger(__name__)

# Tenta conectar ao Redis; se falhar, usa cache em memória
_redis = None
try:
    import redis.asyncio as aioredis
    from config.settings import REDIS_URL  # type: ignore
    if REDIS_URL:
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
        logger.info("Cache: Redis conectado")
except Exception:
    logger.info("Cache: usando memória (Redis não disponível)")

# Cache em memória: { chave: (timestamp, dados) }
_memory_cache: dict[str, tuple[float, list]] = {}


def _make_key(query: dict) -> str:
    """Gera chave de cache a partir da query."""
    raw = json.dumps(
        {"produto": query["produto"].lower(), "quantidade": query.get("quantidade")},
        sort_keys=True,
    )
    return "ph:" + hashlib.md5(raw.encode()).hexdigest()


async def get(query: dict) -> Optional[list]:
    """Retorna resultados em cache ou None se expirado/ausente."""
    key = _make_key(query)

    if _redis:
        try:
            data = await _redis.get(key)
            if data:
                return json.loads(data)
        except Exception as e:
            logger.debug(f"Cache Redis get: {e}")
    else:
        entry = _memory_cache.get(key)
        if entry:
            ts, data = entry
            if time.time() - ts < CACHE_TTL:
                return data
            del _memory_cache[key]

    return None


async def set(query: dict, results: list) -> None:
    """Armazena resultados no cache."""
    key = _make_key(query)
    payload = json.dumps(results, ensure_ascii=False)

    if _redis:
        try:
            await _redis.setex(key, CACHE_TTL, payload)
        except Exception as e:
            logger.debug(f"Cache Redis set: {e}")
    else:
        _memory_cache[key] = (time.time(), results)
        # Limpa entradas antigas se cache crescer demais
        if len(_memory_cache) > 500:
            now = time.time()
            expired = [k for k, (ts, _) in _memory_cache.items()
                       if now - ts > CACHE_TTL]
            for k in expired:
                del _memory_cache[k]
