# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

# (contract test — asserts are pytest idiom; urllib opens only the loopback mock under test)
"""Wire-contract tests for the user-evaluation mock (aixcoding/mock/evaluation).

They anchor the mock's reproduction of the endpoint contract in the
requirements document (DIRECTORY.md §6 "every mock must have contract tests"):

* a known token gets HTTP 200 with the success envelope
  (``success: true``, ``code: 200``, ``result: {"submitted": true}``);
* an unknown token gets HTTP 401 in every mode;
* the ``unauthorized`` and ``fail`` modes answer 401 and 500.

The embedded form is covered too: the ``model_catalog`` mock mounts the route
next to the login mock on one port and validates tokens against that login
state. The mock imports nothing from the product; neither do these tests
(stdlib urllib, direct connection, no system proxy).
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import ThreadingHTTPServer

import pytest
from aixcoding.mock.auth.server import MockAuthConfig
from aixcoding.mock.evaluation.server import (
    EVALUATION_ROUTE,
    MODES,
    MockEvaluationConfig,
    create_server,
)
from aixcoding.mock.model_catalog.server import start as start_catalog

_BODY = {"satisfactionScore": 9, "channel": "cli"}
_HEADERS = {"Content-Type": "application/json", "token": "any-token"}


@pytest.fixture
def standalone() -> Iterator[str]:
    """A running evaluation mock (``ok`` mode, no login state) on an ephemeral port."""
    server = create_server(config=MockEvaluationConfig(), port=0)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def _post(base_url: str, path: str, body: dict[str, object], headers: dict[str, str]) -> tuple[int, object]:
    """POST JSON straight to the mock, bypassing any system proxy."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(
        base_url + path, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with opener.open(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_accepts_any_token_without_login_state(standalone: str) -> None:
    status, payload = _post(standalone, EVALUATION_ROUTE, _BODY, _HEADERS)
    assert status == 200
    assert payload["success"] is True
    assert payload["message"] == "success"
    assert payload["code"] == 200
    assert payload["result"] == {"submitted": True}
    assert payload["e"] is None
    assert isinstance(payload["timestamp"], int)


def test_rejects_missing_token_with_401(standalone: str) -> None:
    status, _payload = _post(standalone, EVALUATION_ROUTE, _BODY, {"Content-Type": "application/json"})
    assert status == 401


@pytest.mark.parametrize("mode", ["unauthorized", "fail"])
def test_failure_modes(mode: str) -> None:
    server = create_server(config=MockEvaluationConfig(mode=mode), port=0)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        base_url = f"http://127.0.0.1:{server.server_address[1]}"
        status, payload = _post(base_url, EVALUATION_ROUTE, _BODY, _HEADERS)
    finally:
        server.shutdown()
        server.server_close()
    if mode == "unauthorized":
        assert (status, payload["success"]) == (401, False)
    else:
        assert (status, payload["success"], payload["code"]) == (500, False, 500)


def test_unknown_route_is_404(standalone: str) -> None:
    status, payload = _post(standalone, "/csas/web/other", _BODY, _HEADERS)
    assert status == 404
    assert payload["success"] is False


def test_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError):
        MockEvaluationConfig(mode="explode")
    assert MODES == ("ok", "unauthorized", "fail")


def test_refuses_non_loopback_host() -> None:
    with pytest.raises(ValueError):
        create_server(host="0.0.0.0", port=0)


def test_embedded_form_validates_tokens_against_the_login_mock() -> None:
    """The :7777 combination: log in through the mounted auth mock, then submit."""
    running = start_catalog(port=0, auth=MockAuthConfig(mode="auto"))
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def post(path: str, body: dict[str, object], headers: dict[str, str]) -> tuple[int, object]:
            request = urllib.request.Request(
                running.origin + path, data=json.dumps(body).encode(), headers=headers, method="POST"
            )
            try:
                with opener.open(request) as response:
                    return response.status, json.loads(response.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        json_headers = {"Content-Type": "application/json"}
        _status, code = post("/api/v1/auth/device/code", {"client_id": 78}, json_headers)
        token = ""
        for _ in range(4):
            _status, polled = post(
                "/api/v1/auth/device/token",
                {
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    "device_code": code["result"]["device_code"],
                },
                json_headers,
            )
            token = token or polled["result"]["token"] or ""
        assert token

        status, payload = post(EVALUATION_ROUTE, _BODY, {"Content-Type": "application/json", "token": token})
        assert (status, payload["success"]) == (200, True)
        status, _payload = post(EVALUATION_ROUTE, _BODY, {"Content-Type": "application/json", "token": "forged"})
        assert status == 401
    finally:
        running.close()


def test_embedded_mode_can_be_switched() -> None:
    running = start_catalog(port=0, auth=MockAuthConfig(mode="auto"), evaluation=MockEvaluationConfig(mode="fail"))
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        request = urllib.request.Request(
            running.origin + EVALUATION_ROUTE,
            data=json.dumps(_BODY).encode(),
            headers=_HEADERS | {"token": "mock-token-x"},
            method="POST",
        )
        # A token the login mock never issued is refused before the mode applies.
        try:
            with opener.open(request) as response:
                status = response.status
        except urllib.error.HTTPError as error:
            status = error.code
        assert status == 401
    finally:
        running.close()


def test_create_server_returns_a_threading_server() -> None:
    server = create_server(port=0)
    try:
        assert isinstance(server, ThreadingHTTPServer)
    finally:
        server.server_close()
