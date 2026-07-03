"""
Gerencia o estado da conversa multi-turn por usuário.
Armazenamento em memória — suficiente para uso pessoal.
"""

from typing import Optional

# Estado por chat_id: {"messages": [...], "stage": "clarify" | "searching"}
_conversations: dict[int, dict] = {}


def get_messages(chat_id: int) -> list[dict]:
    """Retorna o histórico de mensagens da conversa ativa, ou lista vazia."""
    return _conversations.get(chat_id, {}).get("messages", [])


def add_message(chat_id: int, role: str, content: str) -> None:
    """Adiciona uma mensagem ao histórico. Cria a conversa se não existir."""
    if chat_id not in _conversations:
        _conversations[chat_id] = {"messages": [], "stage": "clarify"}
    _conversations[chat_id]["messages"].append({"role": role, "content": content})


def set_stage(chat_id: int, stage: str) -> None:
    if chat_id in _conversations:
        _conversations[chat_id]["stage"] = stage


def get_stage(chat_id: int) -> Optional[str]:
    return _conversations.get(chat_id, {}).get("stage")


def clear(chat_id: int) -> None:
    """Remove toda a conversa do usuário (após busca concluída ou /cancelar)."""
    _conversations.pop(chat_id, None)


def is_active(chat_id: int) -> bool:
    return chat_id in _conversations
