"""Интеграционные тесты AI-старта, отключений, grace-удаления и join."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.session import _handle_disconnect
from backend.session.ai import _start_ai_game
from backend.ws_manager import handle_player2_join, _delete_room_after_grace, manager
from tests.server.disconnect_helpers import game_state as _game, patch_disconnect_io, pvp_room as _pvp_room


@pytest.fixture
def ws():
    mock = AsyncMock()
    mock.send_json = AsyncMock()
    return mock


class PvpState:
    """Хранилище состояния + контекст моков Redis для async-тестов."""

    def __init__(self, ws):
        self.game = _game()
        self.room = _pvp_room()
        self.ws = ws

    def __enter__(self):
        async def get_game_side_effect(rid):
            return self.game if rid == "room1" else None

        async def get_room_side_effect(rid):
            return self.room if rid == "room1" else None

        async def set_game_side_effect(rid, g):
            self.game = dict(g)

        async def set_room_side_effect(rid, r):
            self.room = dict(r)

        manager.connections["room1"] = {
            "p-white": self.ws,
            "p-black": AsyncMock(send_json=AsyncMock()),
        }
        patch_specs = [
            ("backend.session.messages", ("get_game", "get_room")),
            ("backend.ws_control_handlers", ("get_game", "get_room", "set_game", "set_room")),
            ("backend.game_finish", ("get_game", "get_room", "set_game", "set_room")),
        ]
        side_effects = {
            "get_game": get_game_side_effect,
            "get_room": get_room_side_effect,
            "set_game": set_game_side_effect,
            "set_room": set_room_side_effect,
        }
        self._patches = [
            patch("backend.game_archive._archive_finished_game_locked", AsyncMock()),
        ]
        for mod, attrs in patch_specs:
            for attr in attrs:
                self._patches.append(
                    patch(f"{mod}.{attr}", side_effect=side_effects[attr])
                )
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *args):
        for p in self._patches:
            p.stop()
        manager.connections.pop("room1", None)


@pytest.fixture
def pvp_state(ws):
    return PvpState(ws)


@pytest.mark.asyncio
class TestAiGameStart:
    async def test_human_black_triggers_ai_opening(self, ws):
        room = {
            "room_id": "ai-room",
            "type": "ai",
            "players": {"human": "черный"},
            "time_control": None,
        }
        game_after_init = _game()

        with patch(
            "backend.session.ai.get_game",
            new_callable=AsyncMock,
            side_effect=[None, game_after_init],
        ):
            with patch("backend.session.ai.init_game", new_callable=AsyncMock):
                with patch("backend.session.ai.set_room", new_callable=AsyncMock):
                    with patch(
                        "backend.session.ai.build_game_started_response",
                        return_value={"status": "game_started"},
                    ):
                        with patch(
                            "backend.session.ai.manager.send_to_player",
                            new_callable=AsyncMock,
                        ):
                            with patch(
                                "backend.session.ai.handle_ai_move",
                                new_callable=AsyncMock,
                            ) as ai_move:
                                await _start_ai_game("ai-room", ws, room, "черный")

        ai_move.assert_called_once()


@pytest.mark.asyncio
class TestHandleDisconnectRematch:
    async def test_disconnect_cancels_rematch_and_notifies(self, ws):
        room = _pvp_room(rematch_ready=["p-white", "p-black"])
        game = _game(game_over=True)
        opponent_ws = AsyncMock()

        async with patch_disconnect_io(
            room_id="room1",
            room=room,
            game=game,
            connections={"room1": {"p-black": opponent_ws}},
            opponent_ws=opponent_ws,
        ) as mocks:
            await _handle_disconnect("room1", ws, is_ai_room=False)

        assert room["rematch_ready"] == []
        mocks["set_room"].assert_called_once()
        mocks["mgr"].send_to_player.assert_called_once()
        payload = mocks["mgr"].send_to_player.call_args.args[1]
        assert payload["status"] == "rematch_cancelled"
        mocks["delete_game"].assert_not_called()
        mocks["delete_room"].assert_not_called()

    async def test_disconnect_after_game_over_deletes_redis_when_room_empty(self, ws):
        async with patch_disconnect_io(
            room_id="room1",
            room=_pvp_room(),
            game=_game(game_over=True),
            connections={},
        ) as mocks:
            await _handle_disconnect("room1", ws, is_ai_room=False)

        mocks["delete_game"].assert_called_once_with("room1")
        mocks["delete_room"].assert_called_once_with("room1")


@pytest.mark.asyncio
class TestGraceRoomDeletion:
    async def test_deletes_empty_waiting_room_after_grace(self):
        room = {"room_id": "g1", "game_started": False, "type": "public"}

        with patch("backend.ws_manager.asyncio.sleep", new_callable=AsyncMock):
            with patch("backend.ws_manager.get_room", new_callable=AsyncMock, return_value=room):
                with patch("backend.ws_manager.get_game", new_callable=AsyncMock, return_value=None):
                    with patch("backend.ws_manager.delete_game", new_callable=AsyncMock) as dg:
                        with patch("backend.ws_manager.delete_room", new_callable=AsyncMock) as dr:
                            manager.connections.pop("g1", None)
                            await _delete_room_after_grace("g1", 0.01)

        dg.assert_called_once()
        dr.assert_called_once()

    async def test_skips_deletion_if_someone_reconnected(self):
        manager.connections["g2"] = {"c": AsyncMock()}

        with patch("backend.ws_manager.asyncio.sleep", new_callable=AsyncMock):
            with patch("backend.ws_manager.delete_game", new_callable=AsyncMock) as dg:
                with patch("backend.ws_manager.get_game", new_callable=AsyncMock, return_value=None):
                    await _delete_room_after_grace("g2", 0.01)

        dg.assert_not_called()
        manager.connections.pop("g2", None)

    async def test_deletes_finished_game_after_grace_when_no_connections(self):
        room = {"room_id": "g3", "game_started": True, "type": "public"}
        game = {"game_over": True, "winner_color": "белый"}

        with patch("backend.ws_manager.asyncio.sleep", new_callable=AsyncMock):
            with patch("backend.ws_manager.get_room", new_callable=AsyncMock, return_value=room):
                with patch("backend.ws_manager.get_game", new_callable=AsyncMock, return_value=game):
                    with patch("backend.ws_manager.delete_game", new_callable=AsyncMock) as dg:
                        with patch("backend.ws_manager.delete_room", new_callable=AsyncMock) as dr:
                            manager.connections.pop("g3", None)
                            await _delete_room_after_grace("g3", 0.01)

        dg.assert_called_once()
        dr.assert_called_once()

    async def test_skips_grace_deletion_for_active_game(self):
        room = {"room_id": "g4", "game_started": True, "type": "public"}
        game = {"game_over": False, "mover": "белый"}

        with patch("backend.ws_manager.asyncio.sleep", new_callable=AsyncMock):
            with patch("backend.ws_manager.get_room", new_callable=AsyncMock, return_value=room):
                with patch("backend.ws_manager.get_game", new_callable=AsyncMock, return_value=game):
                    with patch("backend.ws_manager.delete_game", new_callable=AsyncMock) as dg:
                        manager.connections.pop("g4", None)
                        await _delete_room_after_grace("g4", 0.01)

        dg.assert_not_called()


@pytest.mark.asyncio
class TestHandlePlayer2Join:
    async def test_starts_game_for_both_players(self):
        room = {
            "room_id": "j1",
            "type": "public",
            "game_started": False,
            "players": {"a": "белый", "b": "черный"},
            "time_control": 60,
        }
        game = _game()
        ws_a = AsyncMock()
        ws_b = AsyncMock()

        with patch("backend.ws_manager.init_game", new_callable=AsyncMock):
            with patch("backend.player_identity.refresh_pvp_ratings_for_room", new_callable=AsyncMock):
                with patch("backend.ws_manager.remove_waiting_public_room", new_callable=AsyncMock):
                    with patch("backend.ws_manager.get_game", new_callable=AsyncMock, return_value=game):
                        with patch("backend.ws_manager.set_room", new_callable=AsyncMock):
                            with patch("backend.ws_manager.manager") as mgr:
                                mgr.get_ws = MagicMock(side_effect=lambda rid, cid: ws_a if cid == "a" else ws_b)
                                mgr.send_join_state = AsyncMock()
                                with patch("backend.ws_manager.game_timers", {}):
                                    with patch("backend.ws_manager.asyncio.create_task") as create_task:
                                        def close_coro(coro):
                                            coro.close()
                                            return MagicMock(done=MagicMock(return_value=False))

                                        create_task.side_effect = close_coro
                                        await handle_player2_join("j1", room)

        assert room["game_started"] is True
        assert mgr.send_join_state.call_count == 2
        create_task.assert_called_once()
