"""Turn the raw WordPress crawl into a static GitHub Pages site.

usage: python transform.py <raw_dir> <out_dir>
"""
import os, re, sys, shutil, posixpath, urllib.parse

sys.stdout.reconfigure(encoding="utf-8")
RAW, OUT = sys.argv[1], sys.argv[2]
HOST_RE = r"(?:https?:)?//(?:www\.)?renetamincheva\.com"
CONTACT_EMAIL = "renetamincheva1@gmail.com"


def lp(p):  # long-path-safe absolute path on Windows
    p = os.path.abspath(p)
    return p if p.startswith("\\\\?\\") else "\\\\?\\" + p


def exists_local(dpath):
    """dpath: decoded URL path like /wp-content/x.css or /за-мен/"""
    rel = dpath.strip("/")
    if dpath.endswith("/") or not rel or "." not in rel.rsplit("/", 1)[-1]:
        f = os.path.join(RAW, *(rel.split("/") if rel else []), "index.html")
    else:
        f = os.path.join(RAW, *rel.split("/"))
    return os.path.isfile(lp(f))


def enc(path):
    q = urllib.parse.quote(path, safe="/.-_~%")
    return re.sub(r"%[0-9A-F]{2}", lambda m: m.group(0).lower(), q)


def make_rewriter(page_dir, root_relative):
    """page_dir: decoded URL dir of the page/css ('/a/b/')."""
    def rw(url):
        raw = url
        u = url.replace("&#038;", "&").replace("&amp;", "&")
        m = re.match(HOST_RE + r"(.*)$", u)
        if m:
            u = m.group(1) or "/"
        elif not u.startswith("/") or u.startswith("//"):
            return raw  # relative or external: leave alone
        p = urllib.parse.urlsplit(u)
        dpath = urllib.parse.unquote(p.path or "/")
        if not exists_local(dpath):
            return raw
        is_dir = dpath.endswith("/") or "." not in dpath.rstrip("/").rsplit("/", 1)[-1]
        if is_dir and not dpath.endswith("/"):
            dpath += "/"
        if root_relative:
            out = dpath
        else:
            out = posixpath.relpath(dpath, page_dir)
            if is_dir:
                out = "./" if out == "." else out + "/"
        out = enc(out)
        if p.fragment:
            out = ("" if out == "./" and False else out) + "#" + p.fragment
        return out
    return rw


