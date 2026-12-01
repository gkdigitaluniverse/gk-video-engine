"""Role 4 PUBLISH - GK HACKTER (payload-driven, any episode).

Runs on GitHub Actions (network/API stage). Reads pipeline/publish-payload.json
and publishes the final MP4 to YouTube (Buffer GraphQL), Instagram Reels
(Instagram Graph via Composio) and Facebook video (Graph via Composio).

Prints a machine-readable SUMMARY_JSON line at the end.
"""
import json
import os
import sys
import time

import requests

CK = os.environ["CK"]
MCP = "https://connect.composio.dev/mcp"
HDRS = {
    "Authorization": f"Bearer {CK}",
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}

HERE = os.path.dirname(os.path.abspath(__file__))
PAYLOAD = json.load(open(os.path.join(HERE, "publish-payload.json"), encoding="utf-8"))
VURL = PAYLOAD["video_url"]
SLUG = PAYLOAD["slug"]

session = requests.Session()


def _parse(text):
    out = []
    for line in text.splitlines():
        if line.startswith("data:"):
            try:
                out.append(json.loads(line[5:].strip()))
            except Exception:
                pass
    return out


def connect():
    r = session.post(
        MCP,
        headers=HDRS,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "gk-publish", "version": "1"},
            },
        },
        timeout=60,
    )
    sid = r.headers.get("Mcp-Session-Id") or r.headers.get("mcp-session-id")
    h = dict(HDRS)
    if sid:
        h["Mcp-Session-Id"] = sid
    session.post(
        MCP,
        headers=h,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        timeout=30,
    )
    return h


H = connect()
_rid = [4000]


def call(name, args, to=300):
    _rid[0] += 1
    rid = _rid[0]
    r = session.post(
        MCP,
        headers=H,
        json={"jsonrpc": "2.0", "id": rid, "method": "tools/call",
              "params": {"name": name, "arguments": args}},
        timeout=to,
    )
    r.encoding = "utf-8"
    for m in _parse(r.text):
        if m.get("id") == rid:
            return m
    return {"raw": r.text[:400]}


def txt(m):
    return "".join(c.get("text", "") for c in (m.get("result") or {}).get("content", []))


def tool(label, slug, args, to=300):
    m = call("COMPOSIO_MULTI_EXECUTE_TOOL",
             {"tools": [{"tool_slug": slug, "arguments": args}], "memory": {}}, to)
    t = txt(m)
    ok = '"error_count":0' in t
    print(f"\n##### {label} -> {'PASS' if ok else 'FAIL'} #####")
    print(t[:1500])
    data = None
    try:
        data = json.loads(t)["data"]["results"][0]["response"]["data"]
    except Exception:
        pass
    return data, ok, t


def gql(label, query, variables=None, to=300):
    body = {"query": query}
    if variables:
        body["variables"] = variables
    m = call("COMPOSIO_PROXY_EXECUTE",
             {"toolkit_slug": "buffer", "endpoint": "", "method": "POST", "body": body}, to)
    t = txt(m)
    try:
        d = json.loads(t).get("data", {}).get("data", {})
        print(f"\n##### {label} #####")
        print(json.dumps(d, ensure_ascii=False)[:900])
        return d
    except Exception:
        print(f"\n##### {label} RAW #####")
        print(t[:900])
        return None


def preflight(url):
    for _ in range(4):
        try:
            r = session.get(url, stream=True, timeout=60,
                            headers={"Range": "bytes=0-1023"})
            code = r.status_code
            r.close()
            print(f"PREFLIGHT {url} -> HTTP {code}")
            if code in (200, 206):
                return True
        except Exception as e:
            print("PREFLIGHT error:", e)
        time.sleep(15)
    return False


MUT = """
mutation CreatePost($input: CreatePostInput!) {
  createPost(input: $input) {
    __typename
    ... on PostActionSuccess { post { id text } }
    ... on MutationError { message }
  }
}
"""

summary = {
    "slug": SLUG,
    "video_url": VURL,
    "run_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "platforms": {},
}

print(f"SLUG: {SLUG}")
print(f"VIDEO: {VURL}")

if not preflight(VURL):
    print("ABORT: public video URL not fetchable - nothing published.")
    print("SUMMARY_JSON " + json.dumps(summary, ensure_ascii=False))
    sys.exit(1)

