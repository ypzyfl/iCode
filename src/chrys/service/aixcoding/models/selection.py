# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Choose effective native models without discarding their other on-disk sources."""

from __future__ import annotations

import os
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from chrys.service.profiles.file_scan import ProfileDirScan
from chrys.service.profiles.models.schema import ModelProfile, is_model_profile_selectable

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


@dataclass
class _CatalogScan(ProfileDirScan[ModelProfile]):
    server_sources: frozenset[Path] = frozenset()


def identify_server_sources(scan: ProfileDirScan[ModelProfile]) -> ProfileDirScan[ModelProfile]:
    """Recognize catalog files with either supported suffix, only for contested ids."""
    counts = Counter(profile.id for _, profile in scan.loaded)
    candidates = [
        path
        for path, profile in scan.loaded
        if counts[profile.id] > 1 and os.path.normcase(path.stem) == os.path.normcase(profile.id)
    ]
    if not candidates:
        return scan
    from chrys.service.aixcoding.models.catalog import _probe_server_marker

    # The probe runs in the read phase, and must agree with the scanned bytes
    # even if another process edited the file or a rollback view was projected.
    marked = frozenset(
        path
        for path in candidates
        if (fingerprint := scan.fingerprints.get(path)) and _probe_server_marker(path, expected=fingerprint)
    )
    if not marked:
        return scan
    return _CatalogScan(
        loaded=scan.loaded,
        invalid=scan.invalid,
        fingerprints=scan.fingerprints,
        directory_error=scan.directory_error,
        directory=scan.directory,
        server_sources=marked,
    )


def preferred_profiles(
    sources: Iterable[tuple[Path, ModelProfile]], scan: ProfileDirScan[ModelProfile] | None = None
) -> dict[str, ModelProfile]:
    """Both the server publisher and the editor write <id>.yaml.

    A scan can also contain old aliases, including <id>.yml. Keep the
    upstream last-file rule among aliases, independently of the order in
    which the canonical file was encountered. Never consult a live directory
    here: the scan may belong to an earlier or projected filesystem view.
    """
    server_sources = scan.server_sources if isinstance(scan, _CatalogScan) else frozenset()
    selected: dict[str, ModelProfile] = {}
    priorities: dict[str, tuple[bool, bool]] = {}
    for path, profile in sources:
        canonical = os.path.normcase(path.name) == os.path.normcase(f"{profile.id}.yaml")
        priority = (path in server_sources, canonical)
        if priority >= priorities.get(profile.id, (False, False)):
            priorities[profile.id] = priority
            selected[profile.id] = profile
    return selected


def replacement_default(listed: Iterable[ModelProfile], native: Iterable[ModelProfile]) -> ModelProfile | None:
    """Prefer the sidebar's reading order, then a selectable hidden catalog model."""
    available = {profile.id: profile for profile in native if is_model_profile_selectable(profile)}
    for profile in listed:
        if profile.id in available:
            return available[profile.id]
    return next(iter(available.values()), None)
