"""Public errors identify the failed stage without requiring message parsing."""


class DoonError(Exception):
    """Base error for a failed workflow; no partial task output is intentional."""


class ContractError(DoonError):
    """An input, recipe, parameter, or output violates its declared contract."""


class PermissionError(DoonError):
    """The invocation did not authorize the requested filesystem effect."""


class GenerationError(DoonError):
    """Planning failed or exhausted bounded repairs; no alternate source was used."""


class SandboxError(DoonError):
    """The required operating-system boundary could not be established."""


class ExecutionError(DoonError):
    """A confined program failed or exceeded a resource limit."""

    def __init__(self, message: str, *, returncode: int | None = None) -> None:
        super().__init__(message)
        self.returncode = returncode


class CacheError(DoonError):
    """Private recipe storage failed validation or could not be updated."""
