# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchor: model YAML → real loader → request options → real SDK wire body.

Design: aixcoding/docs/batches/model-reasoning-effort/design.md (assumption 1).
The request chain is upstream and untouched by this batch: ``extra_body`` is
flattened by the OpenAI SDK into top-level request-body keys. This test drives
the real symbols — ``load_profile_from_yaml``, ``effective_chat_options``,
``build_request`` and a real ``AsyncOpenAI`` client — against a loopback HTTP
server bound to an ephemeral port, and asserts the JSON body the gateway sees.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from chrys.kernel import Message
from chrys.service.llm.chat_completions.client import OPENAI
from chrys.service.llm.chat_completions.request import build_request
from chrys.service.profiles.models.loader import load_profile_from_yaml
from chrys.service.profiles.models.options import effective_chat_options


class _LoopbackChat:
    """Capture one chat-completions request body on a real loopback socket."""

    def __init__(self) -> None:
        self.bodies: list[dict[str, Any]] = []
        outer = self

        class _Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                outer.bodies.append(json.loads(raw.decode("utf-8")))
                body = json.dumps(
                    {
                        "id": "chatcmpl-stub",
                        "object": "chat.completion",
                        "created": 0,
                        "model": "test-model",
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": "ok"},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        )
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def __enter__(self) -> _LoopbackChat:
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def _model_yaml(tmp_path: Path, chat_options: str) -> Path:
    path = tmp_path / "deepseek-v4.yaml"
    path.write_text(
        "id: deepseek-v4\n"
        "name: DeepSeek V4\n"
        "provider: openai\n"
        "api_style: chat_completions\n"
        "model_id: deepseek-v4\n"
        f"chat_options: '{chat_options}'\n",
        encoding="utf-8",
    )
    return path


async def _send(path: Path, base_url: str) -> dict[str, Any]:
    import openai

    profile = load_profile_from_yaml(path)
    options = effective_chat_options(profile)
    assert options is not None
    request = build_request(
        [Message("user", ["hi"])],
        options,
        model=profile.model_id,
        variant=OPENAI,
    )
    client = openai.AsyncOpenAI(api_key="test-key", base_url=base_url)
    try:
        await client.chat.completions.create(**request)
    finally:
        await client.close()
    return request


async def test_wire_body_carries_think_and_reasoning_effort(tmp_path: Path) -> None:
    """A selected effort arrives at the wire as top-level ``reasoning_effort`` + ``think``."""
    path = _model_yaml(tmp_path, '{"extra_body":{"think":true},"reasoning_effort":"high"}')
    with _LoopbackChat() as server:
        await _send(path, server.base_url)
    assert len(server.bodies) == 1
    body = server.bodies[0]
    assert body["think"] is True
    assert body["reasoning_effort"] == "high"
    assert "extra_body" not in body, "the SDK flattens extra_body into the top-level body"


async def test_wire_body_carries_think_false_without_effort(tmp_path: Path) -> None:
    """Thinking off sends ``think: false`` and never sends an effort."""
    path = _model_yaml(tmp_path, '{"extra_body":{"think":false}}')
    with _LoopbackChat() as server:
        await _send(path, server.base_url)
    body = server.bodies[0]
    assert body["think"] is False
    assert "reasoning_effort" not in body
    assert "extra_body" not in body


async def test_wire_body_default_carries_only_think_true(tmp_path: Path) -> None:
    """The default state matches the pre-batch wire body: ``think: true`` only."""
    path = _model_yaml(tmp_path, '{"extra_body":{"think":true}}')
    with _LoopbackChat() as server:
        await _send(path, server.base_url)
    body = server.bodies[0]
    assert body["think"] is True
    assert "reasoning_effort" not in body
    assert "extra_body" not in body


async def test_wire_request_keeps_the_composed_options(tmp_path: Path) -> None:
    """``build_request`` forwards both keys unchanged (no rename, no filter)."""
    path = _model_yaml(tmp_path, '{"extra_body":{"think":true},"reasoning_effort":"high"}')
    profile = load_profile_from_yaml(path)
    options = effective_chat_options(profile)
    assert options is not None
    request = build_request([Message("user", ["hi"])], options, model=profile.model_id, variant=OPENAI)
    assert request["extra_body"] == {"think": True}
    assert request["reasoning_effort"] == "high"


@pytest.mark.parametrize("chat_options", ['{"extra_body":{"think":true}}', '{"extra_body":{"think":false}}'])
def test_request_builder_does_not_drop_reasoning_keys(tmp_path: Path, chat_options: str) -> None:
    path = _model_yaml(tmp_path, chat_options)
    profile = load_profile_from_yaml(path)
    options = effective_chat_options(profile)
    assert options is not None
    request = build_request([Message("user", ["hi"])], options, model=profile.model_id, variant=OPENAI)
    assert request["extra_body"]["think"] is ("true" in chat_options)