ATTR = re.compile(r"""(\b(?:href|src|data-src|action|poster)\s*=\s*)(["'])([^"']*)\2""", re.I)
SRCSET = re.compile(r"""(\bsrcset\s*=\s*)(["'])([^"']*)\2""", re.I)
CSSURL = re.compile(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)""")
ESC = re.compile(r"https?:\\/\\/(?:www\\.)?renetamincheva\.com(\\/[^\"'\s]*)")

HEAD_JUNK = [
    r"<link rel=['\"]https://api\.w\.org/['\"][^>]*>\s*",
    r"<link rel=\"EditURI\"[^>]*>\s*",
    r"<link rel=\"wlwmanifest\"[^>]*>\s*",
    r"<meta name=\"generator\" content=\"WordPress[^>]*>\s*",
    r"<link rel=['\"]shortlink['\"][^>]*>\s*",
    r"<link rel=\"alternate\" type=\"(?:application/json|text/xml)\+oembed\"[^>]*>\s*",
    r"<link rel=\"alternate\" type=\"application/rss\+xml\"[^>]*>\s*",
    r"<link rel=['\"]dns-prefetch['\"] href=['\"]//s\.w\.org['\"][^>]*>\s*",
    r"<link rel=\"pingback\"[^>]*>\s*",
]

STATIC_JS = r"""<script>
/* static replacements for WordPress features */
(function(){
  /* contact form -> FormSubmit (same look and messages as Contact Form 7) */
  document.querySelectorAll('form.wpcf7-form').forEach(function(f){
    var out = f.querySelector('.wpcf7-response-output');
    function show(msg, cls){
      out.className = 'wpcf7-response-output ' + cls; out.textContent = msg; out.style.display = 'block';
    }
    f.addEventListener('submit', function(e){
      e.preventDefault();
      f.querySelectorAll('.wpcf7-not-valid-tip').forEach(function(t){ t.remove(); });
      var bad = false;
      f.querySelectorAll('[aria-required="true"]').forEach(function(i){
        var ok = i.value.trim() !== '' && (i.type !== 'email' || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(i.value));
        i.setAttribute('aria-invalid', ok ? 'false' : 'true');
        if (!ok) { bad = true; var t = document.createElement('span'); t.className = 'wpcf7-not-valid-tip';
          t.textContent = i.value.trim() === '' ? 'The field is required.' : 'The e-mail address entered is invalid.';
          i.parentNode.appendChild(t); }
      });
      if (bad) { show('One or more fields have an error. Please check and try again.', 'wpcf7-validation-errors'); return; }
      var btn = f.querySelector('.wpcf7-submit'); btn.disabled = true;
      fetch(f.getAttribute('data-endpoint'), { method: 'POST', headers: { 'Accept': 'application/json' }, body: new FormData(f) })
        .then(function(r){ return r.json().then(function(j){ if (!r.ok || String(j.success) === 'false') throw j; }); })
        .then(function(){ f.reset(); show('Thank you for your message. It has been sent.', 'wpcf7-mail-sent-ok'); })
        .catch(function(){ show('There was an error trying to send your message. Please try again later.', 'wpcf7-mail-sent-ng'); })
        .then(function(){ btn.disabled = false; });
    });
  });
})();
</script>
"""


def fix_html(text, page_dir, root_relative):
    for pat in HEAD_JUNK:
        text = re.sub(pat, "", text)
    # emoji loader (inline script + style) – browsers render emoji natively
    text = re.sub(r"<script type=\"text/javascript\">\s*window\._wpemojiSettings.*?</script>\s*", "", text, flags=re.S)
    text = re.sub(r"<style type=\"text/css\">\s*img\.wp-smiley.*?</style>\s*", "", text, flags=re.S)
    # Contact Form 7 scripts -> replaced by STATIC_JS
    text = re.sub(r"<script type='text/javascript'>\s*/\* <!\[CDATA\[ \*/\s*var wpcf7 = .*?</script>\s*", "", text, flags=re.S)
    text = re.sub(r"<script type='text/javascript' src='[^']*contact-form-7/includes/js/scripts\.js[^']*'></script>\s*", "", text)
    text = re.sub(r"<script type='text/javascript' src='[^']*wp-embed\.min\.js[^']*'></script>\s*", "", text)
    text = re.sub(r"<script type='text/javascript' src='[^']*comment-reply\.min\.js[^']*'></script>\s*", "", text)
    # comments: drop form, comments area and "Leave a comment" links
    text = re.sub(r"<div id=\"respond\" class=\"comment-respond\">.*?</div><!-- #respond -->", "", text, flags=re.S)
    text = re.sub(r"<div id=\"comments\" class=\"comments-area\">.*?</div><!-- #comments -->", "", text, flags=re.S)
    text = re.sub(r"<span class=\"comments-link\">.*?</span>(?=\s*</footer>|\s*<span|\s*</div>)", "", text, flags=re.S)
    # search form -> static search page (/search/?s=...)
    search_rel = "/search/" if root_relative else posixpath.relpath("/search/", page_dir) + "/"
    text = re.sub(r"(<form action=\")[^\"]*(\" class=\"searchform\")", lambda m: m.group(1) + enc(search_rel) + m.group(2), text)
    # contact form
    text = re.sub(r"<div style=\"display: none;\">\s*<input type=\"hidden\" name=\"_wpcf7\".*?</div>\s*",
                  '<div style="display: none;">\n<input type="hidden" name="_subject" value="Ново съобщение от renetamincheva.com" />\n'
                  '<input type="hidden" name="_template" value="table" />\n<input type="text" name="_honey" value="" tabindex="-1" autocomplete="off" />\n</div>\n',
                  text, flags=re.S)
    text = re.sub(r"<form action=\"[^\"]*#wpcf7-[^\"]*\" method=\"post\" class=\"wpcf7-form\"",
                  f"<form action=\"https://formsubmit.co/{CONTACT_EMAIL}\" data-endpoint=\"https://formsubmit.co/ajax/{CONTACT_EMAIL}\" method=\"post\" class=\"wpcf7-form\"",
                  text)

    # protect canonical (stays absolute for SEO)
    canon = {}
    def keep(m):
        k = f"@@CANON{len(canon)}@@"; canon[k] = m.group(0); return k
    text = re.sub(r"<link rel=\"canonical\"[^>]*>", keep, text)

    rw = make_rewriter(page_dir, root_relative)
    text = ATTR.sub(lambda m: m.group(1) + m.group(2) + rw(m.group(3)) + m.group(2), text)
    text = SRCSET.sub(lambda m: m.group(1) + m.group(2) + ", ".join(
        " ".join([rw(c.strip().split(" ")[0])] + c.strip().split(" ")[1:]) for c in m.group(3).split(",") if c.strip()
    ) + m.group(2), text)
    text = CSSURL.sub(lambda m: "url(" + m.group(1) + rw(m.group(2)) + m.group(1) + ")", text)
    text = ESC.sub(lambda m: rw("https://renetamincheva.com" + m.group(1).replace("\\/", "/")).replace("/", "\\/"), text)
    for k, v in canon.items():
        text = text.replace(k, v)
    if "wpcf7-form" in text:
        text = text.replace("</body>", STATIC_JS + "</body>", 1)
    return text


SEARCH_JS = r"""<script>
/* static site search: reads ../search-index.json */
(function(){
  var q = (new URLSearchParams(location.search).get('s') || '').trim();
  var box = document.getElementById('search-results');
  document.querySelectorAll('input[name="s"]').forEach(function(i){ i.value = q; });
  function esc(s){ return s.replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  function reEsc(s){ return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  if (!q) { box.innerHTML = '<p>Въведете дума или израз в полето за търсене.</p>'; return; }
  document.title = 'Търсене: ' + q + ' - Начало';
  fetch('../search-index.json').then(function(r){ return r.json(); }).then(function(items){
    var words = q.toLowerCase().split(/\s+/).filter(Boolean);
    var hits = [];
    items.forEach(function(it){
      var t = it.title.toLowerCase(), b = it.text.toLowerCase(), score = 0, ok = true;
      words.forEach(function(w){
        var inT = t.indexOf(w) >= 0, n = b.split(w).length - 1;
        if (!inT && !n) ok = false;
        score += (inT ? 20 : 0) + n;
      });
      if (ok) hits.push({ it: it, score: score });
    });
    hits.sort(function(a, b){ return b.score - a.score; });
    var hl = new RegExp('(' + words.map(reEsc).join('|') + ')', 'giu');
    var html = '<p class="search-summary"><strong>Резултати от търсенето за „' + esc(q) + '“:</strong> ' + hits.length + '</p>';
    if (!hits.length) html += '<p>Няма намерени резултати. Опитайте с друга дума.</p>';
    hits.forEach(function(h){
      var it = h.it, b = it.text, pos = b.toLowerCase().indexOf(words[0]);
      var start = Math.max(0, pos - 120), snip = b.slice(start, start + 300);
      snip = (start > 0 ? '…' : '') + esc(snip) + (start + 300 < b.length ? '…' : '');
      var url = '../' + it.url;
      html += '<article class="post type-post hentry"><div class="content-wrapper"><div class="entry-content no-image"><div class=""><div class="blog-header">'
        + (it.cat ? '<header class="entry-header no-image"><div class="entry-meta"><i class="fa fa-tag" aria-hidden="true"></i> <span class="cat-links">' + esc(it.cat) + '</span></div></header>' : '')
        + '<div class="entry-header-title"><h2 class="entry-title"><a href="' + url + '" rel="bookmark">' + esc(it.title).replace(hl, '<mark>$1</mark>') + '</a></h2></div></div></div>'
        + '<p>' + snip.replace(hl, '<mark>$1</mark>') + '<br /><a href="' + url + '" class="more-link btn btn-primary">Вижте Повече</a></p>'
        + (it.date ? '<footer class="entry-footer"><i class="fa fa-calendar-check-o" aria-hidden="true"></i> <span class="posted-on">' + esc(it.date) + '</span></footer>' : '')
        + '</div></div></article>';
    });
    box.innerHTML = html;
  }).catch(function(){ box.innerHTML = '<p>Търсенето не можа да се зареди.</p>'; });
})();
</script>
"""


def strip_tags(h):
    import html as _html
    h = re.sub(r"<(script|style|noscript|nav|form)\b.*?</\1>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", _html.unescape(h)).strip()


def build_search():
    import html as _html, json
    items = []
    for root, dirs, files in os.walk(RAW):
        if "index.html" not in files:
            continue
        r = os.path.relpath(root, RAW).replace("\\", "/")
        if r == "." or r.startswith(("author", "category", "blog", "wp-")) or "/page/" in "/" + r + "/":
            continue
        s = open(os.path.join(root, "index.html"), encoding="utf-8").read()
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        title = _html.unescape(m.group(1)).rsplit(" - Начало", 1)[0].strip() if m else r
        i, j = s.find('<main id="main"'), s.find("</main>")
        if i < 0 or j < i:  # page-builder template (e.g. За мен): content sits between header and footer
            i = s.find('class="panel-layout"')
            i = s.rfind("<", 0, i) if i >= 0 else s.find("<body")
            j = s.find('<footer class="site-footer"')
        body = s[i:j]
        body = re.sub(r"<header class=\"entry-header.*?</header>", " ", body, flags=re.S)  # category/meta line
        body = re.sub(r"<footer class=\"entry-footer.*?</footer>", " ", body, flags=re.S)
        body = re.sub(r"<h([12]) class=\"(?:entry|page)-title\".*?</h\1>", " ", body, flags=re.S)
        body = re.sub(r"<div class='breadcrumbs.*?</div></div>", " ", body, flags=re.S)
        cat = re.search(r"<span class=\"cat-links\">(.*?)</span>", s, re.S)
        date = re.search(r"<time class=\"entry-date published\"[^>]*>(.*?)</time>", s)
        text = strip_tags(body)  # may be empty (e.g. Контакти = only the form); title still searchable
        items.append({"url": enc(r + "/"), "title": title, "cat": strip_tags(cat.group(1)) if cat else "",
                      "date": date.group(1) if date else "", "text": text})
    with open(lp(os.path.join(OUT, "search-index.json")), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, separators=(",", ":"))

    # search page = blog page layout (same folder depth, so relative links stay valid)
    t = open(lp(os.path.join(OUT, "blog", "index.html")), encoding="utf-8").read()
    t = t.replace("<title>Блог - Начало</title>", "<title>Търсене - Начало</title>")
    t = re.sub(r"<link rel=\"(?:canonical|next|prev)\"[^>]*>\s*", "", t)
    t = re.sub(r"<meta property=\"og:[^>]*>\s*", "", t)
    t = re.sub(r"<script type=\"application/ld\+json\".*?</script>\s*", "", t, flags=re.S)
    t = re.sub(r"<meta name=\"(robots|googlebot|bingbot)\"[^>]*>", "", t)
    t = t.replace("<head>", "<head>\n<meta name=\"robots\" content=\"noindex, follow\" />", 1)
    t = t.replace('<h1 class="page-title">Блог</h1>', '<h1 class="page-title">Търсене</h1>')
    t = re.sub(r"(<div id='portfolio-web-breadcrumbs'>.*?</span>) &gt; .*?(</div></div>)",
               r'\1 &gt; <span class="post post-page current-item">Търсене</span>\2', t, count=1, flags=re.S)
    t = re.sub(r"(<main id=\"main\" class=\"site-main\" role=\"main\">).*?(</main><!-- #main -->)",
               lambda m: m.group(1) + '\n<div id="search-results"><noscript>За търсенето е нужен JavaScript.</noscript></div>\n' + m.group(2),
               t, count=1, flags=re.S)
    t = t.replace("</head>", "<style>#search-results mark{background:#fff3a8;padding:0 2px}#search-results .search-summary{margin-bottom:30px}</style>\n</head>", 1)
    t = t.replace("</body>", SEARCH_JS + "</body>", 1)
    os.makedirs(lp(os.path.join(OUT, "search")), exist_ok=True)
    with open(lp(os.path.join(OUT, "search", "index.html")), "w", encoding="utf-8", newline="") as f:
        f.write(t)
    print("search index:", len(items), "entries")

    # 404 page (live WordPress returned an empty body): search-page layout, message instead of results.
    # Served at any depth, so turn the page's "../" links (it lives one level deep) into root-relative ones.
    n = t.replace("<title>Търсене - Начало</title>", "<title>Страницата не е намерена - Начало</title>")
    n = n.replace('<h1 class="page-title">Търсене</h1>', '<h1 class="page-title">Страницата не е намерена</h1>')
    n = n.replace('current-item">Търсене</span>', 'current-item">404</span>')
    n = n.replace(SEARCH_JS, "")
    n = n.replace('<div id="search-results"><noscript>За търсенето е нужен JavaScript.</noscript></div>',
                  '<div id="search-results"><p>Страницата, която търсите, не съществува или е преместена.</p>'
                  '<p>Опитайте с търсачката вдясно или се върнете към <a href="/">началната страница</a>.</p>'
                  '<p><a href="/" class="more-link btn btn-primary">Към началото</a></p></div>')
    n = re.sub(r"""((?:href|src|action)=["'])\.\./""", r"\1/", n)
    n = re.sub(r"""(srcset=["'][^"']*)""", lambda m: re.sub(r"(^|, )(srcset=[\"'])?\.\./", lambda k: k.group(1) + (k.group(2) or "") + "/", m.group(1)), n)
    n = re.sub(r"url\((['\"]?)\.\./", r"url(\1/", n)
    with open(lp(os.path.join(OUT, "404.html")), "w", encoding="utf-8", newline="") as f:
        f.write(n)


def main():
    if os.path.isdir(lp(OUT)):
        shutil.rmtree(lp(OUT))
    stats = {"html": 0, "css": 0, "other": 0}
    for root, dirs, files in os.walk(RAW):
        rel_root = os.path.relpath(root, RAW).replace("\\", "/")
        rel_root = "" if rel_root == "." else rel_root
        for fn in files:
            src = os.path.join(root, fn)
            rel = (rel_root + "/" + fn).lstrip("/")
            dst = lp(os.path.join(OUT, *rel.split("/")))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if fn.endswith(".html"):
                is404 = rel == "404.html"
                page_dir = "/" + (rel_root + "/" if rel_root else "")
                with open(src, encoding="utf-8") as f:
                    t = fix_html(f.read(), page_dir, root_relative=is404)
                with open(dst, "w", encoding="utf-8", newline="") as f:
                    f.write(t)
                stats["html"] += 1
            elif fn.endswith(".css"):
                with open(src, encoding="utf-8", errors="surrogateescape") as f:
                    t = f.read()
                rw = make_rewriter("/" + rel_root + "/", False)
                t = CSSURL.sub(lambda m: "url(" + m.group(1) + rw(m.group(2)) + m.group(1) + ")", t)
                with open(dst, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
                    f.write(t)
                stats["css"] += 1
            else:
                shutil.copyfile(src, dst)
                stats["other"] += 1
    for name, body in [("CNAME", "renetamincheva.com\n"), (".nojekyll", "")]:
        with open(lp(os.path.join(OUT, name)), "w", encoding="utf-8") as f:
            f.write(body)
    with open(lp(os.path.join(OUT, "robots.txt")), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: https://renetamincheva.com/sitemap.xml\n")
    pages = []
    for root, dirs, files in os.walk(RAW):
        if "index.html" in files:
            r = os.path.relpath(root, RAW).replace("\\", "/")
            if "/page/" in "/" + r + "/" or r.startswith("author"):
                continue
            pages.append("/" if r == "." else "/" + r + "/")
    with open(lp(os.path.join(OUT, "sitemap.xml")), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for p in sorted(pages):
            f.write(f"  <url><loc>https://renetamincheva.com{enc(p)}</loc></url>\n")
        f.write("</urlset>\n")
    print(stats, "sitemap pages:", len(pages))
    build_search()


main()
