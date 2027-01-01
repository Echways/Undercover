import asyncio

from aiogram import Dispatcher, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message

from fake_bot import CHAT_ID, FakeSession, callback_update, make_bot, message_update
from undercover.bot.middlewares.lobby import LobbyMiddleware


async def test_direct_join_and_group_button_share_one_lock() -> None:
    dispatcher = Dispatcher()
    router = Router()
    guard = LobbyMiddleware()
    router.message.middleware(guard)
    router.callback_query.middleware(guard)
    bot = make_bot(FakeSession())
    entered = asyncio.Event()
    release = asyncio.Event()
    seen: list[int] = []

    @router.message(CommandStart())
    @router.callback_query()
    async def join(event: Message | CallbackQuery) -> None:
        assert event.from_user
        seen.append(event.from_user.id)
        if isinstance(event, Message):
            entered.set()
            await release.wait()

    dispatcher.include_router(router)
    async with asyncio.timeout(3), asyncio.TaskGroup() as tasks:
        tasks.create_task(
            dispatcher.feed_update(
                bot,
                message_update(
                    f"/start join_{CHAT_ID}", user_id=11, chat_id=11, chat_type="private"
                ),
            )
        )
        await entered.wait()
        tasks.create_task(
            dispatcher.feed_update(bot, callback_update("join", user_id=22, update_id=2))
        )
        await asyncio.sleep(0)
        await dispatcher.feed_update(
            bot, callback_update("join", user_id=33, chat_id=CHAT_ID - 1, update_id=3)
        )
        assert seen == [11, 33]
        release.set()
    assert seen == [11, 33, 22]
