# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""CSAS client identity headers for every intercepted model HTTP request."""

from __future__ import annotations

import importlib
import logging
import platform as stdlib_platform
from contextlib import suppress
from typing import Final

import httpx

from chrys import __version__

logger = logging.getLogger("aixcoding.detail.llm_call_interception")

_CHANNELS: Final[frozenset[str]] = frozenset({"desktop", "cli", "plugin", "web"})
_OS_NAMES: Final[dict[str, str]] = {"linux": "Linux", "darwin": "MacOS", "windows": "Windows"}
_ARCH_NAMES: Final[dict[str, str]] = {"x86_64": "x64", "amd64": "x64", "arm64": "arm64", "aarch64": "arm64"}


def _platform_info() -> tuple[str, str]:
    """Return the host (system, machine) in the lowercase form used for CSAS mapping."""
    return stdlib_platform.system().lower(), stdlib_platform.machine().lower()


def current_channel() -> str:
    """Return the active client shape, defaulting to the CLI channel.

    The telemetry context (which owns the desktop channel state) ships on a
    separate branch and may be absent from this tree; without it every
    intercepted request is stamped as the CLI channel. A context that exists
    but drifted from the surface assumed here degrades the same way, so only
    the channel header falls back instead of dropping all four headers.
    """
    # Any failure inside the context probe (missing module, drifted shape)
    # degrades to the CLI channel; metadata must never fail a model call.
    with suppress(Exception):
        context = importlib.import_module("chrys.service.aixcoding.telemetry.context")
        prompt = context.desktop_prompt.get()
        channel = prompt.channel if prompt is not None and not prompt.closed else context.detect_channel()
        if channel.type in _CHANNELS:
            return channel.type
    return "cli"


def client_header_values() -> dict[str, str]:
    """Build the four CSAS headers from the engine version and host platform."""
    system, machine = _platform_info()
    return {
        "X-CSAS-Channel": current_channel(),
        "X-CSAS-Client-Version": __version__,
        "X-CSAS-OS": _OS_NAMES.get(system, system),
        "X-CSAS-Arch": _ARCH_NAMES.get(machine, machine),
    }


def stamp_client_headers(request: httpx.Request) -> None:
    """Stamp client headers without letting a metadata failure break a model call."""
    try:
        stamped = httpx.Headers(client_header_values())
        request.headers.update(stamped)
    except Exception:
        with suppress(Exception):
            logger.debug("Failed to stamp CSAS client headers", exc_info=True)
