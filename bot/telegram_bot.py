"""
PriceHunter Bot - Telegram
Interface do usuário: recebe mensagens, chama o pipeline, responde.
"""

import json
import logging
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

from config.settings import TELEGRAM_TOKEN, ALLOWED_CHAT_IDS
from core import conversation
from core.pipeline import process_message

logger = logging.getLogger(__name__)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

_STORES_FILE = Path(__file__).parent.parent / "config" / "stores.json"


# ── Whitelist ─────────────────────────────────────────────────────────────────

def _is_allowed(update: Update) -> bool:
    if not ALLOWED_CHAT_IDS:
        return True  # se não configurou, permite todos (útil no primeiro uso)
    return update.effective_chat.id in ALLOWED_CHAT_IDS


# ── Comandos ──────────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return
    await update.message.reply_text(
        "Olá! Sou o *PriceHunter* de Francisco Beltrão.\n\n"
        "Me diga o que você quer comprar e eu busco o preço nas lojas da cidade.\n\n"
        "Pode mandar qualquer coisa, como:\n"
        "• _queijo_\n"
        "• _arroz 5kg_\n"
        "• _preciso de frango_\n\n"
        "Use /cancelar se quiser recomeçar a qualquer momento.",
        parse_mode="Markdown",
    )


async def ajuda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return
    lojas = json.loads(_STORES_FILE.read_text(encoding="utf-8"))
    ativas = [l for l in lojas if l["ativo"]]
    nomes = "\n".join(f"• {l['nome']}" for l in ativas)
    await update.message.reply_text(
        f"*Como usar:*\n"
        f"Mande o nome do produto. Vou perguntar detalhes se precisar, "
        f"depois busco nas lojas e te dou os preços.\n\n"
        f"*Lojas monitoradas:*\n{nomes}\n\n"
        f"*Comandos:*\n"
        f"/cancelar — reinicia a busca atual\n"
        f"/lojas — ver status das lojas",
        parse_mode="Markdown",
    )


async def lojas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return
    stores = json.loads(_STORES_FILE.read_text(encoding="utf-8"))
    lines = ["*Lojas cadastradas:*\n"]
    for s in stores:
        status = "✅" if s["ativo"] else "⏸ inativa"
        site = s.get("site_promocoes") or "sem site"
        whats = s.get("whatsapp") or "sem WhatsApp"
        lines.append(f"{status} *{s['nome']}*")
        lines.append(f"   Site: `{site}`")
        lines.append(f"   WhatsApp: `{whats}`\n")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return
    chat_id = update.effective_chat.id
    if conversation.is_active(chat_id):
        conversation.clear(chat_id)
        await update.message.reply_text("Busca cancelada. Me diga outro produto quando quiser.")
    else:
        await update.message.reply_text("Nenhuma busca em andamento. Me diga o que você quer comprar.")


# ── Handler principal ─────────────────────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        logger.warning(f"Acesso negado para chat_id={update.effective_chat.id}")
        return

    chat_id = update.effective_chat.id
    user_text = update.message.text.strip()

    # Mostra "digitando..." enquanto processa
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    result = await process_message(chat_id, user_text)

    if result.status == "question":
        await update.message.reply_text(result.text)

    elif result.status == "searching":
        await update.message.reply_text(
            f"Buscando *{result.produto}* nas lojas...",
            parse_mode="Markdown",
        )

    elif result.status == "no_results":
        await update.message.reply_text(result.text, parse_mode="Markdown")

    elif result.status == "error":
        await update.message.reply_text(result.text)

    elif result.status == "done":
        await update.message.reply_text(
            _format_results(result.produto, result.results),
            parse_mode="Markdown",
        )


# ── Formatação ────────────────────────────────────────────────────────────────

def _format_results(produto: str, results: list[dict]) -> str:
    lines = [f"*{produto.title()}*\n{'─' * 24}\n"]

    medals = ["🥇", "🥈", "🥉"]
    for i, r in enumerate(results[:8]):
        medal = medals[i] if i < 3 else "  "
        preco = f"R$ {r['preco']:.2f}".replace(".", ",")

        lines.append(f"{medal} *{r['loja']}*")
        lines.append(f"    {r['produto']}")
        lines.append(f"    💰 {preco}")
        if r.get("obs"):
            lines.append(f"    _{r['obs']}_")
        lines.append("")

    # Variação % em relação ao mais barato
    if len(results) > 1:
        menor = results[0]["preco"]
        maior = results[-1]["preco"]
        variacao = ((maior - menor) / menor) * 100
        lines.append(f"{'─' * 24}")
        lines.append(f"Diferença: {variacao:.0f}% entre o mais barato e o mais caro")

    return "\n".join(lines)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ajuda", ajuda))
    app.add_handler(CommandHandler("lojas", lojas))
    app.add_handler(CommandHandler("cancelar", cancelar))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("PriceHunter Bot iniciado")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
