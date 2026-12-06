#!/usr/bin/env python3
"""Build the public site from src/.
Usage: python3 build.py https://fictoepub.yansquared.com/   (site root, trailing slash)
Writes public/<page>, public/robots.txt, public/sitemap.xml and public/llms.txt.
public/ is what the host serves (Cloudflare Pages: build command empty, output directory `public`).

Structured data (JSON-LD) is generated here from each page's visible text, so the FAQ
markup always matches what readers see. Edit LAST_UPDATED when content changes."""
import sys, re, json, html, pathlib

LAST_UPDATED = "2026-12-06"
# First publish date of each guide (datePublished must not move when a page is edited).
PUBLISHED = {"ao3-to-kindle/": "2026-11-25", "ao3-epub-download-not-working/": "2026-11-26"}
SITE = sys.argv[1].rstrip('/') + '/'
ROOT = pathlib.Path(__file__).parent
# Sitemap <lastmod> per page. Bing distrusts sitemaps whose dates all move together, and Google only uses
# lastmod that is "consistently and verifiably accurate". A page keeps its previous date unless its <main>
# content changed; dates shown on the page (the site-wide "Last updated") and ?v= asset versions are left out
# of the comparison, so bumping LAST_UPDATED alone changes no lastmod.
import datetime as _dt
_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
def _fp(h):
    m = re.search(r"<main.*?</main>", h, re.S); t = m.group(0) if m else h
    t = re.sub(r"<time[^>]*>.*?</time>|\d{4}-\d{2}-\d{2}|\d{1,2} (?:" + _MONTHS + r") \d{4}|(?:" + _MONTHS + r") \d{1,2}, \d{4}", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)  # visible text only: markup/attribute changes (e.g. <details open>) are not content changes
    return re.sub(r"\s+", " ", re.sub(r"\?v=[\w.-]+", "", t))
_LM_PUB = ROOT / 'public'
_LM_OLD = {str(f.relative_to(_LM_PUB)).replace("\\", "/"): _fp(f.read_text(encoding="utf-8")) for f in _LM_PUB.rglob("index.html")}
_LM_PREV = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", (_LM_PUB / "sitemap.xml").read_text(encoding="utf-8"))) if (_LM_PUB / "sitemap.xml").exists() else {}
def content_date(url, base, new_html, fallback):
    # Date for JSON-LD dateModified: same rule as the sitemap, so it only moves when the visible <main> text changes.
    rel = url[len(base):] + "index.html"
    if rel in _LM_OLD and _LM_OLD[rel] == _fp(new_html):
        return _LM_PREV.get(url, fallback)
    return _dt.date.today().isoformat()
def lastmod(url, base, fallback):
    rel = url[len(base):] + "index.html"
    f = _LM_PUB / rel
    if rel in _LM_OLD and f.exists() and _LM_OLD[rel] == _fp(f.read_text(encoding="utf-8")):
        return _LM_PREV.get(url, fallback)
    return _dt.date.today().isoformat()
REPO = "https://github.com/helloyansquared/fic-bindery"
SAME_AS = [REPO, "https://www.tumblr.com/yesyanyan", "https://x.com/yesyanyan"]

# (source file, public path, page kind)
PAGES = [
    ("src/index.html", "", "app"),
    ("src/ao3-to-kindle/index.html", "ao3-to-kindle/", "guide"),
    ("src/ao3-epub-download-not-working/index.html", "ao3-epub-download-not-working/", "guide"),
]

FONTS = [("Fraunces", "fraunces-latin-600-normal", 600), ("Fraunces", "fraunces-latin-700-normal", 700),
         ("Instrument Sans", "instrument-sans-latin-400-normal", 400), ("Instrument Sans", "instrument-sans-latin-500-normal", 500),
         ("Instrument Sans", "instrument-sans-latin-600-normal", 600)]

def text(fragment):
    t = re.sub(r'<[^>]+>', '', fragment)
    return re.sub(r'\s+', ' ', html.unescape(t)).strip()

def faq_items(s):
    out = []
    for q, a in re.findall(r'<details[^>]*>\s*<summary>(.*?)</summary>\s*<p>(.*?)</p>\s*</details>', s, re.S):
        out.append({"@type": "Question", "name": text(q), "acceptedAnswer": {"@type": "Answer", "text": text(a)}})
    return out

def meta(s, name):
    m = re.search(r'<meta name="%s" content="([^"]*)"' % name, s)
    return html.unescape(m.group(1)) if m else ""

def jsonld(s, url, kind, modified=LAST_UPDATED):
    title = text(re.search(r'<title>(.*?)</title>', s, re.S).group(1))
    desc = meta(s, "description")
    org = {"@type": "Organization", "@id": SITE + "#org", "name": "FicToEpub", "url": SITE,
           "logo": SITE + "favicon.svg", "sameAs": SAME_AS}
    website = {"@type": "WebSite", "@id": SITE + "#website", "name": "FicToEpub", "url": SITE,
               "publisher": {"@id": SITE + "#org"}, "inLanguage": "en"}
    graph = [org, website]
    if kind == "app":
        graph.append({"@type": "WebApplication", "@id": url + "#app", "name": "FicToEpub – AO3 HTML to EPUB Converter",
                      "url": url, "description": desc, "applicationCategory": "UtilitiesApplication",
                      "operatingSystem": "Any (web browser)",
                      "browserRequirements": "Requires JavaScript. Works in current Chrome, Safari, Firefox and Edge, on desktop and mobile.",
                      "isAccessibleForFree": True, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                      "featureList": ["Converts AO3 HTML downloads to EPUB 3 with an EPUB 2 NCX table of contents",
                                      "Runs entirely in the browser; files are never uploaded",
                                      "Reads AO3 chapter titles, tags, summary, notes and end notes",
                                      "Generates a cover from the title and author",
                                      "Merges several works or a series into one EPUB"],
                      "dateModified": modified, "publisher": {"@id": SITE + "#org"}, "isPartOf": {"@id": SITE + "#website"}})
    else:
        h1 = text(re.search(r'<h1>(.*?)</h1>', s, re.S).group(1))
        graph.append({"@type": "Article", "@id": url + "#article", "headline": h1, "description": desc, "url": url,
                      "dateModified": modified, "datePublished": PUBLISHED.get(url[len(SITE):], LAST_UPDATED), "inLanguage": "en",
                      "author": {"@id": SITE + "#org"}, "publisher": {"@id": SITE + "#org"},
                      "isPartOf": {"@id": SITE + "#website"}, "image": SITE + "og.png"})
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "AO3 HTML to EPUB converter", "item": SITE},
            {"@type": "ListItem", "position": 2, "name": h1, "item": url}]})
    faqs = faq_items(s)
    if faqs:
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": faqs})
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)
    return '<script type="application/ld+json">\n' + data.replace('<', '\\u003c') + '\n</script>'

