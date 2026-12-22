from datetime import datetime, timedelta, timezone
import unittest

from real_project.auth.session import Session


class SessionTests(unittest.TestCase):
    def test_expiry_boundary(self) -> None:
        now = datetime.now(timezone.utc)
        session = Session("user-1", now + timedelta(minutes=5))
        self.assertTrue(session.is_active(now))
        self.assertFalse(session.is_active(session.expires_at))

    def test_empty_user_is_inactive(self) -> None:
        now = datetime.now(timezone.utc)
        self.assertFalse(Session("", now + timedelta(minutes=1)).is_active(now))


if __name__ == "__main__":
    unittest.main()
