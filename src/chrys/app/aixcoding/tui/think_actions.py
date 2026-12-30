# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""``/think`` command actions and the model-indicator reasoning suffix.

The action bodies live here (not as MainScreen methods) so the screen file
keeps only wiring; the host protocol below names exactly the surface these
actions need -- tests drive them with plain ``SimpleNamespace`` duck slices.

Options, suffixes and toasts are Chinese-only constants (ADR-0010). The slash
command description/man constants are the same D2 exception as ``/login``:
``MessageRef``'s strong typing forces the ``msg(key, fallback=中文)`` shell,
registered in the command table via ``.bind()`` (pot/po/oracle obligations
apply, see design).

Design: aixcoding/docs/batches/model-reasoning-effort/design.md
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Literal, Protocol

from textual.content import Content

from chrys.foundation.i18n import msg
from chrys.kernel.aixcoding.diagnostics.logging_support import DETAIL_LEVEL
from chrys.service.aixcoding.models import catalog
from chrys.service.aixcoding.models.reasoning import (
    STATE_DEFAULT,
    STATE_OFF,
    ReasoningSettings,
    ReasoningSpec,
    read_profile_reasoning,
)

if TYPE_CHECKING:
    from chrys.app.tui.screens.main.state import MainScreenServices, MainScreenState

# D2 exception (MessageRef strong typing): registered from the command table.
# Keys carry the aixcoding.* prefix (ADR-0010 rule 2: catalog entries stay
# identifiable as fork-owned), same shape as the /login constants.
DESCRIPTION_THINK = msg(
    "aixcoding.tui.commands.description.think",
    fallback="设置当前模型的思考模式与强度",
)
MAN_THINK_BODY = msg(
    "aixcoding.tui.man.think.body",
    fallback=(
        "查看或设置当前模型的思考模式与强度。\n\n"
        "无参数时列出可选项并标记当前值；带参数时\n"
        "直接设置。档位数不少于两个时可选关闭与\n"
        "各档位（未声明默认档时另有“默认”）；档位\n"
        "数不超过一个时只有关闭与开启。\n\n"
        "设置会立即写入当前模型的配置文件，并重载\n"
        "模型配置，使下一回合生效。\n"
        "非思考模型会提示当前模型不支持思考设置。"
    ),
    multiline=True,
)

#: Internal value for the "on" option of models with at most one level.
_VALUE_ON = "on"

_OPTION_OFF = "关闭"
_OPTION_DEFAULT = "默认"
_OPTION_ON = "开启"

_SUFFIX_OFF = " · 关闭"
_SUFFIX_THINKING = " · 思考"
_SUFFIX_EFFORT = " · {effort}"

_TOOLTIP_OFF = "思考：关闭 — 运行 /think 切换"
_TOOLTIP_ON = "思考：开启 — 运行 /think 切换"
_TOOLTIP_EFFORT = "思考：开启（档位：{effort}） — 运行 /think 切换"

_BUSY_TOAST = "回合运行中，暂时无法切换思考状态"
_NOT_CONFIRMED_TOAST = "模型尚未就绪，请稍后再试"
_UNSUPPORTED_TOAST = "当前模型不支持思考设置"
_USAGE_TOAST = "用法：/think <{choices}>"
_SAVED_TOAST = "已切换思考状态：{label}"
_REWRITE_FAILED_TOAST = "设置思考状态失败：{reason}"

#: Process-local suffix cache: model YAML path -> (mtime_ns, size) + settings.
_CACHE: dict[str, tuple[tuple[int, int], ReasoningSettings | None]] = {}

_detail_log = logging.getLogger("aixcoding.detail.tui")


class ThinkActionHost(Protocol):
    """The MainScreen surface the /think actions need."""

    def notify(
        self,
        message: str,
        *,
        severity: Literal["information", "warning", "error"] = "information",
        markup: bool = True,
    ) -> None: ...

    @property
    def _state(self) -> MainScreenState: ...

    @property
    def _services(self) -> MainScreenServices: ...

    def _refresh_model_indicator(self) -> None: ...

    def _start_manual_reload(self) -> None: ...


def think_options(host: ThinkActionHost) -> list[tuple[str, Content]]:
    """Subcommand rows for /think; empty for non-thinking models."""
    settings = _settings_for(_current_model_profile_id(host))
    if settings is None:
        return []
    current = _current_choice(settings)
    return [
        (
            value,
            Content.assemble(f"{'● ' if value == current else '  '}{label}"),
        )
        for value, label in _option_entries(settings.spec)
    ]


def current_think(host: ThinkActionHost) -> str:
    """The option value matching the model's current reasoning state."""
    settings = _settings_for(_current_model_profile_id(host))
    if settings is None:
        return ""
    return _current_choice(settings)


