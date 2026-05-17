"""
Proteção contra brute force em tentativas de login.

Lockout progressivo:
- 5 falhas = bloqueio de 5 minutos
- 10 falhas = bloqueio de 30 minutos

Estado em memória (por processo). Em produção com várias réplicas, usar Redis.
"""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status


class LoginLockoutService:
    def __init__(self) -> None:
        self._attempts: dict[str, tuple[int, datetime | None]] = {}

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    def check_lockout(self, email: str) -> None:
        email_lower = email.lower().strip()
        if email_lower not in self._attempts:
            return

        _, locked_until = self._attempts[email_lower]
        now = self._now()

        if locked_until and now < locked_until:
            remaining_seconds = int((locked_until - now).total_seconds())
            if remaining_seconds < 60:
                detail = f"Muitas tentativas de login. Tente novamente em {remaining_seconds} segundo(s)."
            else:
                remaining_minutes = (remaining_seconds + 59) // 60
                detail = f"Muitas tentativas de login. Tente novamente em {remaining_minutes} minuto(s)."
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=detail)

        if locked_until and now >= locked_until:
            self._attempts.pop(email_lower, None)

    def record_failed_login(self, email: str) -> None:
        email_lower = email.lower().strip()
        attempts, _ = self._attempts.get(email_lower, (0, None))
        attempts += 1

        locked_until: datetime | None = None
        now = self._now()
        if attempts >= 10:
            locked_until = now + timedelta(minutes=30)
        elif attempts >= 5:
            locked_until = now + timedelta(minutes=5)

        self._attempts[email_lower] = (attempts, locked_until)

    def clear_attempts(self, email: str) -> None:
        self._attempts.pop(email.lower().strip(), None)


login_lockout_service = LoginLockoutService()
