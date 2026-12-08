"""
Backward-compatible configuration facade exporting validated enterprise settings.
"""

from app.core.settings import EnterpriseSettings, Environment, build_settings

Settings = EnterpriseSettings
settings = build_settings()

__all__ = ["Environment", "EnterpriseSettings", "Settings", "build_settings", "settings"]