# ---------------- 1. YouTube (Buffer GraphQL) ----------------
yt = PAYLOAD["youtube"]


def yt_input(with_extras=True):
    meta = {
        "title": yt["title"],
        "categoryId": yt["category_id"],
        "privacy": yt.get("privacy", "public"),
        "madeForKids": bool(yt.get("made_for_kids", False)),
        "notifySubscribers": bool(yt.get("notify_subscribers", True)),
    }
    if with_extras:
        if yt.get("tags"):
            meta["tags"] = yt["tags"]
        if yt.get("thumbnail_url"):
            meta["thumbnailUrl"] = yt["thumbnail_url"]
        if yt.get("contains_synthetic_media"):
            meta["containsSyntheticMedia"] = True
    return {
        "channelId": yt["channel_id"],
        "text": yt["description"],
        "assets": [{"video": {"url": VURL}}],
        "metadata": {"youtube": meta},
        "mode": PAYLOAD.get("mode", "shareNow"),
        "schedulingType": "automatic",
        "needsApproval": False,
    }


d = gql("1 YOUTUBE via Buffer (tags + thumbnail)", MUT, {"input": yt_input(True)})
node = ((d or {}).get("data") or {}).get("createPost") or {}
if node.get("__typename") != "PostActionSuccess":
    print("Retrying YouTube post with base fields only (extras rejected)")
    d = gql("1b YOUTUBE via Buffer (base fields)", MUT, {"input": yt_input(False)})
    node = ((d or {}).get("data") or {}).get("createPost") or {}
if node.get("__typename") == "PostActionSuccess":
    pid = node["post"]["id"]
    summary["platforms"]["youtube"] = {
        "status": "PUBLISHED",
        "buffer_post_id": pid,
        "url": f"https://www.youtube.com/@gkhackter",
        "note": "Buffer post created; YouTube video id resolves in Buffer",
    }
else:
    summary["platforms"]["youtube"] = {"status": "FAIL",
                                       "detail": json.dumps(node, ensure_ascii=False)[:400]}

# ---------------- 2. Instagram Reel ----------------
ig = PAYLOAD["instagram"]
cap = ig["caption"]
data, ok, raw = tool("2 IG reel container", "INSTAGRAM_POST_IG_USER_MEDIA", {
    "ig_user_id": ig["ig_user_id"],
    "media_type": "REELS",
    "video_url": VURL,
    "caption": cap,
}, to=300)
cid = None
try:
    cid = data["id"]
except Exception:
    pass
print("IG container:", cid)

if cid:
    data2, ok2, raw2 = tool("3 IG publish", "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH",
                            {"ig_user_id": ig["ig_user_id"], "creation_id": cid}, to=300)
    mid = None
    try:
        mid = data2["id"]
    except Exception:
        pass
    if ok2 and mid:
        summary["platforms"]["instagram"] = {
            "status": "PUBLISHED",
            "media_id": mid,
            "container_id": cid,
            "url": "https://www.instagram.com/gkhackter/",
        }
    else:
        summary["platforms"]["instagram"] = {
            "status": "FAIL", "container_id": cid, "detail": (raw2 or "")[:400]}
else:
    summary["platforms"]["instagram"] = {"status": "FAIL", "detail": (raw or "")[:400]}

# ---------------- 3. Facebook video ----------------
fb = PAYLOAD["facebook"]
data3, ok3, raw3 = tool("4 FB video", "FACEBOOK_CREATE_VIDEO_POST", {
    "page_id": fb["page_id"],
    "title": fb["title"],
    "description": fb["description"],
    "file_url": VURL,
}, to=300)
vid = None
try:
    vid = data3["id"]
except Exception:
    pass
if ok3 and vid:
    summary["platforms"]["facebook"] = {
        "status": "PUBLISHED",
        "video_id": vid,
        "url": f"https://www.facebook.com/{vid}",
    }
else:
    summary["platforms"]["facebook"] = {"status": "FAIL", "detail": (raw3 or "")[:400]}

print("\n===== SUMMARY =====")
for k, v in summary["platforms"].items():
    print(f"{k}: {v['status']}")
print("SUMMARY_JSON " + json.dumps(summary, ensure_ascii=False))

ok_all = all(v["status"] == "PUBLISHED" for v in summary["platforms"].values())
sys.exit(0 if ok_all else 2)
