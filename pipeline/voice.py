#!/usr/bin/env python3
"""GENERATE_VOICE — Agent 2 (Indus), GK HACKTER pipeline.

02-script text -> mcp-gateway (Composio custom_gk) -> ElevenLabs eleven_v4 / Aarush
-> audio.mp3 + voice-meta.json in the repo, then the agent moves them to Drive.

Why the gateway: the repo's own ELEVEN_KEY_1/2 are free-tier accounts and ElevenLabs
refuses library voices (Aarush) on free tier (HTTP 402), and the second key is flagged
(HTTP 401). The gateway's connected account ("ram") generates eleven_v4 fine.

Why store=true: GET_AUDIO is 403 on this OAuth token ("speech_history_read" missing),
so the history endpoint cannot return bytes. store=true hands back a public MP3 URL
which we download immediately; Drive stays the home of the audio.
"""
import json
import os
import re
import subprocess
import time

import requests

from mcp import MCP

VOICE_ID = os.environ.get("VOICE_ID", "PGnJCOJM679NpBwi71JI")
MODEL = os.environ.get("MODEL_ID", "eleven_v4")
SCRIPT_PATH = os.environ.get("SCRIPT_PATH", "pipeline/script.txt")
SLUG = os.environ.get("SLUG", "day-01-sql-injection-sqlmap")
# GK Connector Bridge account labels, tried in order until one has credits.
# ac2 and ram are the two connected ElevenLabs accounts (ram is usually empty).
LABELS = [x.strip() for x in os.environ.get("ACCOUNT_LABELS", "ac3,ac2,ram").split(",") if x.strip()]
GEN = "CUSTOM_GK_ELEVENLABS_GENERATE_AND_STORE"


def log(*a):
    print(*a, flush=True)


def duration(path):
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, timeout=60)
        return round(float((r.stdout or "0").strip() or 0), 2)
    except Exception as e:
        log("ffprobe failed:", e)
        return 0.0


def payload(raw):
    """Pull data.results[0].response.data out of the MULTI_EXECUTE envelope."""
    try:
        j = json.loads(raw)
    except Exception:
        return {}
    try:
        return j["data"]["results"][0]["response"]["data"] or {}
    except Exception:
        return {}


def main():
    text = open(SCRIPT_PATH, encoding="utf-8").read().strip()
    log("chars:", len(text), "| voice:", VOICE_ID, "| model:", MODEL, "| slug:", SLUG)

    g = MCP()
    d = {}
    for label in LABELS:
        t0 = time.time()
        raw = g.call("COMPOSIO_MULTI_EXECUTE_TOOL", {"tools": [{
            "tool_slug": GEN,
            "arguments": {"text": text, "model_id": MODEL, "voice_id": VOICE_ID,
                          "slug": SLUG, "store": True, "account_label": label}}]},
            timeout=280)
        d = payload(raw)
        log(f"gateway {time.time()-t0:.1f}s [label {label}] ->", json.dumps(
            {k: v for k, v in d.items() if k != "permanent_mp3_url"})[:600])
        if d.get("permanent_mp3_url"):
            break
        log(f"label {label} failed; raw:", raw[:600])

    url = d.get("permanent_mp3_url") or ""
    if not url:
        log("no permanent_mp3_url; raw:", raw[:800])
        return 1

    r = requests.get(url, timeout=280)
    log("download HTTP", r.status_code, "bytes", len(r.content))
    if r.status_code != 200 or len(r.content) < 20000:
        log("download failed:", r.text[:300])
        return 1
    if not r.content.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
        log("warning: first bytes are not MP3 framing:", r.content[:16])

    open("audio.mp3", "wb").write(r.content)
    dur = duration("audio.mp3")
    meta = {
        "voice_id": d.get("voice_id", VOICE_ID),
        "model_id": d.get("model_id", MODEL),
        "history_item_id": d.get("history_item_id"),
        "duration_sec": dur,
        "account_used": d.get("account_used", label),
        "slug": SLUG,
        "chars": len(text),
        "bytes": len(r.content),
        "output_format": "mp3 (gateway default)",
        "source": "mcp-gateway / custom_gk / elevenlabs_generate_and_store",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    json.dump(meta, open("voice-meta.json", "w"), indent=2)
    log("SAVED audio.mp3", len(r.content), "bytes |", dur, "sec")
    log("VOICE-META:", json.dumps(meta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
