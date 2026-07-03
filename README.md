# 🛒 PriceHunter Bot — Francisco Beltrão

Bot Telegram que busca e compara preços de produtos nos mercados de Francisco Beltrão - PR.

## Como funciona

O usuário manda uma mensagem como **"preciso comprar queijo"** e o bot:
1. Extrai o produto da mensagem (NLP simples em português)
2. Dispara buscas em paralelo em todos os mercados cadastrados
3. Retorna uma lista ordenada do mais barato ao mais caro

## Mercados cadastrados

| Loja | Estratégia | Site |
|------|-----------|------|
| Mano Manfroi | Scraping site + Google | manomanfroi.com.br |
| Super VIPI | Scraping site + Google | supervipi.com.br |
| Ítalo Supermercados | Google fallback | - |
| Brazão Supermercado | Google fallback | - |
| Google Shopping | SerpAPI / scraping | - |

---

## Instalação

### 1. Pré-requisitos

- Python 3.11+
- Conta no Telegram

### 2. Clonar e instalar dependências

```bash
git clone https://github.com/seu-usuario/price-hunter
cd price-hunter
pip install -r requirements.txt
```

### 3. Criar o bot no Telegram

1. Abra o Telegram e procure por **@BotFather**
2. Envie `/newbot`
3. Escolha um nome: `PriceHunter Beltrão`
4. Escolha um username: `pricehunter_beltrao_bot`
5. Copie o **token** que o BotFather gerar

### 4. Configurar o .env

```bash
cp .env.example .env
```

Edite o `.env` e coloque seu token:
```
TELEGRAM_TOKEN=1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ
```

### 5. (Opcional) SerpAPI para Google Shopping

Para resultados mais estáveis no Google Shopping, crie uma conta gratuita em:
**https://serpapi.com/** — plano gratuito inclui **100 buscas/mês**.

Adicione ao `.env`:
```
SERPAPI_KEY=seu_key_aqui
```

### 6. Rodar o bot

```bash
python -m bot.telegram_bot
```

Ou com uvicorn para produção:
```bash
# Instale PM2 (recomendado para manter rodando)
npm install -g pm2
pm2 start "python -m bot.telegram_bot" --name price-hunter
pm2 save
pm2 startup
```

---

## Estrutura do projeto

```
price_hunter/
├── bot/
│   └── telegram_bot.py       # Handler do Telegram, formatação
├── core/
│   ├── nlp.py                # Extração de produto de texto natural
│   └── orchestrator.py       # Dispara buscas em paralelo
├── scrapers/
│   ├── google_shopping.py    # SerpAPI + scraping direto
│   ├── mano_manfroi.py       # Scraper específico Mano Manfroi
│   ├── supervipi.py          # Scraper específico Super VIPI
│   └── generic_site.py       # Scraper genérico + Google fallback
├── config/
│   └── settings.py           # Variáveis de ambiente
├── .env.example              # Template de configuração
├── requirements.txt
└── README.md
```

---

## Adicionando novas lojas

Edite `core/orchestrator.py` e adicione uma entrada no array `STORES`:

```python
{
    "id": "nome_interno",
    "nome": "Nome da Loja",
    "bairro": "Bairro",
    "tipo": "Supermercado",
    "ativo": True,
    "scraper": "GenericSiteScraper",  # ou crie um scraper específico
    "config": {"base_url": "https://site-da-loja.com.br"},
},
```

---

## Melhorias planejadas (pós-MVP)

- [ ] Cache Redis — evitar rebuscar o mesmo produto por 30 min
- [ ] Histórico de preços por produto/loja
- [ ] Alerta de preço: "me avisa se queijo baixar de R$ 12"
- [ ] Canal WhatsApp via Evolution API
- [ ] Painel admin para gerenciar lojas
- [ ] Suporte a lista de compras completa

---

## Limitações do MVP

- Sites sem preço online (maioria dos mercados locais) retornam via Google Shopping, que pode ter preços desatualizados
- O scraping direto pode quebrar se os sites mudarem seu HTML
- Google pode bloquear scraping direto — use SerpAPI para produção

---

## Licença

MIT — use e modifique à vontade.
