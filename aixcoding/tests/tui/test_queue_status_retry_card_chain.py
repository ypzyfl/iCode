# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The queue-status to retry-card handover, anchored at two depths (F5, expedited 2026-12-03).

A queue frame arriving while a retry card is up must retire *only* that card
and put the queue note in its place. Two layers, per the owner's expedited
package request (the full-chain ``ChrysApp`` layer is descoped this round,
tracked in plan.md):

* ``ChatPanel.drop_retry_note`` alone — the removal verdict and its scope;
* the real ``BackendEventHandler.on_queue_status`` — a real queue frame drops
  before show, while a retryable refusal only clears the stale queue banner;
  terminal and unknown refusals retire the card too.

Self-built doubles only (ADR-0001): no ``tests/support`` reuse.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from textual.app import App

from chrys.app.tui.widgets.chat.messages import ErrorMessage, InterruptedMessage, RetryMessage
from chrys.app.tui.widgets.chat.panel import ChatPanel

# --- layer 1: ChatPanel.drop_retry_note ---------------------------------------------------------


async def test_panel_drops_only_a_trailing_retry_card() -> None:
    """The real removal verdict: retry card yields; error/interrupted cards and no-card stay."""
    app = App()
    async with app.run_test(size=(80, 24)) as pilot:
        panel = ChatPanel()
        await app.mount(panel)
        await pilot.pause()

        retry = RetryMessage("模型重试中", 1, 3, 5)
        await panel.mount(retry)
        await pilot.pause()
        assert await panel.drop_retry_note() is True
        assert retry not in panel.children

        error = ErrorMessage("boom")
        await panel.mount(error)
        await pilot.pause()
        assert await panel.drop_retry_note() is False
        assert error in panel.children

        interrupted = InterruptedMessage("已中断", "user")
        await panel.mount(interrupted)
        await pilot.pause()
        assert await panel.drop_retry_note() is False
        assert interrupted in panel.children

        await error.remove()
        await interrupted.remove()
        await pilot.pause()
        assert await panel.drop_retry_note() is False


# --- layer 2: the real handler's ordering -------------------------------------------------------


async def _order_recording_handler() -> tuple[Any, list[Any]]:
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler

    calls: list[Any] = []

    class _Presenter:
        def chat_session_id(self) -> str:
            return "s1"

        async def drop_retry_note(self) -> None:
            calls.append("drop")

        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            calls.append(("show", position, queue_size))

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]
    handler._state = SimpleNamespace(run=SimpleNamespace(agent_running=True))  # type: ignore[attr-defined]
    handler._predates_active_run = lambda event: False  # type: ignore[method-assign]
    return handler, calls


async def test_handler_drops_the_card_before_showing_the_queue() -> None:
    """A queued frame retires the card first, then the note takes over."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    handler, calls = await _order_recording_handler()
    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=2, queue_size=5))
    assert calls == ["drop", ("show", 2, 5)]


async def test_retryable_refusal_clears_banner_then_real_queue_frame_retires_card() -> None:
    """A refusal keeps the card while clearing stale queue UI; a later queue frame still drops before show."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    handler, calls = await _order_recording_handler()
    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=-1, rejected="QUEUE_FULL"))
    assert calls == [("show", -1, 0)]

    calls.clear()
    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=2, queue_size=5))
    assert calls == ["drop", ("show", 2, 5)]


async def test_release_frame_also_retires_the_retry_card() -> None:
    """The release reaches the same handover even though there is no queue to show."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    handler, calls = await _order_recording_handler()
    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=-1))
    assert calls == ["drop", ("show", -1, 0)]


# --- layer 2: refusal verdicts (PR #162 F1) -----------------------------------------------------


async def test_unknown_refusal_retires_the_card_instead_of_keeping_it() -> None:
    """An errCode the mapping table does not know falls through to the usual drop.

    The refusal event carries no numeric status, so an unknown code must not read
    as retryable: the classifier ends that turn (an unknown 408 stays final, owner
    ruling 2026-12-02) and a kept banner would hang with no later frame to clear it.
    """
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    handler, calls = await _order_recording_handler()
    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=-1, rejected="FUTURE_QUEUE_CODE"))
    assert calls == ["drop", ("show", -1, 0)]


async def test_queue_full_refusal_clears_the_banner_but_keeps_the_card() -> None:
    """Legacy QUEUE_FULL clears the stale banner and cancel button, but keeps the card."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    handler, calls = await _order_recording_handler()
    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=-1, rejected="QUEUE_FULL"))
    assert calls == [("show", -1, 0)]


async def test_legacy_queue_timeout_refusal_keeps_the_terminal_handover() -> None:
    """Without a unified code, terminal QUEUE_TIMEOUT still drops the card and clears the banner."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    handler, calls = await _order_recording_handler()
    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=-1, rejected="QUEUE_TIMEOUT"))
    assert calls == ["drop", ("show", -1, 0)]
