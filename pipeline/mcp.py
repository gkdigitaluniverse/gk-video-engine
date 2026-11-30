#!/usr/bin/env python3
"""Tiny MCP (streamable HTTP / JSON-RPC) client for the Composio gk gateway."""
import json
import os

import requests

URL = os.environ.get("MCP_URL", "https://connect.composio.dev/mcp")


class MCP:
    def __init__(self):
        key = os.environ.get("CK")
        if not key:
            raise RuntimeError("no COMPOSIO_KEY / CK")
        self.h = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self.s = requests.Session()
        self.n = 0
        r = self.s.post(URL, headers=self.h, json={
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                       "clientInfo": {"name": "gk-pipeline", "version": "1"}}}, timeout=90)
        sid = r.headers.get("mcp-session-id")
        if sid:
            self.h["mcp-session-id"] = sid
        self.s.post(URL, headers=self.h,
                    json={"jsonrpc": "2.0", "method": "notifications/initialized"}, timeout=30)

    @staticmethod
    def _blobs(t):
        out = []
        for line in t.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                try:
                    out.append(json.loads(line[5:].strip()))
                except Exception:
                    pass
        if not out:
            try:
                out.append(json.loads(t))
            except Exception:
                pass
        return out

    def rpc(self, method, params=None, timeout=250):
        self.n += 1
        r = self.s.post(URL, headers=self.h, json={
            "jsonrpc": "2.0", "id": self.n, "method": method,
            "params": params or {}}, timeout=timeout)
        for b in self._blobs(r.text):
            if b.get("id") == self.n:
                return b
        return {"raw": r.text[:1500], "http": r.status_code}

    def call(self, name, args=None, timeout=250):
        """Returns the text content of a tools/call, or the raw error."""
        b = self.rpc("tools/call", {"name": name, "arguments": args or {}}, timeout)
        res = b.get("result") or {}
        for c in (res.get("content") or []):
            if c.get("type") == "text":
                return c.get("text", "")
        return json.dumps(b)[:1500]

    def tool_names(self):
        b = self.rpc("tools/list", {})
        return [t.get("name") for t in ((b.get("result") or {}).get("tools") or [])]
