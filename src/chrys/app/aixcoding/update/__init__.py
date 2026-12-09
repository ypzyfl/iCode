# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The AIxCoding auto-update flow: check, confirm, download, launch the installer.

``flow`` wires the whole startup path (gate → a fresh check on every start →
confirm dialog → download the manifest's zip → unpack the installer → ready
dialog → wrapper); ``dialog`` is the confirmation modal pair (the 3-button
confirm dialog and the confirm-only ready dialog); ``runner`` is the detached
wrapper that waits for this process to exit, starts the native installer and
exits (design revisions 33/34: no extraction, no in-package ``install``
subprocess, no relaunch — the OS installer owns the rest).

Design: aixcoding/docs/batches/auto-update/design.md
"""

from chrys.app.aixcoding.update.flow import start_internal_update_flow

__all__ = ["start_internal_update_flow"]
