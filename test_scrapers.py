"""
Script de teste — rode antes de subir o bot para verificar se tudo funciona.

Uso:
    python test_scrapers.py
    python test_scrapers.py queijo
    python test_scrapers.py "arroz 5kg"
"""

import asyncio
import sys
import os

# Permite rodar da raiz do projeto
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.nlp import extract_product_query
from core.orchestrator import SearchOrchestrator


async def main():
    produto_raw = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "queijo"
    print(f"\n🔍 Testando busca: '{produto_raw}'\n{'─'*40}")

    # NLP
    query = extract_product_query(produto_raw)
    if not query:
        print("❌ NLP não conseguiu extrair produto")
        return

    print(f"✅ NLP → produto: '{query['produto']}'")
    print(f"   termos: {query['termos_busca']}")
    print(f"   quantidade: {query['quantidade']}\n")

    # Busca
    print("⏳ Buscando nos mercados (pode demorar até 15s)...\n")
    orchestrator = SearchOrchestrator()

    try:
        results = await orchestrator.search(query)
    except Exception as e:
        print(f"❌ Erro na busca: {e}")
        return

    if not results:
        print("😕 Nenhum resultado encontrado")
        print("\nPossíveis causas:")
        print("  - Nenhum mercado tem site com preços scrapeáveis")
        print("  - Google bloqueou o scraping (use SERPAPI_KEY)")
        print("  - Timeout de rede")
        return

    print(f"✅ {len(results)} resultado(s) encontrado(s):\n")
    print(f"{'Loja':<22} {'Produto':<35} {'Preço':>10}  {'Fonte'}")
    print("─" * 80)

    medals = ["🥇", "🥈", "🥉"]
    for i, r in enumerate(results):
        medal = medals[i] if i < 3 else "  "
        preco = f"R$ {r['preco']:.2f}".replace(".", ",")
        nome = r.get("nome_produto", "")[:33]
        loja = r["loja"][:20]
        fonte = r.get("fonte", "")
        print(f"{medal} {loja:<20} {nome:<35} {preco:>10}  [{fonte}]")

    print("\n✅ Teste concluído com sucesso!")


if __name__ == "__main__":
    # Carrega .env se existir
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    asyncio.run(main())
