"""Percorsi condivisi e Resource Manager centralizzato di School Wizard."""

from .manager import (
    ResourceError,
    ResourceManager,
    ResourceNotFoundError,
    development_key_provider,
    env_key_provider,
)
from .paths import SOURCE_ROOT, app_base_dir, data_path, resource_path

__all__ = [
    "SOURCE_ROOT",
    "ResourceError",
    "ResourceManager",
    "ResourceNotFoundError",
    "app_base_dir",
    "data_path",
    "development_key_provider",
    "env_key_provider",
    "resource_path",
]
