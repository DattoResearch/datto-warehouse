"""Universal zero-disk factory v2 (schema contract, QA gate, stream packer)."""

from .schema_contract import (  # noqa: F401
    CORE_COLUMNS,
    PROFILES,
    arrow_schema,
    columns_for_profile,
    resolve_profile,
    validate_dataframe_against_profile,
)

__all__ = [
    "CORE_COLUMNS",
    "PROFILES",
    "arrow_schema",
    "columns_for_profile",
    "resolve_profile",
    "validate_dataframe_against_profile",
]
