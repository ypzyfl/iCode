# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The update confirmation dialog (design §3.3).

A normal release offers three answers — update now, remind on the next
launch, skip this version; a ``forceUpgrade`` release offers update now
only (design Q5).  Both variants are strictly modal (design revision 17):
Escape and backdrop clicks are swallowed, so a button press is the only
exit.  The normal release keeps an explicit cancel path — "remind on the
next launch" — and its body keeps the save-your-work warning.

Text follows the aixcoding TUI house style (``login.py``): plain string
constants, no i18n pipeline.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar

from textual import events, on
from textual.binding import Binding
from textual.containers import VerticalGroup
from textual.widgets import Button, Static

from chrys.app.tui.screens.dialogs.base import BaseDialog
from chrys.app.tui.widgets import DialogButtonRow, DialogButtonSpec
from chrys.service.aixcoding.update.client import AppUpdate

if TYPE_CHECKING:
    from collections.abc import Callable

    from textual.app import ComposeResult

_TITLE = "发现新版本"
_BODY = "更新将关闭当前窗口。\n请确认当前工作是否已保存，如未保存请先保存后再更新。"
_FORCE_BODY = "此版本为强制更新，更新将关闭当前窗口。"
_UPDATE_NOW = "立即更新"
_REMIND_LATER = "下次提醒"
_SKIP_VERSION = "跳过此版本"
_BUTTON_IDS = frozenset({"update-now", "update-later", "update-skip", "update-cancel", "update-retry"})

#: Dialog answers: CONFIRM (update now), LATER (remind on the next launch), SKIP (this version).
CONFIRM = "confirm"
LATER = "later"
SKIP = "skip"
CANCEL = "cancel"
RETRY = "retry"


