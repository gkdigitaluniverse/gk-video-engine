#!/usr/bin/env python3
"""Retrieval probe: generation works, but GET_AUDIO 403s on speech_history_read.
Try every legal way to get the MP3 bytes:
  a) tool schemas (see if account_label has alternatives)
  b) GET_AUDIO with store=true
  c) GENERATE_AND_STORE with store=true
"""
import json
import re

from mcp import MCP


def elide(s):
    return re.sub(r"[A-Za-z0-9+/=\n]{300,}", lambda m: f"<b64 len={len(m.group(0))}>", s)


def run(g, slug, args, tag):
    print(f"\n== {tag}: {slug} {json.dumps(args)[:160]} ==")
    raw = g.call("COMPOSIO_MULTI_EXECUTE_TOOL",
                 {"tools": [{"tool_slug": slug, "arguments": args}]}, timeout=280)
    print(elide(raw)[:1800])
    return raw


def main():
    g = MCP()

    print("== GET_TOOL_SCHEMAS ==")
    print(elide(g.call("COMPOSIO_GET_TOOL_SCHEMAS", {"tool_slugs": [
        "CUSTOM_GK_ELEVENLABS_GENERATE_AND_STORE",
        "CUSTOM_GK_ELEVENLABS_GET_AUDIO"]}, timeout=200))[:3000])

    hid = "frKsPOIt1QAOy02B3WzB"  # from the shape run

    # a) history fetch that asks the gateway to persist instead of returning bytes
    run(g, "CUSTOM_GK_ELEVENLABS_GET_AUDIO",
        {"history_item_id": hid, "store": True}, "GET_AUDIO store=true")

    # b) generate and let the gateway store it, returning a permanent URL
    raw = run(g, "CUSTOM_GK_ELEVENLABS_GENERATE_AND_STORE",
              {"text": "यह दूसरा छोटा टेस्ट है।", "model_id": "eleven_v4",
               "voice_id": "PGnJCOJM679NpBwi71JI", "store": True}, "GENERATE store=true")

    for pat in (r'"permanent_mp3_url"\s*:\s*"([^"]+)"', r'"audio_url"\s*:\s*"([^"]+)"',
                r'"history_item_id"\s*:\s*"([^"]+)"', r'https://[^"\s]{20,}\.mp3'):
        for m in re.finditer(pat, raw):
            print("  MATCH", pat[:28], "->", m.group(1 if m.groups() else 0)[:160])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
