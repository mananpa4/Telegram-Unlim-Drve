"""Engine: orchestration layer that turns the single-user televault `TeleVault`
into a multi-user, multi-storage service used by the FastAPI server.
"""

from .manager import VaultManager, get_manager
from .telegram_login import TelegramLogin, login_sessions

__all__ = ["VaultManager", "get_manager", "TelegramLogin", "login_sessions"]
