from typing import Any


class ApplicationError(Exception):
    code = "APPLICATION_ERROR"
    http_status = 500

    def __init__(self, message: str, *, details: Any = None) -> None:
        self.message = message
        self.details = details
        super().__init__(message)
