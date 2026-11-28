"""Инварианты control-сообщений v2 (ничья, отмена, сдача, реванш).

Перенесено с v1-пути (backend.session.messages, удалён): те же инварианты
проверяются на живом обработчике backend.ws_control_handlers.
"""

import pytest
from unittest.mock import AsyncMock, patch

from backend.ws_control_handlers import (
    handle_cancel_game,
    handle_offer_draw,
    handle_request_rematch,
    handle_resign,
)


def _game(**overrides):
    game = {
        "room_id": "room1",
        "board": {i: None for i in range(1, 63)},
        "mover": "белый",
        "game_over": False,
        "move_history": [],
        "players": {"p-white": "белый", "p-black": "черный"},
    }
    game.update(overrides)
    return game


def _room(**overrides):
    room = {
        "room_id": "room1",
        "type": "public",
        "players": {"p-white": "белый", "p-black": "черный"},
        "rematch_ready": [],
    }
    room.update(overrides)
    return room


class Store:
    """Хранилище состояния + патчи redis-IO для обработчиков."""

    def __init__(self, game, room):
        self.game = game
        self.room = room
        self._patches = [
            patch("backend.ws_control_handlers.get_game", new_callable=AsyncMock, side_effect=self._get_game),
            patch("backend.ws_control_handlers.get_room", new_callable=AsyncMock, side_effect=self._get_room),
            patch("backend.ws_control_handlers.set_game", new_callable=AsyncMock, side_effect=self._set_game),
            patch("backend.ws_control_handlers.set_room", new_callable=AsyncMock, side_effect=self._set_room),
        ]

    async def _get_game(self, rid):
        return self.game if rid == "room1" else None

    async def _get_room(self, rid):
        return self.room if rid == "room1" else None

    async def _set_game(self, rid, g):
        self.game = dict(g)

    async def _set_room(self, rid, r):
        self.room = dict(r)

    def __enter__(self):
        self._context_managers = [p for p in self._patches]
        self._started = [p.start() for p in self._patches]
        return self

    def __exit__(self, *args):
        for p in self._patches:
            p.stop()


@pytest.fixture
def ws():
    mock = AsyncMock()
    mock.send_json = AsyncMock()
    return mock


@pytest.mark.asyncio
class TestOfferDrawV2:
    async def test_mutual_draw_agreement(self, ws):
        black_ws = AsyncMock(send_json=AsyncMock())
        with patch(
            "backend.ws_manager.manager.connections",
            {"room1": {"p-white": ws, "p-black": black_ws}},
        ):
            with Store(_game(draw_offer_from="белый"), _room(rematch_ready=["x"])) as st:
                with patch(
                    "backend.ws_control_handlers._finish_game_locked",
                    new_callable=AsyncMock,
                ) as finish:
                    ok = await handle_offer_draw("room1", "p-black", ws, is_ai_room=False)

        assert ok is True
        finish.assert_called_once()
        assert finish.call_args.kwargs.get("reason") == "draw_agreed"
        assert st.game is not None

    async def test_double_offer_from_same_player_is_noop(self, ws):
        with Store(_game(draw_offer_from="белый"), _room()) as st:
            with patch("backend.ws_control_handlers.send_control_v1", new_callable=AsyncMock) as send:
                ok = await handle_offer_draw("room1", "p-white", ws, is_ai_room=False)

        assert ok is True
        assert st.game.get("draw_offer_from") == "белый"
        send.assert_called_once()
        assert send.call_args.args[3]["message_code"] == "draw.already_offered"

    async def test_bot_declines_draw(self, ws):
        with Store(_game(), _room()) as st:
            with patch("backend.ws_control_handlers.send_control_v1", new_callable=AsyncMock) as send:
                ok = await handle_offer_draw("room1", "human", ws, is_ai_room=True)

        assert ok is True
        assert st.game.get("draw_offer_from") is None
        send.assert_called_once()
        assert send.call_args.args[3]["status"] == "draw_declined"

    async def test_resign_after_game_over_is_noop(self, ws):
        with Store(_game(game_over=True), _room()) as st:
            with patch("backend.ws_control_handlers._finish_game_locked", new_callable=AsyncMock) as finish:
                ok = await handle_resign("room1", "p-white", ws, is_ai_room=False)

        assert ok is True
        assert st.game["game_over"] is True
        finish.assert_not_called()


@pytest.mark.asyncio
class TestCancelGameV2:
    async def test_cancel_before_first_move_notifies_both(self, ws):
        black_ws = AsyncMock()
        with patch(
            "backend.ws_manager.manager.connections",
            {"room1": {"p-white": ws, "p-black": black_ws}},
        ):
            with Store(_game(), _room()) as st:
                ok = await handle_cancel_game("room1", "p-white", ws, is_ai_room=False)

        assert ok is True
        assert st.game["game_over"] is True
        assert st.game["reason"] == "cancelled"
        assert ws.send_json.call_args.args[0]["message_code"] == "cancel.you"
        assert black_ws.send_json.call_args.args[0]["message_code"] == "cancel.opponent"

    async def test_cancel_after_own_move_is_rejected(self, ws):
        with Store(
            _game(move_history=[{"mover": "белый", "from_pos": 53, "to_pos": 46}]),
            _room(),
        ) as st:
            ok = await handle_cancel_game("room1", "p-white", ws, is_ai_room=False)

        assert ok is True
        assert st.game.get("game_over") is not True
        ws.send_json.assert_called_once()
        assert ws.send_json.call_args.args[0]["message_code"] == "cancel.too_late"

    async def test_cancel_allowed_when_opponent_moved_but_self_has_not(self, ws):
        black_ws = AsyncMock()
        with patch(
            "backend.ws_manager.manager.connections",
            {"room1": {"p-white": ws, "p-black": black_ws}},
        ):
            with Store(
                _game(
                    move_history=[{"mover": "белый", "from_pos": 53, "to_pos": 46}],
                    mover="черный",
                ),
                _room(),
            ) as st:
                ok = await handle_cancel_game("room1", "p-black", black_ws, is_ai_room=False)

        assert ok is True
        assert st.game["game_over"] is True
        assert st.game["reason"] == "cancelled"

    async def test_cancel_after_game_over_is_noop(self, ws):
        with Store(_game(game_over=True), _room()) as st:
            ok = await handle_cancel_game("room1", "p-white", ws, is_ai_room=False)

        assert ok is True
        assert st.game["game_over"] is True
        ws.send_json.assert_not_called()


@pytest.mark.asyncio
class TestRematchV2:
    async def test_both_ready_starts_rematch(self, ws):
        black_ws = AsyncMock()
        with patch(
            "backend.ws_manager.manager.connections",
            {"room1": {"p-white": ws, "p-black": black_ws}},
        ):
            with Store(_game(game_over=True), _room(rematch_ready=["p-white"])) as st:
                with patch("backend.session.rematch._start_rematch", new_callable=AsyncMock) as start:
                    with patch("backend.session.rematch._broadcast_rematch_status", new_callable=AsyncMock):
                        ok = await handle_request_rematch("room1", "p-black", ws, is_ai_room=False)

        assert ok is True
        assert st.room["rematch_ready"] == ["p-white", "p-black"]
        start.assert_called_once()
