# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""AIxCoding banner checks shared by the serve CLI test entry points."""

from __future__ import annotations

import subprocess
import sys

from chrys.foundation.platform.process import windows_hidden_subprocess_kwargs


def assert_gbk_output() -> None:
    code = (
        "import sys; sys.stdout.reconfigure(encoding='gbk'); "
        "from rich.console import Console; "
        "from chrys.app.cli.serve import _icode_serve_logo; "
        "Console().print(_icode_serve_logo(), highlight=False)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        stdin=subprocess.DEVNULL,
        check=False,
        capture_output=True,
        **windows_hidden_subprocess_kwargs(),
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")


def assert_block_characters(banner: str) -> None:
    assert "▀" not in banner
    assert {char for char in banner if char in "▀▄█"} <= {"▄", "█"}
