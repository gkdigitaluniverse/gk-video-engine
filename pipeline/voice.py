#!/usr/bin/env python3
"""
GK HACKTER — pipeline/GENERATE_VOICE
Agent 2 (Indus) role: read 02-script text -> ElevenLabs eleven_v4 (Aarush) -> audio.mp3 + voice-meta

Runs inside GitHub Actions (runner has the network + secrets).
Sandbox internet is blocked, so nothing here is ever run locally.

Outputs (repo root, picked up by the commit step):
  audio.mp3        the narration, mp3_44100_128
  voice-meta.json  voice_id, model_id, history_item_id, duration_sec, account_used
  pipeline/RUN.txt is produced by the workflow shell redirect.
"""
import os
import re
import json
import subprocess
import time

import requests

API = "https://api.elevenlabs.io/v1"
VOICE_ID = os.environ.get("VOICE_ID", "PGnJCOJM679NpBwi71JI")
KEYS = [k for k in (os.environ.get("K1"), os.environ.get("K2")) if k]
SCRIPT_PATH = os.environ.get("SCRIPT_PATH", "pipeline/script.txt")

# eleven_v4 first (official emotion tags), then v3, then the tag-less fallback.
MODELS = ["eleven_v4", "eleven_v3", "eleven_multilingual_v2"]

TAG_RE = re.compile(r"\[[^\]]{1,24}\]")


def log(*a):
    print(*a, flush=True)


def strip_tags(text: str) -> str:
    """eleven_multilingual_v2 would read the [tags] out loud."""
    out = TAG_RE.sub(" ", text)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def duration(path: str) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, timeout=60,
        )
        return round(float((r.stdout or "0").strip() or 0), 2)
    except Exception as e:
        log("ffprobe failed:", e)
        return 0.0


def tts(key: str, voice: str, model: str, text: str):
    h = {"xi-api-key": key, "Content-Type": "application/json",
         "Accept": "audio/mpeg"}
    body = {
        "text": text,
        "model_id": model,
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.8,
                           "style": 0.35, "use_speaker_boost": True},
    }
    t0 = time.time()
    r = requests.post(f"{API}/text-to-speech/{voice}",
                      headers=h, json=body, timeout=280,
                      params={"output_format": "mp3_44100_128"})
    log(f"  TTS model={model} voice={voice} -> HTTP {r.status_code} "
        f"bytes={len(r.content)} {time.time()-t0:.1f}s")
    if r.status_code != 200:
        log("   body:", r.text[:400].replace("\n", " "))
    return r


def resolve_voice(key: str):
    """Aarush is a shared-library voice; add it to this account if TTS 4xx's."""
    h = {"xi-api-key": key}
    r = requests.get(f"{API}/voices", headers=h, timeout=120)
    if r.status_code == 200:
        for v in r.json().get("voices", []):
            if v.get("voice_id") == VOICE_ID:
                log("  voice already in library:", VOICE_ID)
                return VOICE_ID
    s = requests.get(f"{API}/shared-voices", headers=h,
                     params={"search": "aarush", "page_size": 40}, timeout=120)
    log("  shared-voices HTTP", s.status_code)
    owner = None
    if s.status_code == 200:
        for v in s.json().get("voices", []):
            log("   ", v.get("voice_id"), "| pub=", v.get("public_owner_id"),
                "|", v.get("name"))
            if v.get("voice_id") == VOICE_ID:
                owner = v.get("public_owner_id")
    if owner:
        a = requests.post(f"{API}/voices/add/{owner}/{VOICE_ID}", headers=h,
                          json={"new_name": "Aarush"}, timeout=120)
        log("  voices/add HTTP", a.status_code, a.text[:200])
        if a.status_code == 200:
            return a.json().get("voice_id")
    return None


