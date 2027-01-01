import json

import pytest
from aiogram import Dispatcher
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import (
    AnswerCallbackQuery,
    DeleteMessage,
    EditMessageText,
    SendMessage,
    SendRichMessage,
)
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputFile,
    InputRichBlockButtons,
    InputRichBlockPhoto,
    RichBlockParagraph,
    RichBlockPhoto,
    RichMessage,
)
from aiogram_dialog import setup_dialogs
from aiogram_dialog.api.entities import NewMessage, OldMessage, ShowMode
from aiogram_dialog.test_tools.memory_storage import JsonMemoryStorage

from discussion_harness import make_state
from fake_bot import (
    HOST_ID,
    FakeSession,
    callback_update,
    make_bot,
    message_update,
    photo_message,
)
from fake_games import FakeGameStateRepository
from fake_words import FakeWords, pizza
from undercover.bot.boards import FeedBoard
from undercover.bot.dialog_messages import DialogMessages
from undercover.bot.rich import RichMessageMiddleware, rich_content
from undercover.bot.routers.reveal import start_reveal
from undercover.bot.routers.setup import create_setup_dialog
from undercover.bot.routers.start import create_start_router
from undercover.texts import Buttons


async def test_photo_and_buttons_survive_rich_edit() -> None:
    session = FakeSession()
    session.middleware(RichMessageMiddleware())
    bot = make_bot(session)
    msg = photo_message(44)
    assert msg.photo
    result = msg.model_copy(
        update={
            "photo": None,
            "rich_message": RichMessage(blocks=[RichBlockPhoto(photo=msg.photo)]),
        }
    )
    session.results[SendRichMessage] = [result]
    state = make_state()
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=Buttons.SHOW_SPIES, callback_data="talk:spies")]
        ]
    )
    board = FeedBoard()
    state.current_message_id = await board.show(
        bot, state, BufferedInputFile(b"image", filename="test.jpg"), "Ход\n<Аня> & Борис", keyboard
    )
    assert state.current_photo_id == "photo-44"
    (sent,) = session.calls(SendRichMessage)
    files: dict[str, InputFile] = {}
    payload = json.loads(session.prepare_value(sent.rich_message, bot=bot, files=files))
    assert len(files) == 1
    assert payload["blocks"][0]["photo"]["media"].startswith("attach://")
    assert payload["blocks"][2]["text"] == "<Аня> & Борис"
    assert payload["blocks"][-1]["buttons"][0]["style"] == "danger"
    await board.revise(bot, state, "Время вышло")
    (edit,) = session.calls(EditMessageText)
    assert edit.text is None and edit.message_id == 44
    block, caption = edit.rich_message.blocks
    assert isinstance(block, InputRichBlockPhoto)
    assert block.photo.media == "photo-44"
    assert caption.text.text == "Время вышло"


def test_rows_keep_actions_and_split_at_telegram_limit() -> None:
    row = [InlineKeyboardButton(text=Buttons.PLAY, callback_data=str(i)) for i in range(9)]
    message = rich_content("Игра", InlineKeyboardMarkup(inline_keyboard=[row]))
    rows = [b.buttons for b in message.blocks or [] if isinstance(b, InputRichBlockButtons)]
    assert [len(r) for r in rows] == [8, 1]
    assert [item.callback_data for r in rows for item in r] == [str(i) for i in range(9)]
    assert all(item.style == "success" for r in rows for item in r)


async def test_real_dialog_sends_rich_setup_and_accepts_embedded_button() -> None:
    session = FakeSession()
    session.middleware(RichMessageMiddleware())
    bot = make_bot(session)
    dispatcher = Dispatcher(storage=JsonMemoryStorage(), games=FakeGameStateRepository())
    words = FakeWords(pizza()).cached()
    dispatcher.include_router(create_start_router(words))
    dispatcher.include_router(create_setup_dialog(words, start_reveal))
    setup_dialogs(dispatcher, message_manager=DialogMessages())
    responses = [
        photo_message(n, HOST_ID).model_copy(
            update={
                "photo": None,
                "rich_message": RichMessage(blocks=[RichBlockParagraph(text="Текст")]),
            }
        )
        for n in range(10, 14)
    ]
    session.results[SendRichMessage] = responses.copy()
    for i, text in enumerate(("/start", "2")):
        await dispatcher.feed_update(
            bot, message_update(text, chat_id=HOST_ID, chat_type="private", update_id=i + 1)
        )
    assert not session.calls(SendMessage)
    assert session.calls(DeleteMessage)[0].message_id == 11
    assert session.requests.index(session.calls(DeleteMessage)[0]) > session.requests.index(
        session.calls(SendRichMessage)[-1]
    )
    request = session.calls(SendRichMessage)[-1]
    buttons = [
        button
        for row in request.rich_message.blocks
        if isinstance(row, InputRichBlockButtons)
        for button in row.buttons
    ]
    auto = next(b for b in buttons if b.text == Buttons.AUTOFILL_NAMES)
    assert auto.callback_data
    event = callback_update(auto.callback_data, chat_id=HOST_ID, message_id=12, update_id=3)
    assert event.callback_query
    event = event.model_copy(
        update={"callback_query": event.callback_query.model_copy(update={"message": responses[2]})}
    )
    await dispatcher.feed_update(bot, event)
    edit = session.calls(EditMessageText)[-1]
    assert edit.message_id == 12
    assert any(
        b.text == Buttons.PLAY
        for row in edit.rich_message.blocks
        if isinstance(row, InputRichBlockButtons)
        for b in row.buttons
    )
    assert session.calls(AnswerCallbackQuery)


async def test_failed_replacement_preserves_the_previous_setup() -> None:
    session = FakeSession()
    session.middleware(RichMessageMiddleware())
    session.failures[SendRichMessage] = TelegramBadRequest(
        method=SendMessage(chat_id=HOST_ID, text="x"), message="rejected"
    )
    previous = OldMessage(
        message_id=77, chat=photo_message(77).chat, media_id=None, media_uniq_id=None
    )
    new = NewMessage(show_mode=ShowMode.SEND, chat=previous.chat, text="Новый экран")
    with pytest.raises(TelegramBadRequest):
        await DialogMessages().show_message(make_bot(session), new, previous)
    assert not session.calls(DeleteMessage)
