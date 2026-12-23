# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Degradation path: a missing customization module must fall back to the profile value."""

from __future__ import annotations

import logging
import sys

import pytest

from chrys.service.llm.clients import create_client
from chrys.service.profiles.models.schema import ModelProfile

_MODULE = "chrys.kernel.aixcoding.stream_stall"
_DETAIL_LOGGER = "aixcoding.detail.stream_stall"


async def test_missing_module_falls_back_to_profile_value(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AIXCODING_STREAM_STALL_TIMEOUT", "900")
    monkeypatch.setitem(sys.modules, _MODULE, None)
    profile = ModelProfile(
        id="p",
        name="p",
        provider="openai",
        model_id="test-model",
        api_key="sk-test",
        base_url="https://provider.example/v1",
        http_max_retries=0,
    )
    with caplog.at_level(5, logger=_DETAIL_LOGGER):
        stack = await create_client(profile)
    try:
        timeout = stack.inner.inner.sdk_client._client.timeout
        assert timeout.read == 300.0
        assert timeout.write == 300.0
        assert timeout.pool == 300.0
    finally:
        await stack.aclose()
    detail_records = [record for record in caplog.records if record.name == _DETAIL_LOGGER]
    assert detail_records, "falling back to the profile value must be traceable in the detail log"
    assert detail_records[0].levelno == 5
    assert detail_records[0].exc_info is not None
    main_volume = [
        record
        for record in caplog.records
        if record.name.startswith("aixcoding.") and not record.name.startswith("aixcoding.detail")
    ]
    assert not main_volume, "technical events must not reach the main aixcoding log volume"
    assert logging.getLogger(_DETAIL_LOGGER).level in (logging.NOTSET, 5, logging.DEBUG)
