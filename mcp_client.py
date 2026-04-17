"""
Thin MCP JSON-RPC 2.0 client for Argus's gateway.

A real customer would likely use the official MCP Python SDK; this hand-rolled
client is ~40 lines so the demo is transparent — you can see exactly what's
on the wire.
"""
from __future__ import annotations
import uuid
import httpx


class ArgusMCPClient:
    """Minimal MCP JSON-RPC 2.0 client. One instance per customer agent session."""

    def __init__(self, base_url: str, agent_id: str, timeout: float = 30.0):
        self.url = f"{base_url.rstrip('/')}/api/mcp/rpc"
        self.agent_id = agent_id
        self.session_id = str(uuid.uuid4())
        self.timeout = timeout
        self._id_counter = 0
        self._initialized = False

    def _next_id(self) -> int:
        self._id_counter += 1
        return self._id_counter

    def _headers(self) -> dict:
        return {
            "Content-Type": "application/json",
            "x-agent-id": self.agent_id,
            "mcp-session-id": self.session_id,
        }

    async def _rpc(self, method: str, params: dict | None = None) -> dict:
        payload = {"jsonrpc": "2.0", "id": self._next_id(), "method": method}
        if params is not None:
            payload["params"] = params
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            r = await c.post(self.url, headers=self._headers(), json=payload)
            r.raise_for_status()
            body = r.json()
        if "error" in body:
            raise RuntimeError(f"MCP error {body['error'].get('code')}: {body['error'].get('message')}")
        return body.get("result", {})

    async def initialize(self) -> dict:
        result = await self._rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "clientInfo": {"name": "vendor-onboarding-autopilot", "version": "1.0.0"},
            "capabilities": {},
        })
        await self._rpc("notifications/initialized", {})  # spec-required
        self._initialized = True
        return result

    async def list_tools(self) -> list[dict]:
        result = await self._rpc("tools/list", {})
        return result.get("tools", [])

    async def call_tool(self, name: str, arguments: dict) -> dict:
        """Returns the MCP `tools/call` result's structuredContent (or first content block)."""
        if not self._initialized:
            await self.initialize()
        result = await self._rpc("tools/call", {"name": name, "arguments": arguments})
        if "structuredContent" in result:
            return result["structuredContent"]
        content = result.get("content", [])
        if content and content[0].get("type") == "text":
            import json
            try:
                return json.loads(content[0]["text"])
            except Exception:
                return {"text": content[0]["text"]}
        return result