class UpdateConfirmDialog(BaseDialog[str]):
    """Ask what to do about ``update``; every dismissal delivers one answer."""

    DEFAULT_CSS = """
    UpdateConfirmDialog {
        align: center middle;
    }
    #update-dialog-container {
        width: 64;
        max-width: 90%;
        height: auto;
        border: round $primary;
        border-title-color: $primary;
        border-title-style: bold;
        background: $surface;
        padding: 1 2;
    }
    #update-dialog-body {
        color: $text-secondary;
        margin-bottom: 1;
        width: auto;
    }
    """

    BINDINGS: ClassVar[list] = [
        # Swallow Escape for both variants (ask_user's noop-pattern); the
        # priority binding keeps the key from bubbling to the app.
        Binding("escape", "answer_escape", show=False, priority=True),
        # Button-to-button keyboard switching rides the ConfirmDialog house
        # pattern (confirm.py): left/right move the focus directly — Tab does
        # not reach the buttons reliably in this TUI.
        Binding("left", "switch_focus('left')", show=False),
        Binding("right", "switch_focus('right')", show=False),
    ]

    def __init__(self, update: AppUpdate, on_result: Callable[[str], None]) -> None:
        super().__init__(dismiss_on_backdrop=False)
        self._update = update
        self._on_result = on_result
        self._answered = False

    def compose(self) -> ComposeResult:
        body = _FORCE_BODY if self._update.force_upgrade else _BODY
        with VerticalGroup(id="update-dialog-container") as container:
            container.border_title = f"{_TITLE}: v{self._update.version}"
            yield Static(body, id="update-dialog-body")
            # All buttons rest dark: the primary-variant fill is the *focus*
            # highlight (applied inline on DescendantFocus), so it visibly
            # moves with Tab instead of one button staying accent-filled
            # while another is focused (revision 12, owner feedback).
            buttons = [DialogButtonSpec(_UPDATE_NOW, id="update-now", variant="default")]
            if not self._update.force_upgrade:
                buttons.append(DialogButtonSpec(_REMIND_LATER, id="update-later", variant="default"))
                buttons.append(DialogButtonSpec(_SKIP_VERSION, id="update-skip", variant="default"))
            yield DialogButtonRow(*buttons, id="update-dialog-buttons")

    def _focus_initial_button(self) -> None:
        self.query_one("#update-now", Button).focus()

    def on_mount(self) -> None:
        """Start the keyboard on the primary action (AUTO_FOCUS can lose the
        race when the dialog is pushed while the main screen still mounts)."""
        self._focus_initial_button()

    def _on_descendant_focus(self, event: events.DescendantFocus) -> None:
        """Make the focused button visibly highlighted (design §3.3, revision 12).

        Inline styles are the only channel that wins here: widget-level
        ``DEFAULT_CSS`` loses to the app's ``chrys.tcss`` flat-button rules
        regardless of specificity (verified 2026-11-11), and the app's own
        focus marker for flat buttons is only a 70% label-opacity dim, which
        reads as "Tab does not switch".
        """
        if isinstance(event.widget, Button) and event.widget.id in _BUTTON_IDS:
            # The focused button borrows the whole primary-variant look
            # (theme.py pre-computes fill, border and readable ink for it):
            # the highlight reads as "the 立即更新 style moved here" — the
            # owner's ask — with no bespoke colors to keep in sync.
            variables = self.app.get_css_variables()
            background = variables.get("tui-button-primary-background", "")
            ink = variables.get("tui-button-primary-foreground", "")
            border = variables.get("tui-border-button-primary", background)
            if background:
                event.widget.styles.background = background
                event.widget.styles.border = ("block", border or background)
            if ink:
                event.widget.styles.color = ink

    def _on_descendant_blur(self, event: events.DescendantBlur) -> None:
        """Drop the inline focus override so the CSS defaults take over again."""
        if isinstance(event.widget, Button) and event.widget.id in _BUTTON_IDS:
            event.widget.styles.background = None
            event.widget.styles.border = None
            event.widget.styles.color = None

    def action_switch_focus(self, direction: str = "right") -> None:
        """Move the focus one button left or right, wrapping (ConfirmDialog's house pattern)."""
        buttons = [button for button in self.query(Button) if button.display]
        if not buttons:
            return
        try:
            index = next(i for i, button in enumerate(buttons) if button.has_focus)
        except StopIteration:
            buttons[0].focus()
            return
        step = -1 if direction == "left" else 1
        buttons[(index + step) % len(buttons)].focus()

    def action_answer_escape(self) -> None:
        """Escape is a no-op for both variants (design §3.3, revision 17).

        The priority binding still swallows the key so it cannot bubble to
        the app; an explicit button press is the only way out.
        """

    def _before_dismiss(self, _result: object | None = None) -> None:
        """Deliver the answer exactly once, on every dismissal path (design §3.3).

        ``BaseDialog.dismiss`` funnels every close through here.  With Escape
        and backdrop clicks swallowed only button presses reach it, but a None
        result still counts as "later" as a defensive fallback so the flow
        never waits on a dialog that closed without an answer.
        """
        if self._answered:
            return
        self._answered = True
        answer = _result if isinstance(_result, str) else LATER
        self._on_result(answer)

    @on(Button.Pressed, "#update-now")
    def _confirm(self) -> None:
        self.dismiss_when_topmost(CONFIRM)

    @on(Button.Pressed, "#update-later")
    def _later(self) -> None:
        self.dismiss_when_topmost(LATER)

    @on(Button.Pressed, "#update-skip")
    def _skip(self) -> None:
        self.dismiss_when_topmost(SKIP)


_READY_TITLE = "新版本已就绪"
_READY_BODY = (
    "新版本已下载完成。\n"
    "确认后将退出当前应用并启动安装程序，请在向导中完成安装（可能提示管理员权限或未知发布者），"
    "安装完成后重新打开 AIxCoding。"
)
_READY_CONFIRM = "退出并安装"

_DOWNLOAD_TITLE = "正在下载新版本"
_DOWNLOAD_FAILED_TITLE = "新版本下载失败"
_DOWNLOAD_STARTING_BODY = "正在连接服务器并下载安装包…"
_DOWNLOAD_UNPACKING_BODY = "下载完成，正在校验并解压安装包…"
_DOWNLOAD_CANCEL = "取消"
_DOWNLOAD_RETRY = "重试"
_DOWNLOAD_LATER = "稍后再说"
_MIB = 1024 * 1024


def _format_progress(downloaded: int, total: int | None) -> str:
    """Human-readable download progress line in MiB."""
    done_mb = downloaded / _MIB
    if total is not None and total > 0:
        percent = min(100, int(downloaded * 100 / total))
        total_mb = total / _MIB
        return f"正在下载安装包… {percent}%（{done_mb:.1f} MB / {total_mb:.1f} MB）"
    return f"正在下载安装包… 已下载 {done_mb:.1f} MB"


