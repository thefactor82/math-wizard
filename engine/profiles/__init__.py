"""Gestione condivisa dei profili di School Wizard (identità, indice, percorsi)."""

from .identity import (
    DEFAULT_GENDER,
    GENDERS,
    apply_shared_settings,
    normalize_gender,
    read_profile_gender,
    shared_settings_dict,
)
from .paths import (
    FALLBACK_PROFILE_NAME,
    PROFILE_CONFIG_FILENAME,
    PROFILE_INDEX_FILENAME,
    SESSION_LOG_FILENAME,
    delete_profile_dir,
    profile_config_path,
    profile_dir,
    profile_index_path,
    resolve_profiles_dir,
    session_log_path,
    valid_profile_dirs,
)
from .store import (
    iter_profile_configs,
    load_profile_index,
    read_profile_config,
    read_profile_index,
    save_profile_index,
    write_profile_config,
)
from engine.core.helpers import new_profile_uuid

__all__ = [
    "DEFAULT_GENDER",
    "FALLBACK_PROFILE_NAME",
    "GENDERS",
    "PROFILE_CONFIG_FILENAME",
    "PROFILE_INDEX_FILENAME",
    "SESSION_LOG_FILENAME",
    "apply_shared_settings",
    "delete_profile_dir",
    "iter_profile_configs",
    "load_profile_index",
    "new_profile_uuid",
    "normalize_gender",
    "profile_config_path",
    "profile_dir",
    "profile_index_path",
    "read_profile_config",
    "read_profile_gender",
    "read_profile_index",
    "resolve_profiles_dir",
    "save_profile_index",
    "session_log_path",
    "valid_profile_dirs",
    "write_profile_config",
]