def composio_probe():
    """Best-effort: can the runner push files straight into Drive via the
    mcp-gateway (Composio)? Never fails the job."""
    ck = os.environ.get("CK")
    if not ck:
        log("COMPOSIO: no key, skipped")
        return
    url = "https://connect.composio.dev/mcp"
    h = {"Authorization": f"Bearer {ck}", "Content-Type": "application/json",
         "Accept": "application/json, text/event-stream"}
    s = requests.Session()
    try:
        r = s.post(url, headers=h, json={"jsonrpc": "2.0", "id": 1,
                                        "method": "initialize",
                                        "params": {"protocolVersion": "2024-11-05",
                                                   "capabilities": {},
                                                   "clientInfo": {"name": "pipeline", "version": "1"}}},
                   timeout=90)
        sid = r.headers.get("mcp-session-id")
        if sid:
            h["mcp-session-id"] = sid
        s.post(url, headers=h, json={"jsonrpc": "2.0", "method": "notifications/initialized"}, timeout=30)

        def blobs(t):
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

        def call(name, args, mid):
            r = s.post(url, headers=h, json={"jsonrpc": "2.0", "id": mid, "method": "tools/call",
                                             "params": {"name": name, "arguments": args}}, timeout=200)
            for b in blobs(r.text):
                if b.get("id") == mid:
                    for c in ((b.get("result") or {}).get("content") or []):
                        if c.get("type") == "text":
                            return c.get("text", "")
            return ""

        out = call("COMPOSIO_SEARCH_TOOLS",
                   {"query": "google drive upload file into folder", "session": {"generate_id": True}}, 2)
        log("COMPOSIO search:", out[:1500])
        out2 = call("COMPOSIO_MANAGE_CONNECTIONS",
                    {"toolkits": ["googledrive", "google_drive", "elevenlabs"]}, 3)
        log("COMPOSIO connections:", out2[:1200])
    except Exception as e:
        log("COMPOSIO probe failed:", str(e)[:200])


def main():
    text = open(SCRIPT_PATH, encoding="utf-8").read().strip()
    log("script chars:", len(text), "| voice:", VOICE_ID, "| keys:", len(KEYS))
    if not KEYS:
        log("FATAL: no ELEVEN_KEY_1/2 secret")
        return 1

    # 1. which models does this account actually expose?
    try:
        m = requests.get(f"{API}/models", headers={"xi-api-key": KEYS[0]}, timeout=90)
        if m.status_code == 200:
            log("models:", [x.get("model_id") for x in m.json()])
        else:
            log("models HTTP", m.status_code, m.text[:200])
    except Exception as e:
        log("models probe failed:", e)

    # 2. TTS with model + voice fallbacks
    resp = None
    used_model = used_voice = used_key = None
    voices = [VOICE_ID]
    for key in KEYS:
        for model in MODELS:
            body_text = strip_tags(text) if model == "eleven_multilingual_v2" else text
            for voice in voices:
                r = tts(key, voice, model, body_text)
                if r.status_code == 200 and len(r.content) > 20000:
                    resp, used_model, used_voice, used_key = r, model, voice, key
                    break
                if r.status_code in (400, 404, 422) and voice == VOICE_ID:
                    newv = resolve_voice(key)
                    if newv and newv not in voices:
                        voices.append(newv)
            if resp:
                break
        if resp:
            break

    if not resp:
        log("FATAL: every model/voice/key combination failed")
        return 1

    open("audio.mp3", "wb").write(resp.content)
    dur = duration("audio.mp3")
    hist = resp.headers.get("history-item-id") or resp.headers.get("x-history-item-id")
    meta = {
        "voice_id": used_voice,
        "model_id": used_model,
        "history_item_id": hist,
        "duration_sec": dur,
        "account_used": "ELEVEN_KEY_1" if used_key == KEYS[0] else "ELEVEN_KEY_2",
        "slug": "day-01-sql-injection-sqlmap",
        "chars": len(text),
        "bytes": len(resp.content),
        "output_format": "mp3_44100_128",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    json.dump(meta, open("voice-meta.json", "w"), indent=2)
    log("SAVED audio.mp3", len(resp.content), "bytes |", dur, "sec")
    log("VOICE-META:", json.dumps(meta))

    composio_probe()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