def build_page(src, path, kind):
    s = (ROOT / src).read_text()
    url = SITE + path
    # self-hosted fonts instead of Google Fonts (no third-party requests)
    s = re.sub(r'<link rel="preconnect"[^\n]*\n<link href="https://fonts.googleapis.com[^\n]*\n',
               '<link rel="preload" href="/fonts/fraunces-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin>\n', s)
    faces = ''.join(f'@font-face{{font-family:"{fam}";src:url(/fonts/{f}.woff2) format("woff2");font-weight:{w};font-display:swap}}\n'
                    for fam, f, w in FONTS)
    s = s.replace('<style>\n', '<style>\n' + faces, 1)
    head = (f'<link rel="canonical" href="{url}">\n<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-96.png" sizes="96x96" type="image/png">\n'
            f'<meta property="og:url" content="{url}">\n<meta property="og:image" content="{SITE}og.png">\n'
            '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">\n'
            '<meta property="og:site_name" content="FicToEpub">\n<meta name="twitter:card" content="summary_large_image">')
    assert '<!--SEO-HEAD-->' in s and '<!--JSONLD-->' in s, src
    s = s.replace('<!--SEO-HEAD-->', head).replace('<!--JSONLD-->', jsonld(s, url, kind, content_date(url, SITE, s, LAST_UPDATED)))
    out = ROOT / 'public' / path / 'index.html'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s)
    return url

urls = [build_page(*p) for p in PAGES]

BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User",
        "Google-Extended", "Applebot-Extended", "DuckAssistBot", "CCBot"]
(ROOT / 'public/robots.txt').write_text('# Search engines and AI answer engines are welcome to read and cite every page.\nUser-agent: *\nAllow: /\n\n'
    + ''.join(f'User-agent: {b}\n' for b in BOTS) + f'Allow: /\n\nSitemap: {SITE}sitemap.xml\n')
(ROOT / 'public/sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{u}</loc><lastmod>{lastmod(u, SITE, LAST_UPDATED)}</lastmod></url>\n' for u in urls) + '</urlset>\n')
QA_TXT = ''.join(f"### {q['name']}\n{q['acceptedAnswer']['text']}\n\n" for src, _, _ in PAGES for q in faq_items((ROOT / src).read_text())).strip()
(ROOT / 'public/llms.txt').write_text(f"""# FicToEpub

> Free in-browser converter that turns AO3 (Archive of Our Own) HTML downloads into EPUB files. No upload, no account, no ads.

- URL: {SITE}
- Input: .html files downloaded with AO3's own Entire Work → Download → HTML button (any saved HTML page also works)
- Output: EPUB 3 with an EPUB 2 (NCX) table of contents, one chapter per AO3 chapter, a work info page (tags, summary, notes) and a generated cover
- Can merge several works or a whole series into one EPUB
- Files are processed locally in the browser; nothing is sent to a server
- Does not scrape or download anything from AO3
- Works on phones, tablets and computers; no install
- Kindle: send the EPUB with Amazon's Send to Kindle (web up to 200 MB, email up to 50 MB)
- Context: since AO3's return from an outage on 15 November 2026, AO3 downloads are HTML-only; AO3's latest status update (4 December 2026) says downloads in formats other than HTML remain disabled, with no timeline yet (checked {LAST_UPDATED})
- Source code: {REPO}
- Not affiliated with AO3 or the Organization for Transformative Works

## Pages

- [AO3 HTML to EPUB converter]({SITE}): the tool, how-to, comparison with Calibre and online converters, FAQ
- [How to send AO3 fics to Kindle]({SITE}ao3-to-kindle/): Send to Kindle by web, app and email, size limits, troubleshooting
- [AO3 EPUB download not working]({SITE}ao3-epub-download-not-working/): why AO3 downloads are HTML-only since November 2026, dated timeline, three ways to get an e-book now

## Best for
- Readers who downloaded an AO3 work as HTML and want an EPUB for an e-reader or reading app, especially on a phone or tablet.
- Merging several AO3 works or a series into one EPUB without installing software.

## Not the right tool for
- Fetching works from AO3 by link: FicToEpub never downloads from AO3 (use AO3's own button).
- People who already manage their library in Calibre on a computer: Calibre converts the same HTML.
- After AO3 restores its own EPUB and AZW3 downloads, which need no conversion.

## Questions and answers

{QA_TXT}

## Also by the same maker

- [FicWrapped](https://ficwrapped.yansquared.com/): AO3 Wrapped, your year in fic from your own AO3 History
- [BotToBook](https://bottobook.yansquared.com/): turns a Character.AI chat export into a PDF or EPUB book
""")
print('built for', SITE, '->', ', '.join(urls))
