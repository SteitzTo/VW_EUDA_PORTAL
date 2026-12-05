"""Ersatz für carconnectivity.errors, damit client.py ohne CarConnectivity läuft."""
from typing import Optional


class TooManyRequestsError(Exception):
    """HTTP 429 vom Portal oder vom Identity-Dienst."""

    def __init__(self, message: str, retry_after: Optional[int] = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after
