"""uptime-pulse: tiny HTTP uptime checks with SQLite history."""

from .checker import CheckResult, check_url
from .store import Store

__all__ = ["CheckResult", "check_url", "Store"]
__version__ = "1.0.0"
