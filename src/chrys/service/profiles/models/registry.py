# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""ModelProfileRegistry — register, load, and manage model profiles."""

from __future__ import annotations

import logging
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from chrys.service.profiles.models.loader import scan_profile_dir

if TYPE_CHECKING:
    from chrys.service.profiles.file_scan import ProfileDirScan
    from chrys.service.profiles.models.schema import ModelProfile

logger = logging.getLogger(__name__)


def _default_user_dir() -> Path:
    # AIxCoding model scope: delegate dir to custom helper (src/chrys/kernel/aixcoding/model_paths)
    try:
        from chrys.kernel.aixcoding.model_paths import read_model_profiles_dir

        return read_model_profiles_dir()
    except Exception:
        from chrys.kernel.aixcoding.model_scope import default_fallback_dir

        fallback = default_fallback_dir()
        if fallback is None:
            raise
        return fallback


class ModelProfileRegistry:
    """Central registry for all available model profiles.

    Manages user-defined model profiles stored in ``~/.chrys/models/``.
    Unlike ``AgentProfileRegistry``, there are no built-in profiles —
    users create and manage all profiles themselves.
    """

    def __init__(self) -> None:
        self._profiles: dict[str, ModelProfile] = {}
        self.managed: dict[str, ModelProfile] = {}
        self._user_dir: Path | None = None
        # AIxCoding catalog: background sync thread replaces the whole set
        # from its own thread while the UI reads it, so every access goes
        # through one lock.
        self._lock = threading.RLock()
        self.sources: dict[Path, ModelProfile] = {}
        self.revision = 0

    @property
    def directory(self) -> Path:
        return self._user_dir or _default_user_dir()

    @property
    def user_directory(self) -> Path | None:
        """The directory this registry actually loaded from, never a host default."""
        return self._user_dir

    def reload_base(self) -> ModelProfileRegistry:
        view = ModelProfileRegistry()
        with self._lock:
            view.managed = self.managed.copy()
            view._user_dir = self._user_dir
            disk_ids = {p.id for p in self.sources.values()}
            view._profiles = {key: p for key, p in self._profiles.items() if key not in disk_ids}
        return view

    def install_reload(self, view: ModelProfileRegistry) -> None:
        with self._lock:
            self._profiles = view._profiles
            self.sources = view.sources
            self.revision += 1

    def register(self, profile: ModelProfile, *, source: Path | None = None) -> None:
        """Register a model profile."""
        with self._lock:
            self._profiles[profile.id] = profile
            if source is not None:
                self.sources[source] = profile
            elif self._user_dir is not None:
                self.sources[self._user_dir / f"{profile.id}.yaml"] = profile
            self.revision += 1

    def get(self, profile_id: str) -> ModelProfile | None:
        """Get a registered model profile by ID."""
        with self._lock:
            return self._profiles.get(profile_id) or self.managed.get(profile_id)

    def list_profiles(self, *, include_managed: bool = True) -> list[ModelProfile]:
        """List selectable profiles, or just native records for editors."""
        with self._lock:
            profiles = list(self._profiles.values())
            if include_managed:
                profiles.extend(self.managed.values())
            return profiles

    def list_ids(self) -> list[str]:
        """List IDs of all registered model profiles."""
        with self._lock:
            return [*self._profiles, *self.managed]

    def read_profiles(self, directory: Path | None = None) -> tuple[Path, ProfileDirScan[ModelProfile]]:
        """Read profile files without mutating this registry.

        Keeping acquisition separate lets async frontends move disk I/O to a
        worker thread and install the result back on their owning event loop.
        """
        # AIxCoding catalog: select model sources (service/aixcoding/models/selection)
        from chrys.service.aixcoding.models.selection import identify_server_sources

        target = directory or _default_user_dir()
        return target, identify_server_sources(scan_profile_dir(target))

    def register_sources(
        self, sources: Sequence[tuple[Path, ModelProfile]], scan: ProfileDirScan[ModelProfile]
    ) -> None:
        """Keep every scanned path for reload and deletion, with one effective model per id."""
        from chrys.service.aixcoding.models.selection import preferred_profiles

        with self._lock:
            self._profiles.update(preferred_profiles(sources, scan))
            self.sources.update(sources)
            self.revision += len(sources)

    def install_profiles(self, directory: Path, profiles: ProfileDirScan[ModelProfile]) -> int:
        """Install profiles already read from *directory* into this registry."""
        with self._lock:
            self._user_dir = directory
            # Case-folded key → first-seen id.  Name comparison is case-
            # insensitive to match the uniqueness rule enforced by the UI
            # (avoids the user creating two profiles that only differ in
            # case and then being unable to tell them apart in listings).
            seen_names: dict[str, str] = {}
            # A delete removes every source, including shadowed files.
            seen_ids: dict[str, Path] = {}
            for path, profile in profiles.loaded:
                if profile.id in seen_ids:
                    logger.warning(
                        "Duplicate model profile id %r found (files: %s, %s) — "
                        "only one takes effect; deleting the profile may remove both files.",
                        profile.id,
                        seen_ids[profile.id],
                        path,
                    )
                else:
                    seen_ids[profile.id] = path
                key = profile.name.casefold()
                if key in seen_names:
                    logger.warning(
                        "Duplicate model profile name %r found (ids: %s, %s) — "
                        "rename one via the model configuration screen to avoid ambiguity.",
                        profile.name,
                        seen_names[key],
                        profile.id,
                    )
                else:
                    seen_names[key] = profile.id
            self.register_sources(profiles.loaded, profiles)
            return len(profiles.loaded)

    def load_profiles(self, directory: Path | None = None) -> int:
        """Load model profiles from a directory.

        Args:
            directory: Path to scan. Defaults to ``~/.chrys/models/``.

        Returns the number of profiles loaded.  Emits a warning if two
        loaded profiles share a display name — ids disambiguate them in
        the registry, but name collisions make the UI ambiguous.
        """
        target, profiles = self.read_profiles(directory)
        return self.install_profiles(target, profiles)

    def remove(self, profile_id: str) -> bool:
        """Remove a profile from the registry."""
        with self._lock:
            if self._profiles.pop(profile_id, None) is None:
                return False
            self.sources = {path: p for path, p in self.sources.items() if p.id != profile_id}
            self.revision += 1
            return True

    def install_snapshot(
        self, profiles: Sequence[ModelProfile], *, sources: Sequence[tuple[Path, ModelProfile]] = ()
    ) -> int:
        """Publish the profiles and their on-disk sources together, without disk I/O.

        A catalog sync replaces the directory wholesale, so the in-memory set
        must be replaced too: :meth:`install_profiles` only adds, and profiles
        the catalog just deleted would otherwise stay selectable. The caller
        already holds the same item set it just wrote to disk, so installing it
        here keeps the registry and the directory on one version without
        re-reading the files inside the lock.
        """
        # AIxCoding catalog: install a same-version snapshot. Several files may
        # share an id, so retain every source even when only one profile wins.
        by_id = {profile.id: profile for profile in profiles}
        by_path = dict(sources)
        with self._lock:
            self._profiles = by_id
            self.sources = by_path
            self.revision += 1
            return len(self._profiles)

    def source_paths(self, profile_id: str) -> list[Path]:
        """Return every on-disk source file recorded for *profile_id*.

        A single id may be recorded from several files — for example after an
        edit-save that writes the canonical ``<id>.yaml`` alongside the original
        ``.yml`` the profile was loaded from.  Callers that delete a profile must
        remove all of them, or a reload will resurrect the entry from the file
        that was left behind.  A profile registered without a disk source has no
        paths here.
        """
        with self._lock:
            return [path for path, profile in self.sources.items() if profile.id == profile_id]

    def source_path(self, profile_id: str) -> Path | None:
        """Return the first on-disk source file recorded for *profile_id*, if any.

        The recorded path is the real file the profile was loaded from (which
        may be a ``.yml`` file or a filename that does not match the id).  Use
        :meth:`source_paths` when every recorded file matters (e.g. deletion).
        """
        paths = self.source_paths(profile_id)
        return paths[0] if paths else None

    def load_all(self, user_dir: Path | None = None) -> int:
        """Load all user profiles. Returns total loaded."""
        return self.load_profiles(user_dir)
