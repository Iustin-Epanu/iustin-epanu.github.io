# iustin-epanu.github.io

The personal website of Iustin Epanu (legal name George-Iustin Epanu), served by
GitHub Pages at <https://iustin-epanu.github.io/>.

It is an "entity home": one canonical place that states who he is, what he has
done (with dated proof links), and which profiles across the web belong to him.
Search engines and AI assistants use pages like this to tell one person apart
from others with a similar name.

## Source of truth

`facts.json` is the only source of truth. Every statement on the site, in the
structured data (JSON-LD), in `llms.txt` and in the CV comes from it. If
something is not in `facts.json`, it does not go on the site. To change what
the site says, edit `facts.json` and rebuild.

The copy in this repository is the public one. If you keep a private master
file with extra notes, refresh the public copy with:

```sh
python3 build.py --sync-facts /path/to/master/facts.json
```

That drops private-only keys before writing `facts.json` here.

## Layout

| Path | What it is |
| --- | --- |
| `build.py` | Static site generator, Python 3 standard library only |
| `facts.json` | The facts every page is built from |
| `content/writing/*.html` | Articles (see below) |
| `letters.py` | The home page dial: one achievement per letter of IUSTIN EPANU, in English and Romanian |
| `static/` | Stylesheet, the dial script (`site.js`) and the self-hosted fonts (Schibsted Grotesk and Instrument Sans, SIL Open Font License) |
| `assets/` | Avatar and Open Graph image, copied into `docs/` on build |
| `docs/` | Generated site. GitHub Pages serves this folder. Do not edit by hand |
| `.github/workflows/indexnow.yml` | Pings IndexNow with the pages a deploy added, changed or deleted |

## Rebuild

```sh
python3 build.py
```

The build wipes and regenerates `docs/` (keeping `docs/CNAME` if present), and
the output depends only on the inputs, so running it twice gives the same
files. It fails if any generated file contains an em dash or an en dash.

To re-download the avatar from the URL in `facts.json` (macOS, uses `sips`):

```sh
python3 build.py --images
```

The Open Graph card is `assets/og-card.html`. Serve the repository root, open
that page at 1200x630, screenshot it and save it as `assets/og-image.jpg`.

Preview locally:

```sh
cd docs && python3 -m http.server 8765
# open http://localhost:8765/
```

Then commit and push to `main`. Pages publishes `docs/` and the IndexNow
workflow notifies search engines about 90 seconds later.

## Articles

Drop one file per article into `content/writing/`. Each file starts with an
HTML comment holding JSON, followed by the article body as an HTML fragment:

```html
<!-- {"title": "Article title", "description": "One sentence summary.", "date": "2026-10-22", "slug": "article-title", "projectId": "resto"} -->
<p>First paragraph...</p>
```

`title`, `description`, `date` (YYYY-MM-DD) and `slug` are required.
`projectId` is optional and must match a project `id` in `facts.json`; that
project then gets its own page at `/projects/<id>/`, which links to the
article. Projects without an article (other than Resto) are listed in full on
`/projects/` under an anchor instead, so there are no near-empty pages. An
optional `shortTitle` is used for the `<title>` tag when the full title is
too long for search results. An optional `dateModified`
is used for the sitemap and the BlogPosting markup. The article appears at
`/writing/<slug>/`.

## Switching to a custom domain later

1. Change `BASE_URL` at the top of `build.py`, for example to
   `https://iustinepanu.com/` (keep the trailing slash).
2. Rebuild with `python3 build.py`. When `BASE_URL` is not a `github.io`
   address the build writes `docs/CNAME` with the new host automatically. You
   can also add `docs/CNAME` by hand; rebuilds keep it.
3. Update `SITE` and `HOST` in `.github/workflows/indexnow.yml`.
4. Commit, push, then set the custom domain under the repository's
   Settings, Pages, and point DNS at GitHub Pages as GitHub documents.
5. Optionally redraw the Open Graph card so it shows the new address.

Canonical links, the sitemap, `robots.txt`, `llms.txt`, Open Graph tags and
all JSON-LD `@id` values follow `BASE_URL`, so nothing else needs editing.
