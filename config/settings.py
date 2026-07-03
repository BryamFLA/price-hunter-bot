"""
Configurações do PriceHunter.
Carrega do arquivo .env ou variáveis de ambiente.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

# ── Obrigatório ───────────────────────────────────────────────────────────────

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
if not TELEGRAM_TOKEN:
    raise ValueError("TELEGRAM_TOKEN não definido no .env")

CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY", "")
if not CLAUDE_API_KEY:
    raise ValueError("CLAUDE_API_KEY não definido no .env")

# Chat IDs autorizados (só você e sua esposa)
_raw_ids = os.getenv("ALLOWED_CHAT_IDS", "")
ALLOWED_CHAT_IDS: set[int] = (
    {int(x.strip()) for x in _raw_ids.split(",") if x.strip()}
    if _raw_ids
    else set()
)

# ── App ───────────────────────────────────────────────────────────────────────

CIDADE = "Francisco Beltrão - PR"
CLAUDE_MODEL = "claude-sonnet-4-5"

# Timeout para fetch dos sites das lojas (segundos)
FETCH_TIMEOUT = 15

# Tamanho máximo de texto por loja enviado ao Claude (caracteres)
# Evita estourar o contexto com HTMLs enormes
MAX_CONTENT_CHARS = 8_000
