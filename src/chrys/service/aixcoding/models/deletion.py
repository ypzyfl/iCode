# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Delete only files still owned by the selected user model."""

from __future__ import annotations

import stat
from typing import TYPE_CHECKING, Protocol

from chrys.foundation.text.encoding import decode_bytes
from chrys.service.aixcoding.models import catalog
from chrys.service.profiles.file_scan import (
    is_filename_safe_profile_name,
    read_profile_bytes,
    read_profile_mapping,
    silent_profile_read,
)
from chrys.service.profiles.models.loader import parse_model_mapping, read_profile_dir

if TYPE_CHECKING:
    from pathlib import Path

    from chrys.service.profiles.models.registry import ModelProfileRegistry


class _DeleteFile(Protocol):
    def __call__(self, profile_id: str, /, *, path: Path) -> bool: ...


_REFUSED = "无法确认模型配置仍属于所选模型，已停止删除。请执行 /reload 后重试。"


def _read_source(path: Path) -> bytes | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise catalog.ModelCatalogReadOnly(_REFUSED)
    return read_profile_bytes(path)


def _checked_source(directory: Path, path: Path, profile_id: str) -> bytes | None:
    if path.parent != directory or path.suffix.lower() not in (".yaml", ".yml"):
        raise catalog.ModelCatalogReadOnly(_REFUSED)
    raw = _read_source(path)
    if raw is None:
        return None
    # The marker and the effective id must come from the very same document.
    # A loader error can contain provider credentials. Never echo it to either UI.
    try:
        data = read_profile_mapping(decode_bytes(raw, errors="strict"))
        with silent_profile_read():
            current = parse_model_mapping(data, path)
    except Exception:
        raise catalog.ModelCatalogReadOnly(_REFUSED) from None
    if data.get(catalog._SYNCED_FROM_SERVER_KEY) is True or current.id != profile_id:
        raise catalog.ModelCatalogReadOnly(_REFUSED)
    # An implicit id belongs to the spelling stored in the directory. On a
    # caseless volume opening "mine.yaml" can actually read "Mine.yaml".
    if "id" not in data and not any(entry.name == path.name for entry in directory.iterdir()):
        raise catalog.ModelCatalogReadOnly(_REFUSED)
    return raw


def delete_user_model(profile_id: str, registry: ModelProfileRegistry, delete_file: _DeleteFile) -> bool:
    """Preflight the entire batch before allowing the first serializer unlink."""
    if not is_filename_safe_profile_name(profile_id):
        raise catalog.ModelCatalogReadOnly(_REFUSED)
    directory = catalog.catalog_write_directory()
    try:
        with catalog.model_directory_lock(directory):
            if (
                registry.user_directory not in (None, directory)
                or catalog.catalog_write_directory() != directory
                or catalog.is_server_owned_profile_id(profile_id)
            ):
                raise catalog.ModelCatalogReadOnly(_REFUSED)
            paths = registry.source_paths(profile_id) or [directory / f"{profile_id}.yaml"]
            # Another client may have saved a canonical file or added an alias
            # since this registry was loaded. Never silently delete that new file.
            current = read_profile_dir(directory)
            known = set(paths)
            if current.directory_error is not None or any(
                model.id == profile_id and path not in known for path, model in current.loaded
            ):
                raise catalog.ModelCatalogReadOnly(_REFUSED)
            checked = [(path, _checked_source(directory, path, profile_id)) for path in paths]
            deleted = False
            for path, original in checked:
                # External editors need not honor the catalog lock.
                if _read_source(path) != original:
                    raise catalog.ModelCatalogReadOnly(_REFUSED)
                if delete_file(profile_id, path=path):
                    deleted = True
                elif original is not None and path.exists():
                    raise catalog.ModelCatalogReadOnly(_REFUSED)
            # A missing file still needs its stale in-memory entry removed.
            registry.remove(profile_id)
            return deleted
    except OSError:
        raise catalog.ModelCatalogError("模型目录忙或无法读写，已停止删除。请执行 /reload 后重试。") from None
