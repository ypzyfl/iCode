# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The AIxCoding auto-update flow: confirm dialog, exit-update-relaunch runner.

``flow`` wires the whole startup path (gate → D2 failure gates → fresh
check on every start → confirm dialog → download the manifest package →
ready dialog → wrapper); ``dialog`` is the confirmation modal pair (the
3-button confirm dialog and the confirm-only ready dialog); ``runner`` is
the detached exit-install-relaunch wrapper installing from the local
package (design revision 21: the mirror-script ``commands`` module is
retired — the manifest's ``artifact.url`` is the single install path).

Design: aixcoding/docs/batches/auto-update/design.md
"""

from chrys.app.aixcoding.update.flow import start_internal_update_flow

__all__ = ["start_internal_update_flow"]
