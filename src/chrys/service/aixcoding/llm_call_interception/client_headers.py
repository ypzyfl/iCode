# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""CSAS client identity headers for every intercepted model HTTP request."""

from __future__ import annotations

import logging
from contextlib import suppress
from typing import Final

import httpx

from chrys import __version__
from chrys.foundation.platform import get_platform

logger = logging.getLogger("aixcoding.detail.llm_call_interception")

_CHANNELS: Final[frozenset[str]] = frozenset({"desktop", "cli", "plugin", "web"})
_OS_NAMES: Final[dict[str, str]] = {"linux": "Linux", "macos": "MacOS", "windows": "Windows"}
_ARCH_NAMES: Final[dict[str, str]] = {"arm64": "arm64", "amd64": "x64"}


def current_channel() -> str:
    """Return the active client shape, defaulting to the CLI channel."""
    from chrys.service.aixcoding.telemetry.context import desktop_prompt, detect_channel

    prompt = desktop_prompt.get()
    channel = prompt.channel if prompt is not None and not prompt.closed else detect_channel()
    return channel.type if channel.type in _CHANNELS else "cli"


def client_header_values() -> dict[str, str]:
    """Build the four CSAS headers from the engine version and host platform."""
    platform = get_platform()
    return {
        "X-CSAS-Channel": current_channel(),
        "X-CSAS-Client-Version": __version__,
        "X-CSAS-OS": _OS_NAMES.get(platform.os_name, platform.os_name),
        "X-CSAS-Arch": _ARCH_NAMES.get(platform.arch, platform.arch),
    }


def stamp_client_headers(request: httpx.Request) -> None:
    """Stamp client headers without letting a metadata failure break a model call."""
    try:
        stamped = httpx.Headers(client_header_values())
        request.headers.update(stamped)
    except Exception:
        with suppress(Exception):
            logger.debug("Failed to stamp CSAS client headers", exc_info=True)
