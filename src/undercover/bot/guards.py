from aiogram.types import CallbackQuery

from undercover.bot.acks import ack
from undercover.game.models import GameSessionState, GameStatus, Seating, speaker_at
from undercover.redis.game_state import GameStateRepository
from undercover.texts import Discussion, Errors, Vote


def may_act(state: GameSessionState, user_id: int) -> bool:
    if user_id == state.host_user_id:
        return True
    if state.seating is not Seating.GROUP:
        return False
    return _is_voter(state, user_id) or _current_speaker_id(state) == user_id


async def load_game_in_phase(
    callback: CallbackQuery,
    session_id: str,
    games: GameStateRepository,
    expected: GameStatus,
    wrong_phase: str,
    denied: str = Errors.NOT_HOST,
) -> GameSessionState | None:
    state = await games.load(session_id)
    if state is None or callback.message is None or callback.message.chat.id != state.chat_id:
        await ack(callback, Errors.SESSION_NOT_FOUND, show_alert=True)
        return None
    if state.status is not expected:
        await ack(callback, wrong_phase, show_alert=True)
        return None
    if not may_act(state, callback.from_user.id):
        await ack(callback, denied, show_alert=True)
        return None
    return state


async def load_discussion(
    callback: CallbackQuery, session_id: str, games: GameStateRepository
) -> GameSessionState | None:
    return await load_game_in_phase(
        callback,
        session_id,
        games,
        GameStatus.DISCUSSION,
        Discussion.WRONG_PHASE,
        Discussion.NOT_YOUR_TURN,
    )


async def load_finished(
    callback: CallbackQuery, session_id: str, games: GameStateRepository
) -> GameSessionState | None:
    return await load_game_in_phase(
        callback, session_id, games, GameStatus.FINISHED, Discussion.GAME_IS_ON
    )


async def load_voting(
    callback: CallbackQuery, session_id: str, games: GameStateRepository
) -> GameSessionState | None:
    return await load_game_in_phase(
        callback, session_id, games, GameStatus.VOTING, Vote.WRONG_PHASE
    )


async def deny_non_host(callback: CallbackQuery, state: GameSessionState) -> bool:
    if callback.from_user.id == state.host_user_id:
        return False
    await ack(callback, Errors.NOT_HOST, show_alert=True)
    return True


def _is_voter(state: GameSessionState, user_id: int) -> bool:
    return state.ballot is not None and any(player.user_id == user_id for player in state.players)


def _current_speaker_id(state: GameSessionState) -> int | None:
    if state.status is not GameStatus.DISCUSSION:
        return None
    player = speaker_at(state, state.discussion_cursor)
    return None if player is None else player.user_id
