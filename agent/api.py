"""The agent's way into the claims backend."""

from typing import Any

import httpx

BACKEND_URL = "http://localhost:8000"


def backend() -> httpx.Client:
    """Return a client for the claims backend, which rides out a restart."""
    transport = httpx.HTTPTransport(retries=5)
    return httpx.Client(base_url=BACKEND_URL, timeout=30, transport=transport)


def call(method: str, path: str, body: dict[str, Any] | None = None) -> str:
    """Call the backend and return its reply, or its reason for refusing, as text."""
    with backend() as client:
        response = client.request(method, path, json=body)
    if response.is_client_error:
        return f"Refused: {response.json()['detail']}"
    return response.raise_for_status().text


def fetch(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    """Call the backend for the harness itself, where a refusal is an error."""
    with backend() as client:
        return client.request(method, path, json=body).raise_for_status().json()
