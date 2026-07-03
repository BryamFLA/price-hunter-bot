"""
Gerenciador de lojas — adiciona, lista e desativa lojas cadastradas.

Uso:
    python manage_stores.py list
    python manage_stores.py add
    python manage_stores.py toggle <id>
"""

import sys
import json
from pathlib import Path

STORES_FILE = Path(__file__).parent / "config" / "stores.json"


def load_stores():
    if STORES_FILE.exists():
        return json.loads(STORES_FILE.read_text(encoding="utf-8"))
    # Lojas padrão (copiadas do orchestrator)
    return [
        {"id": "mano_manfroi", "nome": "Mano Manfroi", "bairro": "Vila Nova / São Miguel", "tipo": "Supermercado", "ativo": True, "scraper": "ManoManfroiScraper", "base_url": "https://manomanfroi.com.br"},
        {"id": "super_vipi",   "nome": "Super VIPI",   "bairro": "Centro",              "tipo": "Supermercado", "ativo": True, "scraper": "SuperVipiScraper",   "base_url": "https://supervipi.com.br"},
        {"id": "italo",        "nome": "Ítalo",         "bairro": "Centro / Pinheirinho", "tipo": "Supermercado", "ativo": True, "scraper": "GenericSiteScraper", "base_url": None},
        {"id": "brazao",       "nome": "Brazão",        "bairro": "Av. Luiz A. Faedo",   "tipo": "Supermercado", "ativo": True, "scraper": "GenericSiteScraper", "base_url": None},
        {"id": "google",       "nome": "Google Shopping","bairro": "Online",             "tipo": "Agregador",    "ativo": True, "scraper": "GoogleShoppingScraper","base_url": None},
    ]


def save_stores(stores):
    STORES_FILE.parent.mkdir(parents=True, exist_ok=True)
    STORES_FILE.write_text(
        json.dumps(stores, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"✅ Salvo em {STORES_FILE}")


def cmd_list(stores):
    print(f"\n{'ID':<18} {'Nome':<22} {'Tipo':<14} {'Status'}")
    print("─" * 68)
    for s in stores:
        status = "✅ ativo" if s["ativo"] else "⏸️  inativo"
        print(f"{s['id']:<18} {s['nome']:<22} {s['tipo']:<14} {status}")
        if s.get("base_url"):
            print(f"   {'':18} {s['base_url']}")
    print()


def cmd_add(stores):
    print("\n➕ Adicionar nova loja\n")
    store = {}
    store["nome"]     = input("Nome da loja: ").strip()
    store["id"]       = store["nome"].lower().replace(" ", "_")
    store["bairro"]   = input("Bairro/Região: ").strip()
    store["tipo"]     = input("Tipo [Supermercado/Atacado/Hortifruti]: ").strip() or "Supermercado"
    store["base_url"] = input("Site (deixe em branco se não tiver): ").strip() or None
    store["ativo"]    = True
    store["scraper"]  = "GenericSiteScraper"

    stores.append(store)
    save_stores(stores)
    print(f"✅ '{store['nome']}' adicionada com sucesso!")


def cmd_toggle(stores, store_id):
    for s in stores:
        if s["id"] == store_id:
            s["ativo"] = not s["ativo"]
            estado = "ativada" if s["ativo"] else "desativada"
            save_stores(stores)
            print(f"✅ '{s['nome']}' {estado}")
            return
    print(f"❌ Loja '{store_id}' não encontrada")


if __name__ == "__main__":
    stores = load_stores()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"

    if cmd == "list":
        cmd_list(stores)
    elif cmd == "add":
        cmd_add(stores)
    elif cmd == "toggle" and len(sys.argv) > 2:
        cmd_toggle(stores, sys.argv[2])
    else:
        print("Uso: python manage_stores.py [list | add | toggle <id>]")
