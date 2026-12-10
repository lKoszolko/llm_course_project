from __future__ import annotations

from enum import Enum


class ErrorCategory(str, Enum):
    VALIDATION = "validation"
    TIMEOUT = "timeout"
    TOOL_ERROR = "tool_error"
    SECURITY_BLOCKED = "security_blocked"
    UNKNOWN_TOOL = "unknown_tool"


class SecurityBlocked(Exception):
    """Operacja odrzucona przez reguły bezpieczeństwa (np. path traversal)."""


class ToolFailure(Exception):
    """Błąd domenowy narzędzia z komunikatem bezpiecznym do pokazania klientowi."""