def set_think(host: ThinkActionHost, arg: str) -> None:
    """Validate the request while idle, rewrite the model YAML, refresh and reload."""
    if _busy(host):
        host.notify(_BUSY_TOAST, severity="warning")
        return
    state = host._state
    if not state.runtime.details_confirmed:
        host.notify(_NOT_CONFIRMED_TOAST, severity="warning")
        return
    profile_id = state.runtime.details.model.profile_id
    settings = _settings_for(profile_id)
    if settings is None:
        host.notify(_UNSUPPORTED_TOAST, severity="warning")
        return
    choice = arg.strip()
    allowed = [value for value, _label in _option_entries(settings.spec)]
    if choice not in allowed:
        # Toasts that interpolate a server-declared level name or an error
        # text are sent with markup=False: Textual parses a plain str as
        # markup, and a level name like "a[b]" would raise MarkupError.
        host.notify(_USAGE_TOAST.format(choices="|".join(allowed)), severity="warning", markup=False)
        return
    target = STATE_DEFAULT if choice == _VALUE_ON else choice
    try:
        catalog.rewrite_profile_reasoning(profile_id, target)
    except Exception as exc:
        # ModelCatalogError names every expected refusal; anything else is a
        # write-phase surprise (an unresolvable write directory, say). In the
        # TUI an exception leaving a command action exits the app, so it is
        # reported here instead — the file is left as the writer left it.
        if not isinstance(exc, catalog.ModelCatalogError):
            _detail_log.log(DETAIL_LEVEL, "改写模型 %s 的思考状态时出现未预期异常。", profile_id, exc_info=True)
        # An exception without a message still names its type.
        host.notify(
            _REWRITE_FAILED_TOAST.format(reason=str(exc) or type(exc).__name__), severity="warning", markup=False
        )
        return
    host._refresh_model_indicator()
    host._start_manual_reload()
    host.notify(_SAVED_TOAST.format(label=_choice_label(choice)), markup=False)


def model_label_suffix(profile_id: str) -> str:
    """Status-bar label suffix: `` · 关闭`` / `` · <档>`` / `` · 思考`` / ``""``."""
    settings = _settings_for(profile_id)
    if settings is None:
        return ""
    if settings.state == STATE_OFF:
        return _SUFFIX_OFF
    effort = settings.effective_effort
    if effort:
        return _SUFFIX_EFFORT.format(effort=effort)
    return _SUFFIX_THINKING


def model_reasoning_tooltip_line(profile_id: str) -> str:
    """Full reasoning line appended to the model tooltip; ``""`` for non-thinking models."""
    settings = _settings_for(profile_id)
    if settings is None:
        return ""
    if settings.state == STATE_OFF:
        return _TOOLTIP_OFF
    effort = settings.effective_effort
    if effort:
        return _TOOLTIP_EFFORT.format(effort=effort)
    return _TOOLTIP_ON


def _busy(host: ThinkActionHost) -> bool:
    state = host._state
    return state.run.agent_running or state.run.agent_loading or host._services.execution_busy()


def _current_model_profile_id(host: ThinkActionHost) -> str:
    """The model profile the screen runs now (same precedence as ``running_model``)."""
    state = host._state
    confirmed = state.runtime.details.model.profile_id if state.runtime.details_confirmed else ""
    return confirmed or host._services.active_model_profile_id


def _settings_for(profile_id: str) -> ReasoningSettings | None:
    """Read the reasoning settings of *profile_id*, cached by file fingerprint."""
    if not profile_id or not catalog.SAFE_PROFILE_ID.match(profile_id):
        return None
    try:
        directory = catalog.catalog_directory()
    except Exception:
        # Degrades to "unsupported" (no suffix, no options); recorded so the
        # cause stays traceable.
        _detail_log.log(
            DETAIL_LEVEL,
            "读取模型 %s 的思考状态失败：模型目录不可用，按无思考声明处理。",
            profile_id,
            exc_info=True,
        )
        return None
    path = directory / f"{profile_id}.yaml"
    try:
        stat = path.stat()
    except OSError:
        _CACHE.pop(str(path), None)
        return None
    fingerprint = (stat.st_mtime_ns, stat.st_size)
    cached = _CACHE.get(str(path))
    if cached is not None and cached[0] == fingerprint:
        return cached[1]
    settings = read_profile_reasoning(profile_id, directory)
    _CACHE[str(path)] = (fingerprint, settings)
    return settings


def _has_named_default(spec: ReasoningSpec) -> bool:
    """Whether the declared default is one of the declared levels."""
    return bool(spec.default_effort) and spec.default_effort in spec.efforts


def _option_entries(spec: ReasoningSpec) -> list[tuple[str, str]]:
    """``(value, label)`` rows: levels at least two expose each level, plus default when unnamed."""
    if len(spec.efforts) >= 2:
        default_rows = [] if _has_named_default(spec) else [(STATE_DEFAULT, _OPTION_DEFAULT)]
        return [
            (STATE_OFF, _OPTION_OFF),
            *default_rows,
            *[(effort, effort) for effort in spec.efforts],
        ]
    return [(STATE_OFF, _OPTION_OFF), (_VALUE_ON, _OPTION_ON)]


def _current_choice(settings: ReasoningSettings) -> str:
    if settings.state == STATE_OFF:
        return STATE_OFF
    if len(settings.spec.efforts) <= 1:
        return _VALUE_ON
    if settings.state in settings.spec.efforts:
        return settings.state
    if _has_named_default(settings.spec):
        return settings.spec.default_effort
    return STATE_DEFAULT


def _choice_label(choice: str) -> str:
    if choice == STATE_OFF:
        return _OPTION_OFF
    if choice == STATE_DEFAULT:
        return _OPTION_DEFAULT
    if choice == _VALUE_ON:
        return _OPTION_ON
    return choice
