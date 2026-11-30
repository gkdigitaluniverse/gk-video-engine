import os, json, requests
K=os.environ["CK"]
H={"x-api-key":K}
for name,url in [("CONNECTED","https://backend.composio.dev/api/v3/connected_accounts?limit=100"),
                 ("TOOLKITS","https://backend.composio.dev/api/v3/toolkits?limit=300")]:
    try:
        r=requests.get(url,headers=H,timeout=60)
        print("==",name,r.status_code)
        j=r.json()
        items=j.get("items") or j.get("data") or []
        if name=="CONNECTED":
            for it in items:
                tk=(it.get("toolkit") or {}).get("slug") or "?"
                print("   ", tk, "|", it.get("status"))
        else:
            print("   count:", len(items))
            print("   slugs:", ",".join(sorted({(i.get("slug") or "") for i in items}))[:1500])
    except Exception as e:
        print("ERR",name,str(e)[:160])
