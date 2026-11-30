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
for q in ["elevenlabs text to speech","connector"]:
    out=call("COMPOSIO_SEARCH_TOOLS",{"query":q,"limit":4})
    print("\n=========",q)
    try:
        j=json.loads(out)["data"]
        for r in j.get("results",[]):
            print("  toolkits:", r.get("toolkits"))
            print("  tools:", r.get("primary_tool_slugs"), "|", r.get("related_tool_slugs"))
        for st in j.get("toolkit_connection_statuses",[]):
            print("  CONN:", st.get("toolkit"), "active=", st.get("has_active_connection"), [a.get("id") for a in (st.get("accounts") or [])])
    except Exception:
        print(out[:1200])
