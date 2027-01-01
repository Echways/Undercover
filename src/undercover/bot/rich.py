from itertools import batched
from typing import Any

from aiogram import Bot
from aiogram.client.session.middlewares.base import BaseRequestMiddleware, NextRequestMiddlewareType
from aiogram.methods import (
    EditMessageMedia,
    EditMessageText,
    Response,
    SendMessage,
    SendPhoto,
    SendRichMessage,
    TelegramMethod,
)
from aiogram.types import (
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputRichBlockButtons,
    InputRichBlockParagraph,
    InputRichBlockPhoto,
    InputRichBlockSectionHeading,
    InputRichBlockUnion,
    InputRichMessage,
    RichMessageButton,
    RichTextBold,
)

from undercover.texts import Buttons

_POSITIVE = frozenset(
    {
        Buttons.PLAY,
        Buttons.JOIN_LOBBY,
        Buttons.PLAY_AGAIN,
        Buttons.CATEGORIES_DONE,
        Buttons.START_DISCUSSION,
        Buttons.SHOW_RESULT,
    }
)
_DESTRUCTIVE = frozenset(
    {Buttons.SHOW_SPIES, Buttons.UNDO_NAME, Buttons.RESTART, Buttons.LEAVE_LOBBY}
)


def _style(label: str) -> str:
    if label in _DESTRUCTIVE:
        return "danger"
    if label in _POSITIVE or label.startswith("• "):
        return "success"
    return "primary"


def rich_content(
    text: str, markup: InlineKeyboardMarkup | None = None, photo: InputMediaPhoto | None = None
) -> InputRichMessage:
    blocks: list[InputRichBlockUnion] = []
    if photo is not None:
        blocks.append(InputRichBlockPhoto(photo=photo))
    title, _, body = text.partition("\n")
    if title:
        if body and len(title) <= 80:
            blocks.append(InputRichBlockSectionHeading(text=title, size=3))
        else:
            blocks.append(InputRichBlockParagraph(text=RichTextBold(text=title)))
    for paragraph in body.split("\n\n"):
        if paragraph.strip():
            blocks.append(InputRichBlockParagraph(text=paragraph.strip("\n")))
    if markup:
        for row in markup.inline_keyboard:
            width = 1 if any(len(item.text) > 20 for item in row) else 8
            for group in batched(row, width, strict=False):
                buttons = [
                    RichMessageButton(
                        text=item.text,
                        style=item.style or _style(item.text),
                        callback_data=item.callback_data,
                        url=item.url,
                    )
                    for item in group
                ]
                blocks.append(InputRichBlockButtons(buttons=buttons, align="center"))
    return InputRichMessage(blocks=blocks)


def rich_request(method: TelegramMethod[Any]) -> TelegramMethod[Any]:
    """Translate the bot and aiogram-dialog requests at the shared transport boundary."""
    if not isinstance(method, SendMessage | SendPhoto | EditMessageText | EditMessageMedia):
        return method
    keyboard = method.reply_markup
    if keyboard is not None and not isinstance(keyboard, InlineKeyboardMarkup):
        return method

    if isinstance(method, SendMessage | SendPhoto):
        if isinstance(method, SendPhoto):
            content = rich_content(
                method.caption or "",
                keyboard,
                InputMediaPhoto(media=method.photo, has_spoiler=method.has_spoiler),
            )
        else:
            content = rich_content(method.text, keyboard)
        return SendRichMessage(
            chat_id=method.chat_id,
            rich_message=content,
            message_thread_id=method.message_thread_id,
            business_connection_id=method.business_connection_id,
            direct_messages_topic_id=method.direct_messages_topic_id,
            disable_notification=method.disable_notification,
            protect_content=method.protect_content,
            reply_parameters=method.reply_parameters,
            message_effect_id=method.message_effect_id,
        )

    if isinstance(method, EditMessageMedia):
        if not isinstance(method.media, InputMediaPhoto):
            return method
        content = rich_content(
            method.media.caption or "",
            keyboard,
            InputMediaPhoto(media=method.media.media, has_spoiler=method.media.has_spoiler),
        )
    elif method.text is not None:
        content = rich_content(method.text, keyboard)
    else:
        return method
    return EditMessageText(
        chat_id=method.chat_id,
        message_id=method.message_id,
        inline_message_id=method.inline_message_id,
        business_connection_id=method.business_connection_id,
        rich_message=content,
    )


class RichMessageMiddleware(BaseRequestMiddleware):
    async def __call__(
        self, make_request: NextRequestMiddlewareType[Any], bot: Bot, method: TelegramMethod[Any]
    ) -> Response[Any]:
        return await make_request(bot, rich_request(method))
