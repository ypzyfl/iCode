# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Local mock server for the AIxCoding user-evaluation endpoint.

Simulates ``POST /csas/web/evaluation/add`` on the intranet host the login
service lives on. The request carries the login token in a ``token`` header;
the answer follows the envelope of the requirements document:

* ``ok`` (default) -- HTTP 200 with
  ``{"success": true, "message": "success", "code": 200, "timestamp": ...,
  "result": {"submitted": true}, "e": null}``;
* ``unauthorized`` -- HTTP 401 for every request (login no longer valid);
* ``fail`` -- HTTP 500 with ``success: false`` (service unavailable).

A token the mounted login mock did not issue is refused with HTTP 401 in
every mode (without a mounted login state any non-empty token is accepted, so
the standalone form can be driven with a bare ``curl``).

Usually embedded: ``python -m aixcoding.mock`` mounts this route on ``:7777``
inside the ``model_catalog`` server (next to the login mock), which is where
``AIXCODING_ENVIRONMENT=local`` points the product. Standalone::

    uv run python aixcoding/mock/evaluation/server.py --port 7779 --mode fail

Point iCode at it with ``AIXCODING_ENVIRONMENT=local``; to reach the
standalone form, override the origin with ``AIXCODING_AUTH_SERVER_URL`` (which
also moves the login endpoints, so the embedded form is the convenient one).
"""

from __future__ import annotations

import argparse
import json
import logging
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from aixcoding.mock.auth.server import MockAuthState

_LOGGER = logging.getLogger("chrys.mock_evaluation")

EVALUATION_ROUTE = "/csas/web/evaluation/add"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 7779
MODES = ("ok", "unauthorized", "fail")

# Loopback only, per the aixcoding/mock/ conventions (aixcoding/mock/README.md);
# ``create_server`` rejects any other host at startup.
_LOOPBACK_HOSTS = ("127.0.0.1", "::1")


@dataclass
class MockEvaluationConfig:
    """Knobs a mock instance honours."""

    mode: str = "ok"  # ok | unauthorized | fail

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"unknown evaluation mock mode {self.mode!r}; expected one of {MODES}")


def _now_ms() -> int:
    """Return the current wall clock in milliseconds, like ``Date.now()``."""
    return int(time.time() * 1000)


def _ok() -> dict[str, Any]:
    """The requirements document's success envelope."""
    return {
        "success": True,
        "message": "success",
        "code": 200,
        "timestamp": _now_ms(),
        "result": {"submitted": True},
        "e": None,
    }


def _not_found() -> dict[str, Any]:
    return {"success": False, "message": "Mock service not found."}


def _server_error() -> dict[str, Any]:
    return {"success": False, "message": "Mock evaluation failure.", "code": 500}


def _read_json_body(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    """Decode a JSON request body, tolerating an empty or malformed one."""
    length = int(handler.headers.get("Content-Length") or 0)
    if length <= 0:
        return {}
    raw = handler.rfile.read(length)
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError, json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def build_handler_class(
    config: MockEvaluationConfig,
    auth_state: MockAuthState | None = None,
) -> type[BaseHTTPRequestHandler]:
    """Return a request handler class bound to ``config`` (and the login mock's tokens)."""

    class MockEvaluationHandler(BaseHTTPRequestHandler):
        """Answers the evaluation route; every other path is a 404."""

        server_version = "ChrysMockEvaluation/1.0"

        def _reply(self, status: int, payload: dict[str, Any]) -> None:
            # Named unlike the parents' ``_send_json`` on purpose: the catalog
            # mock's combined handler arbitrates that name between its two
            # existing parents, and this one must stay out of that dispatch.
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8") + b"\n"
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _token_known(self, token: str) -> bool:
            if auth_state is None:
                return bool(token)
            return auth_state.token_owner(token) is not None

        def do_POST(self) -> None:
            """Serve the evaluation route; everything else 404s."""
            if urlsplit(self.path).path != EVALUATION_ROUTE:
                self._reply(404, _not_found())
                return
            token = self.headers.get("token") or ""
            body = _read_json_body(self)
            if config.mode == "unauthorized" or not self._token_known(token):
                _LOGGER.info("evaluation refused (mode=%s, token known=%s)", config.mode, bool(token))
                self._reply(401, {"success": False, "message": "unauthorized", "code": 401})
                return
            if config.mode == "fail":
                _LOGGER.info("evaluation failed on request (mode=fail)")
                self._reply(500, _server_error())
                return
            _LOGGER.info(
                "evaluation accepted: satisfaction=%s efficiency=%s engagement=%s",
                body.get("satisfactionScore"),
                body.get("efficiencyScore"),
                body.get("hvEngagement"),
            )
            self._reply(200, _ok())

        def log_message(self, format: str, *args: Any) -> None:
            """Route the stdlib access log through ``logging``."""
            _LOGGER.info("%s %s", self.address_string(), format % args)

    return MockEvaluationHandler


def create_server(
    *,
    config: MockEvaluationConfig | None = None,
    auth_state: MockAuthState | None = None,
    host: str = DEFAULT_HOST,
    port: int = 0,
) -> ThreadingHTTPServer:
    """Build a stopped mock server (loopback only) ready for ``serve_forever()``."""
    if host not in _LOOPBACK_HOSTS:
        raise ValueError("The evaluation mock server may bind only to a loopback address.")
    server = ThreadingHTTPServer((host, port), build_handler_class(config or MockEvaluationConfig(), auth_state))
    server.daemon_threads = True
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mock_evaluation_server",
        description="Loopback mock of the AIxCoding user-evaluation endpoint.",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"bind address (default {DEFAULT_HOST})")
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT, help=f"bind port (default {DEFAULT_PORT}); 0 picks a free port"
    )
    parser.add_argument("--mode", choices=MODES, default="ok", help="answer mode (default ok)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    try:
        server = create_server(config=MockEvaluationConfig(mode=args.mode), host=args.host, port=args.port)
    except (OSError, ValueError) as exc:
        _LOGGER.error("mock failed to start: %s", exc)
        return 1
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
    _LOGGER.info("serving  POST http://%s:%s%s", args.host, server.server_address[1], EVALUATION_ROUTE)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
