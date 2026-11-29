"""Synchronous test helper over HTTPX ASGITransport (no TestClient portal thread)."""
import asyncio
from typing import Any

from httpx import ASGITransport, AsyncClient


class ASGIClient:
    def __init__(self, app: Any, base_url: str = "http://test"):
        self.app = app
        self.base_url = base_url

    def request(self, method: str, url: str, **kwargs: Any):
        async def send():
            async with AsyncClient(transport=ASGITransport(app=self.app), base_url=self.base_url) as client:
                return await client.request(method, url, **kwargs)
        return asyncio.run(send())

    def get(self, url: str, **kwargs: Any):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any):
        return self.request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs: Any):
        return self.request("PATCH", url, **kwargs)
