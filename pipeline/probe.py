#!/usr/bin/env python3
"""Discovery probe: what can the gk mcp-gateway actually do for us?
Answers three questions before we spend a paid TTS call:
  1. which tools does the gateway expose,
  2. is an ElevenLabs toolkit reachable (and under which slug),
  3. is Google Drive connected (so audio.mp3 can land straight in the episode folder).
"""
import json

from mcp import MCP


def main():
    g = MCP()
    print("== tools/list ==")
    print(json.dumps(g.tool_names(), indent=1))

    for q in ("elevenlabs text to speech generate audio from text",
              "google drive upload a file into a folder"):
        print(f"\n== COMPOSIO_SEARCH_TOOLS: {q} ==")
        print(g.call("COMPOSIO_SEARCH_TOOLS",
                     {"query": q, "session": {"generate_id": True}})[:2500])

    print("\n== COMPOSIO_MANAGE_CONNECTIONS: list ==")
    for args in ({"action": "list"},
                 {"toolkits": ["elevenlabs", "googledrive"]},
                 {"action": "list", "toolkits": ["elevenlabs", "googledrive"]}):
        try:
            print(json.dumps(args), "->", g.call("COMPOSIO_MANAGE_CONNECTIONS", args)[:900])
        except Exception as e:
            print(args, "ERR", str(e)[:200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
