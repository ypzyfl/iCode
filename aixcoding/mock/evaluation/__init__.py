# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""AIxCoding user-evaluation mock server (local debug tool, never shipped).

Stands in for the intranet endpoint behind ``82.187.34.98`` (PROD) /
``81.89.182.150`` (DEV) that receives the TUI's user evaluation, so the popup
and its submit path can be exercised locally.

Public API lives in :mod:`aixcoding.mock.evaluation.server`:
:func:`~aixcoding.mock.evaluation.server.create_server` (tests, standalone
form) and ``python aixcoding/mock/evaluation/server.py`` (CLI). The usual
form is embedded: the ``model_catalog`` mock mounts this route on ``:7777``
next to the login mock, so ``AIXCODING_ENVIRONMENT=local`` needs no extra
configuration.

Layout::

    aixcoding/mock/evaluation/
        __init__.py      # this file
        server.py        # HTTP server and the three modes
        README.md        # endpoint, modes, usage

Wire-contract tests live in ``aixcoding/tests/mock/test_evaluation_server.py``.
"""
