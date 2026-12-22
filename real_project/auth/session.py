"""Session expiry behavior for a high-risk review sample."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Session:
    user_id: str
    expires_at: datetime

    def is_active(self, now: datetime) -> bool:
        if not self.user_id:
            return False
        return now < self.expires_at
