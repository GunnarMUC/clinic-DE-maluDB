from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MCPRequest:
    method: str
    params: dict[str, Any] = field(default_factory=dict)
    jsonrpc: str = "2.0"
    id: int = 1


class MC2DBBaseClient:
    def __init__(self, base_url: str = "https://127.0.0.1:5329", bearer_token: str = ""):
        self._base_url = base_url
        self._bearer_token = bearer_token

    def _build_request(self, method: str, params: dict[str, Any] | None = None) -> MCPRequest:
        return MCPRequest(method=method, params=params or {})

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._bearer_token:
            headers["Authorization"] = f"Bearer {self._bearer_token}"
        return headers
