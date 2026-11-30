import os, json, requests
K=os.environ["CK"]; URL="https://connect.composio.dev/mcp"
H={"Authorization":f"Bearer {K}","Content-Type":"application/json","Accept":"application/json, text/event-stream"}
s=requests.Session()
def blobs(t):
    out=[]
    for line in t.splitlines():
        line=line.strip()
        if line.startswith("data:"):
            try: out.append(json.loads(line[5:].strip()))
            except Exception: pass
    if not out:
        try: out.append(json.loads(t))
        except Exception: pass
    return out
def init():
    r=s.post(URL,headers=H,json={"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"p","version":"1"}}},timeout=90)
    sid=r.headers.get("mcp-session-id")
    if sid: H["mcp-session-id"]=sid
    s.post(URL,headers=H,json={"jsonrpc":"2.0","method":"notifications/initialized"},timeout=30)
M=[10]
def call(name,args):
    M[0]+=1; my=M[0]
    r=s.post(URL,headers=H,json={"jsonrpc":"2.0","id":my,"method":"tools/call","params":{"name":name,"arguments":args}},timeout=280)
    for b in blobs(r.text):
        if b.get("id")==my:
            for c in ((b.get("result") or {}).get("content") or []):
                if c.get("type")=="text": return c.get("text","")
    return ""
init()
seen={}
for q in ["youtube upload video","instagram publish reel","facebook page publish video",
          "elevenlabs text to speech","buffer schedule post"]:
    out=call("COMPOSIO_SEARCH_TOOLS",{"query":q,"limit":3})
    try:
        j=json.loads(out)["data"]
        for st in j.get("toolkit_connection_statuses",[]):
            tk=st.get("toolkit")
            seen[tk]=(st.get("has_active_connection"), [a.get("id") for a in (st.get("accounts") or [])])
    except Exception:
        pass
print("=== ALL TOOLKITS SEEN ===")
for k,v in sorted(seen.items()):
    print(f"  {k:18} active={v[0]}  accounts={v[1]}")