class UpdateDownloadDialog(UpdateConfirmDialog):
    """Live download progress dialog with cancel and in-place retry on failure."""

    def __init__(
        self,
        update: AppUpdate,
        on_result: Callable[[str], None],
        *,
        on_cancel: Callable[[], None],
        on_retry: Callable[[], None],
    ) -> None:
        super().__init__(replace(update, force_upgrade=True), on_result)
        self._on_cancel = on_cancel
        self._on_retry = on_retry

    def compose(self) -> ComposeResult:
        with VerticalGroup(id="update-dialog-container") as container:
            container.border_title = f"{_DOWNLOAD_TITLE}: v{self._update.version}"
            yield Static(_DOWNLOAD_STARTING_BODY, id="update-dialog-body")
            yield DialogButtonRow(
                DialogButtonSpec(_DOWNLOAD_RETRY, id="update-retry", variant="default"),
                DialogButtonSpec(_DOWNLOAD_CANCEL, id="update-cancel", variant="default"),
                DialogButtonSpec(_DOWNLOAD_LATER, id="update-later", variant="default"),
                id="update-dialog-buttons",
            )

    def _focus_initial_button(self) -> None:
        self.set_downloading()

    def set_downloading(self) -> None:
        """Switch to the active-download state (progress text + cancel button)."""
        self.query_one(
            "#update-dialog-container", VerticalGroup
        ).border_title = f"{_DOWNLOAD_TITLE}: v{self._update.version}"
        self.query_one("#update-dialog-body", Static).update(_DOWNLOAD_STARTING_BODY)
        retry_btn = self.query_one("#update-retry", Button)
        cancel_btn = self.query_one("#update-cancel", Button)
        later_btn = self.query_one("#update-later", Button)
        retry_btn.display = False
        later_btn.display = False
        cancel_btn.display = True
        cancel_btn.focus()

    def update_progress(self, downloaded: int, total: int | None) -> None:
        """Refresh the progress line while streaming bytes."""
        self.query_one("#update-dialog-body", Static).update(_format_progress(downloaded, total))

    def set_unpacking(self) -> None:
        """Show the post-download validation and unpack stage."""
        self.query_one("#update-dialog-body", Static).update(_DOWNLOAD_UNPACKING_BODY)

    def show_error(self, reason: str) -> None:
        """Show the failure reason with Retry and Later buttons."""
        detail = f"（{reason}）" if reason else ""
        self.query_one(
            "#update-dialog-container", VerticalGroup
        ).border_title = f"{_DOWNLOAD_FAILED_TITLE}: v{self._update.version}"
        self.query_one("#update-dialog-body", Static).update(
            f"新版本下载失败{detail}。\n请点击「{_DOWNLOAD_RETRY}」重新下载，或选择「{_DOWNLOAD_LATER}」。"
        )
        retry_btn = self.query_one("#update-retry", Button)
        cancel_btn = self.query_one("#update-cancel", Button)
        later_btn = self.query_one("#update-later", Button)
        cancel_btn.display = False
        retry_btn.display = True
        later_btn.display = True
        retry_btn.focus()

    def close_ready(self) -> None:
        """Close the dialog after the package is downloaded and unpacked."""
        self.dismiss_when_topmost(CONFIRM)

    @on(Button.Pressed, "#update-cancel")
    def _cancel(self) -> None:
        self._on_cancel()
        self.dismiss_when_topmost(CANCEL)

    @on(Button.Pressed, "#update-retry")
    def _retry(self) -> None:
        self.set_downloading()
        self._on_retry()


class UpdateReadyDialog(UpdateConfirmDialog):
    """The package-is-ready dialog: confirm only (design revision 21).

    After the download completes the flow asks exactly one question -- quit
    now and install? -- and the answer is a single button, reusing the
    force-upgrade single-button rendering (the update dataclass is pinned to
    ``force_upgrade``) with the same strict modal, Esc swallow and inline
    focus highlight as the confirm dialog.  There is no cancel: the owner's
    ruling ("这里只有确认") -- the TUI exits the moment the button is pressed.
    """

    def __init__(self, update: AppUpdate, on_result: Callable[[str], None]) -> None:
        super().__init__(replace(update, force_upgrade=True), on_result)

    def compose(self) -> ComposeResult:
        with VerticalGroup(id="update-dialog-container") as container:
            container.border_title = f"{_READY_TITLE}: v{self._update.version}"
            yield Static(_READY_BODY, id="update-dialog-body")
            yield DialogButtonRow(
                DialogButtonSpec(_READY_CONFIRM, id="update-now", variant="default"),
                id="update-dialog-buttons",
            )
