import httpx


class IfoodApiError(RuntimeError):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class IfoodRateLimitError(IfoodApiError):
    def __init__(self, status_code: int, message: str, retry_after_seconds: float | None) -> None:
        super().__init__(status_code, message)
        self.retry_after_seconds = retry_after_seconds


class IfoodUnauthorizedError(IfoodApiError):
    pass


class IfoodClient:
    def __init__(
        self,
        *,
        oauth_token_url: str,
        events_url: str,
        timeout_seconds: int = 20,
    ) -> None:
        self.oauth_token_url = oauth_token_url
        self.events_url = events_url
        self.timeout_seconds = timeout_seconds

    async def refresh_access_token(
        self,
        *,
        client_id: str,
        client_secret: str,
        refresh_token: str,
    ) -> tuple[str, int | None]:
        payload = {
            "grantType": "refresh_token",
            "clientId": client_id,
            "clientSecret": client_secret,
            "refreshToken": refresh_token,
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(self.oauth_token_url, json=payload)
        self._raise_for_status(response)
        data = response.json()
        access_token = data.get("accessToken")
        expires_in = data.get("expiresIn")
        if not isinstance(access_token, str) or not access_token:
            raise IfoodApiError(response.status_code, "Resposta iFood sem accessToken.")
        if not isinstance(expires_in, int):
            return access_token, None
        return access_token, expires_in

    async def fetch_events(
        self,
        *,
        access_token: str,
        created_from_iso: str,
        created_to_iso: str,
    ) -> list[dict]:
        payload = {"createdFrom": created_from_iso, "createdTo": created_to_iso}
        headers = {"Authorization": f"Bearer {access_token}"}
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(self.events_url, json=payload, headers=headers)
        self._raise_for_status(response)
        data = response.json()
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            events = data.get("events") or data.get("items") or []
            if isinstance(events, list):
                return [item for item in events if isinstance(item, dict)]
        return []

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.status_code == 401:
            raise IfoodUnauthorizedError(response.status_code, "Token iFood invalido/expirado.")
        if response.status_code == 429:
            retry_after_raw = response.headers.get("Retry-After")
            retry_after = None
            if retry_after_raw is not None:
                try:
                    retry_after = float(retry_after_raw)
                except ValueError:
                    retry_after = None
            raise IfoodRateLimitError(response.status_code, "Rate limit iFood.", retry_after)
        if response.status_code >= 400:
            raise IfoodApiError(response.status_code, f"Erro iFood HTTP {response.status_code}.")
