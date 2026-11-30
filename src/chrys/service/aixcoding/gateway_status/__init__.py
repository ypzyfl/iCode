# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Client-side adaptation of the gateway's unified status codes (spec: llm-telemetry-status).

The C-side LLM gateway reports every failed request with one unified numeric
status plus a string errCode, both on the wire (``stream_error`` frames, queue
rejections) and in its Chinese client-facing copy. Nothing upstream knows that
vocabulary, so this package owns it: it recognises a gateway failure carried by
a bare ``openai.APIError`` and translates it into a
:class:`~chrys.foundation.errors.ProviderResponseError` whose kind and retry
decision the classifier, the frontends and the ACP wire already understand.

Design and evidence: ``aixcoding/docs/batches/llm-status-code-adaptation/design.md``.
"""

from __future__ import annotations

from .carrier import CARRIER_ATTRIBUTE, GatewayFailure, read
from .translate import translate_gateway_failure

__all__ = ["CARRIER_ATTRIBUTE", "GatewayFailure", "read", "translate_gateway_failure"]
