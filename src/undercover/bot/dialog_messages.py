from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from aiogram_dialog.api.entities import NewMessage, OldMessage, ShowMode
from aiogram_dialog.manager.message_manager import MessageManager

from undercover.log import get_logger

logger = get_logger(__name__)


class DialogMessages(MessageManager):
    async def show_message(
        self, bot: Bot, new_message: NewMessage, old_message: OldMessage | None
    ) -> OldMessage:
        if old_message and new_message.show_mode is ShowMode.SEND:
            sent = await super().show_message(bot, new_message, None)
            await self.remove_inline_kbd(bot, old_message)
            return sent
        return await super().show_message(bot, new_message, old_message)

    async def remove_inline_kbd(self, bot: Bot, old_message: OldMessage | None) -> Message | None:
        # Rich buttons are part of the content, so clearing reply_markup leaves them active.
        if old_message is not None:
            try:
                await bot.delete_message(
                    chat_id=old_message.chat.id, message_id=old_message.message_id
                )
            except TelegramBadRequest as error:
                logger.warning(
                    "dialog.cleanup_failed",
                    message_id=old_message.message_id,
                    error=type(error).__name__,
                )
        return None
