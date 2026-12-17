"""Mirror renetamincheva.com into a static folder.

usage: python mirror.py <out_dir>
Pass 1: crawl pages + assets as-is (raw/ copy kept untouched).
"""
import os, re, sys, json, time, urllib.parse, urllib.request
from collections import deque

sys.stdout.reconfigure(encoding="utf-8")
HOST = "renetamincheva.com"
BASE = f"https://{HOST}"
OUT = sys.argv[1]
RAW = os.path.join(OUT, "raw")
UA = "Mozilla/5.0 (static-mirror)"

SKIP = re.compile(r"/(wp-admin|wp-json|xmlrpc\.php|wp-login\.php|feed|comments/feed|wp-cron\.php|trackback)(/|$|\?)|[?&](replytocom|share|p)=|/embed/?$")

def norm(url, base):
    url = url.strip().replace("&#038;", "&").replace("&amp;", "&")
    if not url or url.startswith(("#", "mailto:", "tel:", "teL:", "javascript:", "data:")):
        return None
    u = urllib.parse.urljoin(base, url)
    p = urllib.parse.urlsplit(u)
    if p.hostname not in (HOST, "www." + HOST):
        return None
    path = p.path or "/"
    # keep percent-encoding canonical (lowercase hex like WP emits)
    path = urllib.parse.quote(urllib.parse.unquote(path), safe="/")
    path = re.sub(r"%[0-9A-F]{2}", lambda m: m.group(0).lower(), path)
    return BASE + path + (("?" + p.query) if p.query and not is_asset(path) else "")

def is_asset(path):
    last = path.rstrip("/").rsplit("/", 1)[-1]
    return "." in last and not path.endswith("/") and not last.endswith((".html", ".htm", ".php"))

def local_path(url):
    p = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote(p.path)
    if is_asset(p.path):
        rel = path.lstrip("/")
    else:
        rel = path.strip("/")
        rel = (rel + "/index.html") if rel else "index.html"
    return os.path.join(RAW, *rel.split("/"))

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read(), r.geturl()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), e.read(), url
        except Exception as e:
            err = e
            time.sleep(2)
    print("FAIL", url, err)
    return 0, "", b"", url

ATTR = re.compile(r"""(?:href|src|data-src|data-lazy-src|action|poster)\s*=\s*["']([^"']+)["']""", re.I)
SRCSET = re.compile(r"""srcset\s*=\s*["']([^"']+)["']""", re.I)
CSSURL = re.compile(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)|@import\s+['"]([^'"]+)['"]""")
ESC = re.compile(r"https?:\\/\\/(?:www\.)?renetamincheva\.com(\\/[^\"'\s]*)")

def links_html(text, base):
    out = [m.group(1) for m in ATTR.finditer(text)]
    for m in SRCSET.finditer(text):
        out += [c.strip().split(" ")[0] for c in m.group(1).split(",") if c.strip()]
    out += [a or b for a, b in CSSURL.findall(text)]
    out += [BASE + m.group(1).replace("\\/", "/") for m in ESC.finditer(text)]
    return out

def main():
    seeds = [BASE + "/", BASE + "/blog/"]
    for sm in ["post-sitemap.xml", "page-sitemap.xml", "category-sitemap.xml", "author-sitemap.xml"]:
        _, _, body, _ = fetch(f"{BASE}/{sm}")
        seeds += re.findall(r"<loc>([^<]+)</loc>", body.decode("utf-8", "replace"))
    q, seen, manifest = deque(), set(), {}
    for s in seeds:
        n = norm(s, BASE)
        if n and n not in seen:
            seen.add(n); q.append(n)
    while q:
        url = q.popleft()
        if SKIP.search(url):
            continue
        status, ctype, body, final = fetch(url)
        manifest[url] = {"status": status, "type": ctype, "final": final}
        if status != 200:
            print(status, urllib.parse.unquote(url)); continue
        lp = local_path(url)
        os.makedirs(os.path.dirname(lp), exist_ok=True)
        with open(lp, "wb") as f:
            f.write(body)
        found = []
        if "html" in ctype:
            found = links_html(body.decode("utf-8", "replace"), final)
        elif "css" in ctype:
            found = [a or b for a, b in CSSURL.findall(body.decode("utf-8", "replace"))]
        for l in found:
            n = norm(l, final)
            if n and n not in seen and not SKIP.search(n):
                seen.add(n); q.append(n)
        print(len(manifest), status, urllib.parse.unquote(url)[:110])
    # theme 404 page
    status, ctype, body, _ = fetch(BASE + "/this-page-does-not-exist-404/")
    with open(os.path.join(RAW, "404.html"), "wb") as f:
        f.write(body)
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print("done", len(manifest))

main()
