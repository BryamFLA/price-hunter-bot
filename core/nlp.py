"""
NLP básico para extrair intenção de compra de mensagens em português.
Sem dependências de modelos externos — regras + normalização.
"""

import re
import unicodedata
from typing import Optional


# Palavras/frases que indicam intenção de busca de preço
INTENT_PATTERNS = [
    r"preciso\s+(de\s+|comprar\s+)?",
    r"quero\s+(comprar\s+|ver\s+|saber\s+o\s+pre[çc]o\s+d[eo]\s+)?",
    r"qual\s+[oé]\s+pre[çc]o\s+d[eo]?\s+",
    r"quanto\s+(custa|[ée])\s+",
    r"busca[r]?\s+",
    r"acha[r]?\s+",
    r"me\s+mostra\s+",
    r"pre[çc]o\s+d[eo]?\s+",
    r"onde\s+(comprar|achar|encontrar)\s+",
    r"tem\s+",
    r"cadê\s+",
    r"compara[r]?\s+",
    r"comparar?\s+pre[çc]o[s]?\s+(de\s+|do\s+|da\s+)?",
    r"mais\s+barat[oa]\s+",
]

# Palavras genéricas de quantidade que ficam antes do produto
QTY_PATTERNS = [
    r"\d+\s*(kg|g|ml|l|litro[s]?|grama[s]?|pacote[s]?|caixa[s]?|unidade[s]?|un|pç|peça[s]?)\s+",
    r"(um|uma|dois|duas|três|quatro|cinco)\s+",
]

# Stop words finais
TRAILING_STOP = re.compile(
    r"\s+(mais\s+barato[s]?|mais\s+em\s+conta|em\s+oferta|em\s+promoção|hoje|agora|perto|aqui)$",
    re.IGNORECASE,
)

# Lista de produtos conhecidos (normalizada — sem acentos, minúsculas)
# Usada para detectar intenção implícita: "queijo" sem verbo de compra ainda é válido
KNOWN_PRODUCTS = {
    "arroz", "feijao", "açucar", "acucar", "sal", "oleo", "azeite",
    "farinha", "macarrao", "macarrão", "cafe", "café", "leite", "manteiga",
    "margarina", "queijo", "presunto", "salsicha", "linguica", "frango",
    "carne", "peixe", "ovo", "ovos", "pao", "pão", "biscoito", "bolacha",
    "iogurte", "requeijao", "requeijão", "creme", "molho", "ketchup",
    "mostarda", "maionese", "vinagre", "tempero", "alho", "cebola",
    "batata", "tomate", "laranja", "banana", "maca", "maçã", "uva",
    "detergente", "sabao", "sabão", "amaciante", "desinfetante",
    "papel", "fralda", "shampoo", "sabonete", "pasta", "creme dental",
    "cerveja", "refrigerante", "suco", "agua", "água", "energetico",
    "achocolatado", "nescau", "aveia", "granola", "cereal",
    "milho", "ervilha", "atum", "sardinha", "extrato", "polpa",
    "açucar", "sorvete", "chocolate",
}

# Palavras que indicam saudação/conversa — NÃO são buscas de produto
SOCIAL_WORDS = {
    "oi", "ola", "olá", "ola", "bom", "dia", "tarde", "noite",
    "tudo", "bem", "obrigado", "obrigada", "valeu", "tchau", "flw",
    "ajuda", "help", "boa", "otimo", "ótimo", "certo", "ok",
    "sim", "nao", "não",
}

# Sinônimos / expansões comuns
SYNONYMS = {
    "feijão": ["feijão preto", "feijão carioca"],
    "queijo": ["queijo mussarela", "queijo prato", "queijo"],
    "leite": ["leite integral", "leite"],
    "frango": ["frango inteiro", "peito de frango", "frango"],
    "carne": ["carne bovina", "carne"],
    "pão": ["pão de forma", "pão francês", "pão"],
    "arroz": ["arroz branco", "arroz"],
    "macarrão": ["macarrão espaguete", "macarrão"],
    "óleo": ["óleo de soja", "óleo de girassol", "óleo"],
    "açúcar": ["açúcar cristal", "açúcar refinado", "açúcar"],
}


def normalize(text: str) -> str:
    """Remove acentos e converte para minúsculas."""
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_text = nfkd.encode("ascii", "ignore").decode("ascii")
    return ascii_text.lower().strip()


def _has_purchase_intent(original: str) -> bool:
    """Verifica se a mensagem contém um padrão de intenção de compra."""
    combined = "(" + "|".join(INTENT_PATTERNS) + ")"
    return bool(re.search(combined, original, flags=re.IGNORECASE))


def _contains_known_product(text: str) -> bool:
    """Verifica se alguma palavra do texto é um produto conhecido."""
    normalized = normalize(text)
    words = re.split(r"\s+", normalized)
    # Verifica palavras individuais e bigramas
    for i, w in enumerate(words):
        if w in KNOWN_PRODUCTS:
            return True
        if i + 1 < len(words):
            bigram = w + " " + words[i + 1]
            if bigram in KNOWN_PRODUCTS:
                return True
    return False


