import os, re, sys, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
SITE, BASE = sys.argv[1], "http://localhost:8765"
ATTR = re.compile(r"""\b(?:href|src|data-src|poster)\s*=\s*["']([^"']+)["']""", re.I)
SRCSET = re.compile(r"""srcset\s*=\s*["']([^"']+)["']""", re.I)
CSSURL = re.compile(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""")
seen, bad, n = set(), [], 0

def check(u, frm):
    global n
    p = urllib.parse.urlsplit(u)
    if p.scheme not in ("http", "https") or p.netloc != "localhost:8765":
        return
    key = p.scheme + "://" + p.netloc + p.path
    if key in seen:
        return
    seen.add(key)
    n += 1
    try:
        with urllib.request.urlopen(key, timeout=20) as r:
            body = r.read()
            if key.endswith(".css"):
                for m in CSSURL.findall(body.decode("utf-8", "replace")):
                    if not m.startswith("data:"):
                        check(urllib.parse.urljoin(key, m), key)
    except Exception as e:
        bad.append((str(e)[:30], urllib.parse.unquote(key), urllib.parse.unquote(frm)))

for root, _, files in os.walk(SITE):
    for f in files:
        if not f.endswith(".html"):
            continue
        rel = os.path.relpath(os.path.join(root, f), SITE).replace("\\", "/")
        page = BASE + "/" + urllib.parse.quote(rel[:-10] if rel.endswith("index.html") else rel)
        if rel == "404.html":
            page = BASE + "/x/y/"
        t = open(os.path.join(root, f), encoding="utf-8").read()
        refs = ATTR.findall(t)
        for s in SRCSET.findall(t):
            refs += [c.strip().split(" ")[0] for c in s.split(",") if c.strip()]
        refs += CSSURL.findall(t)
        check(page, "-")
        for r in refs:
            r = r.replace("&#038;", "&").replace("&amp;", "&")
            if r.startswith(("#", "mailto:", "tel:", "teL:", "data:", "javascript:")):
                continue
            check(urllib.parse.urljoin(page, r), page)

print("checked", n)
for b in bad:
    print(*b)
