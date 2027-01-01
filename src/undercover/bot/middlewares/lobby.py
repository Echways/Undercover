from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.filters import CommandObject
from aiogram.types import Chat, TelegramObject

from undercover.bot.deep_links import JOIN_PAYLOAD
from undercover.bot.turn_clock import KeyedLocks


class LobbyMiddleware(BaseMiddleware):
    """Serialize lobby changes, including joins originating in private chats."""

    def __init__(self) -> None:
        self._locks = KeyedLocks()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        chat: Chat | None = data.get("event_chat")
        if chat is None:
            return await handler(event, data)

        chat_id = chat.id
        command: CommandObject | None = data.get("command")
        if command and command.command == "start" and command.args:
            match = JOIN_PAYLOAD.fullmatch(command.args)
            if match:
                chat_id = int(match[1])

        async with self._locks.held(str(chat_id)):
            return await handler(event, data)