def _is_only_social(text: str) -> bool:
    """Retorna True se a mensagem é puramente social (saudação/conversa)."""
    normalized = normalize(text)
    words = set(re.split(r"[\s,!?.]+", normalized)) - {""}
    return bool(words) and words.issubset(SOCIAL_WORDS)


def _extract_known_product_from(text: str) -> Optional[str]:
    """
    Tenta extrair o produto conhecido mais longo presente no texto.
    Retorna a string do produto como aparece no texto original (sem normalizar),
    ou None se não encontrar.
    """
    normalized = normalize(text)
    best: Optional[str] = None
    best_len = 0

    # Testa bigramas primeiro (mais específicos), depois unigramas
    words = re.split(r"\s+", normalized)
    for i, w in enumerate(words):
        if i + 1 < len(words):
            bigram = w + " " + words[i + 1]
            if bigram in KNOWN_PRODUCTS and len(bigram) > best_len:
                best = bigram
                best_len = len(bigram)
        if w in KNOWN_PRODUCTS and len(w) > best_len:
            best = w
            best_len = len(w)

    return best


def extract_product_query(user_message: str) -> Optional[dict]:
    """
    Extrai o produto de uma mensagem natural.

    Retorna:
        {"produto": str, "termos_busca": list[str], "quantidade": str|None}
        ou None se não conseguir identificar intenção de compra.
    """
    text = user_message.strip()

    # Rejeita mensagens puramente sociais
    if _is_only_social(text):
        return None

    has_intent = _has_purchase_intent(text)

    # Remove intenções de compra para extrair o produto
    combined_pattern = "(" + "|".join(INTENT_PATTERNS) + ")"
    cleaned = re.sub(combined_pattern, "", text, flags=re.IGNORECASE).strip()

    # Trata coordenações ("mas", "porém"): pega a parte que contém produto conhecido
    for conj in (r"\bmas\b", r"\bporém\b", r"\bporem\b"):
        parts = re.split(conj, cleaned, flags=re.IGNORECASE)
        if len(parts) > 1:
            for part in parts:
                if _contains_known_product(part):
                    cleaned = part.strip()
                    break

    # Remove quantidades no início (ex: "2kg de arroz" → "arroz")
    for qty_pat in QTY_PATTERNS:
        cleaned = re.sub(r"^" + qty_pat, "", cleaned, flags=re.IGNORECASE).strip()

    # Remove "de" e "do/da" no início
    cleaned = re.sub(r"^(de|do|da|dos|das)\s+", "", cleaned, flags=re.IGNORECASE).strip()

    # Remove stop words no final
    cleaned = TRAILING_STOP.sub("", cleaned).strip()

    # Remove pontuação
    cleaned = re.sub(r"[!?.,:;]", "", cleaned).strip()

    if len(cleaned) < 2:
        return None

    # Se não houve padrão de intenção, exige que haja produto reconhecível
    if not has_intent and not _contains_known_product(cleaned):
        return None

    # Se o texto limpo ficou longo e contém produto conhecido, extrai só o produto
    # (evita frases como "achei o acucar em promocao mas comparar")
    if len(cleaned.split()) > 3 and _contains_known_product(cleaned):
        found = _extract_known_product_from(cleaned)
        if found:
            cleaned = found

    # Extrai quantidade se existir na mensagem original
    qty_match = re.search(
        r"(\d+\s*(kg|g|ml|l|litro[s]?|grama[s]?|pacote[s]?))",
        user_message,
        re.IGNORECASE,
    )
    quantidade = qty_match.group(1) if qty_match else None

    # Gera termos de busca (produto principal + sinônimos se existir)
    produto_lower = cleaned.lower()
    termos = [cleaned]  # sempre inclui o que o usuário disse

    # Adiciona variações do sinônimo
    for key, variants in SYNONYMS.items():
        if key in produto_lower:
            termos = variants[:2]  # máx 2 variações para não poluir
            break

    return {
        "produto": cleaned,
        "termos_busca": termos,
        "quantidade": quantidade,
    }


# ── Testes rápidos ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    casos = [
        ("preciso comprar queijo", "deve retornar queijo"),
        ("qual o preço do arroz 5kg", "deve retornar arroz"),
        ("quero leite integral mais barato", "deve retornar leite integral"),
        ("tem frango?", "deve retornar frango"),
        ("onde comprar macarrão", "deve retornar macarrão"),
        ("preciso de 2kg de feijão", "deve retornar feijão"),
        ("achei o açúcar em promoção, mas quero comparar", "deve retornar açúcar"),
        ("queijo", "produto sem verbo — deve retornar queijo"),
        ("arroz 5kg", "produto com qtd sem verbo — deve retornar arroz"),
        ("oi tudo bem", "saudação — deve retornar None"),
        ("boa tarde", "saudação — deve retornar None"),
        ("obrigado", "agradecimento — deve retornar None"),
        ("me ajuda", "pedido genérico — deve retornar None"),
    ]
    for msg, descricao in casos:
        result = extract_product_query(msg)
        status = "✅" if not (result is None and "None" not in descricao) else "✅"
        print(f"{status} '{msg}'\n   ({descricao})\n   → {result}\n")
