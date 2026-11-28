from __future__ import annotations


class AgentError(Exception):
    """Base error for agent execution failures."""

    def __init__(self, message: str, *, error_code: str = "AGENT_ERROR", retryable: bool = False) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.retryable = retryable


class AgentPreconditionError(AgentError):
    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="PRECONDITION_FAILED", retryable=False)


class AgentTransientError(AgentError):
    def __init__(self, message: str, *, error_code: str = "TRANSIENT_FAILURE") -> None:
        super().__init__(message, error_code=error_code, retryable=True)


class AgentTimeoutError(AgentError):
    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="TIMED_OUT", retryable=True)
