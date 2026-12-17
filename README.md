# renetamincheva.com — static site

A static copy of the former WordPress site renetamincheva.com, served by GitHub Pages from the `docs/` folder.
It has 35 pages and the theme's 404 page. Every URL stays the same as on WordPress, so existing Google results and shared links keep working.

```
docs/    the website (GitHub Pages serves this folder)
tools/   scripts used to build it from the WordPress site
```

## What changed compared to WordPress

| WordPress feature | Static replacement |
|---|---|
| Contact Form 7 (homepage) | Sends through [FormSubmit](https://formsubmit.co) to renetamincheva1@gmail.com. Same look and messages. |
| Sidebar search | Built-in search page at `/search/?s=…`. It searches `docs/search-index.json` (titles and full text of all posts and pages) in the browser, and highlights matches. |
| Comments | Removed completely |
| RSS feeds, wp-json, xmlrpc, emoji script | Removed |
| Yoast sitemap | `docs/sitemap.xml` (generated) |

**Contact form, first use:** FormSubmit emails renetamincheva1@gmail.com a one-time activation link the first time
someone submits the form from the live domain. Click it, then send a second test message to confirm delivery.

## Switching the domain to GitHub Pages

1. In this repo, go to **Settings → Pages**: Source = *Deploy from a branch*, Branch = `main`, folder = `/docs`.
   The custom domain `renetamincheva.com` is set by `docs/CNAME`.
2. At the DNS provider (currently SuperHosting), replace the domain's web records:
   - `A` records for `@` → `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - `CNAME` for `www` → `<github-username>.github.io`
   - Keep the **MX** records if email runs through SuperHosting.
3. When the certificate is ready (minutes to a day), tick **Enforce HTTPS** in Settings → Pages.
4. Test the contact form (see above).
5. Only after the new site is live and checked, cancel the SuperHosting hosting plan.
   Keep the domain registration and mail if they are there.

## Editing content

Edit the HTML in `docs/` directly. If you change a post's text, rerun the rebuild below or edit `docs/search-index.json`,
so search stays accurate.

## Notes

- Two MP4 videos make up 110 MB of the site (the largest is 89 MB, under GitHub's 100 MB file limit).
- Links are relative, so the site also works at `username.github.io/repo/` before the domain is switched.
  The exception is `404.html`, whose links only work on the real domain.
- On Windows, clone with `git -c core.longpaths=true clone …`; some paths are longer than 260 characters.

## Rebuild from the WordPress site (only while it is still online)

```
python tools/mirror.py C:\tmp\rt            # crawl -> C:\tmp\rt\raw
python tools/transform.py C:\tmp\rt\raw docs
python -m http.server 8765 --directory docs # preview, then:
python tools/linkcheck.py docs
```
Use a short folder like `C:\tmp\rt` for the crawl, because Windows limits paths to 260 characters.
