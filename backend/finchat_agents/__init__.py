"""Finance Chat v3 multi-agent runtime, built on text2sql_kit."""
__version__ = "0.1.0"  # also in pyproject.toml

from text2sql_kit.config import use_settings


def _settings():
    from .config import get_settings

    return get_settings()


def _profile():
    from .pack import get_pack

    return get_pack()


use_settings(_settings, _profile)  # before any other part of the kit is imported
