#!/usr/bin/env python3
"""Shape probe: one tiny generation through the gateway so we learn the exact
JSON paths (history_item_id, audio payload) before spending a full-length call."""
import json
import re

from mcp import MCP


def elide(s):
    """Base64 payloads must never reach the log."""
    return re.sub(r"[A-Za-z0-9+/=\n]{300,}", lambda m: f"<b64 len={len(m.group(0))}>", s)


def keys(o, depth=0):
    pad = "  " * depth
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                print(f"{pad}{k}: {type(v).__name__}")
                keys(v, depth + 1)
            else:
                sv = elide(str(v))
                print(f"{pad}{k} = {sv[:160]}")
    elif isinstance(o, list):
        print(f"{pad}[{len(o)} items]")
        if o:
            keys(o[0], depth + 1)


def main():
    g = MCP()
    print("== tools/list ==", g.tool_names())

    print("\n== GENERATE_AND_STORE (short test) ==")
    raw = g.call("COMPOSIO_MULTI_EXECUTE_TOOL", {"tools": [{
        "tool_slug": "CUSTOM_GK_ELEVENLABS_GENERATE_AND_STORE",
        "arguments": {"text": "यह एक छोटा टेस्ट है।",
                      "model_id": "eleven_v4",
                      "voice_id": "PGnJCOJM679NpBwi71JI"}}]}, timeout=280)
    print(elide(raw)[:2500])
    try:
        j = json.loads(raw)
        print("\n-- structure --")
        keys(j)
    except Exception as e:
        print("not json:", e)

    m = re.search(r'"history_item_id"\s*:\s*"([^"]{8,})"', raw)
    hid = m.group(1) if m else None
    print("\nhistory_item_id:", hid)
    if not hid:
        return 0

    print("\n== GET_AUDIO ==")
    raw2 = g.call("COMPOSIO_MULTI_EXECUTE_TOOL", {"tools": [{
        "tool_slug": "CUSTOM_GK_ELEVENLABS_GET_AUDIO",
        "arguments": {"history_item_id": hid, "store": False}}]}, timeout=280)
    print(elide(raw2)[:2500])
    try:
        j2 = json.loads(raw2)
        print("\n-- structure --")
        keys(j2)
    except Exception as e:
        print("not json:", e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
