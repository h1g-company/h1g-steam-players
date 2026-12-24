import json, re, time
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlencode, quote
from html import unescape

def get(url):
    with urlopen(Request(url, headers={"User-Agent":"H1G-MetadataSync/1.0"}), timeout=20) as r:
        return json.load(r)

p=Path("wiki-metadata.json")
m=json.loads(p.read_text(encoding="utf-8"))
games=json.loads(Path("games.json").read_text(encoding="utf-8"))
ios=get("https://raw.githubusercontent.com/h1g-company/h1g-ios-salesrank/main/mapping.json")
slugs={g["wiki"] for g in games}
for v in ios.values():
    slugs.update(v if isinstance(v,list) else [v])
failed=[]
for slug in sorted(slugs):
    if not isinstance(slug,str) or not re.fullmatch(r"[A-Za-z0-9_-]+",slug): continue
    old=m.get(slug,{})
    if old.get("title") and old.get("image"): continue
    try:
        base="https://h1g.jp/"+quote(slug)+"/api.php?"
        def api(**kw): return get(base+urlencode(dict(format="json",formatversion=2,**kw)))
        site=api(action="query",meta="siteinfo",siprop="general")["query"]["general"]
        title=re.sub(r"攻略(?:Wiki|ウィキ).*$","",site.get("sitename",""),flags=re.I).strip(" -｜|")
        pages=api(action="query",titles="File:"+slug+"_pk.webp",prop="imageinfo",iiprop="url")["query"]["pages"]
        image=next((x["imageinfo"][0]["url"] for x in pages if x.get("imageinfo")),"")
        new=dict(old)
        if not old.get("title") and title and title.lower() not in ("mediawiki","ヘイグ",slug.lower()): new["title"]=unescape(title)
        if not old.get("image"):
            prefix="https://images.h1g.jp/images/"+slug+"/"
            legacy="https://da9v1g7imu10q.cloudfront.net/images/"+slug+"/"
            if image.startswith(prefix): new["image"]=image
            elif image.startswith(legacy): new["image"]=prefix+image[len(legacy):]
        if new!=old: m[slug]=new
        print(slug, "OK" if new.get("title") and new.get("image") else "INCOMPLETE")
        if not (new.get("title") and new.get("image")): failed.append(slug)
    except Exception as e:
        failed.append(slug)
        print(slug,"ERROR",str(e))
    time.sleep(2)
p.write_text(json.dumps(m,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")

if failed:
    raise SystemExit("Unresolved metadata: "+", ".join(failed))
