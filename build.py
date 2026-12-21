#!/usr/bin/env python3
"""Static site generator for the Iustin Epanu entity home.

Reads facts.json (the only source of truth) and content/, writes the whole
site into docs/. Pure Python 3 standard library. Safe to run repeatedly: the
output depends only on the inputs, never on the clock.

Usage:
    python3 build.py                       build the site into docs/
    python3 build.py --images              re-download the avatar and redraw the
                                           Open Graph image (macOS: sips, qlmanage)
    python3 build.py --sync-facts PATH     refresh facts.json from a private master
                                           copy, dropping private-only keys
"""

import base64
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

# The one place to change when moving to a custom domain. Keep the trailing slash.
BASE_URL = "https://iustin-epanu.github.io/"

INDEXNOW_KEY = "16e34f49857149c71342cf8396231a8e"

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "docs")
CONTENT = os.path.join(ROOT, "content")
WRITING_DIR = os.path.join(CONTENT, "writing")
STATIC = os.path.join(ROOT, "static")
ASSETS = os.path.join(ROOT, "assets")

AVATAR_FILE = "iustin-epanu.jpg"
OG_FILE = "og-image.jpg"

PERSON_ID = BASE_URL + "#person"
WEBSITE_ID = BASE_URL + "#website"
RESTO_ORG_ID = BASE_URL + "#resto"

EM_DASH = chr(0x2014)
EN_DASH = chr(0x2013)

# Keys in the private master facts file that never go into the public repo.
PRIVATE_KEYS = ("pending", "neverLink")

AI_CRAWLERS = [
    "Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "GPTBot",
    "PerplexityBot", "Perplexity-User", "Claude-SearchBot", "Claude-User",
    "ClaudeBot", "Google-Extended", "Applebot-Extended", "CCBot",
]

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]
MONTHS_RO = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie",
             "august", "septembrie", "octombrie", "noiembrie", "decembrie"]

FAVICON_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
    "<rect width='64' height='64' rx='14' fill='#b93d0b'/>"
    "<text x='32' y='43' font-family='Helvetica,Arial,sans-serif' font-size='30' "
    "font-weight='700' text-anchor='middle' fill='#ffffff'>IE</text></svg>"
)
FAVICON = "data:image/svg+xml," + urllib.parse.quote(FAVICON_SVG, safe="/:=' ")

# Which page best shows each skill in practice (knowsAbout entry -> path).
SKILL_LINKS = {
    "Artificial intelligence": "/projects/waggle/",
    "Multi-agent systems": "/projects/waggle/",
    "Claude Code": "/projects/waggle/",
    "Claude Agent SDK": "/projects/steadyplan/",
    "Model Context Protocol (MCP)": "/projects/steadyplan/",
    "LLM engineering": "/projects/burnrate/",
    "Prompt-injection defence": "/projects/waggle/",
    "Reinforcement learning": "/projects/ccc-data-ai/",
    "PyTorch": "/projects/ccc-data-ai/",
    "Go": "/projects/waggle/",
    "Cloudflare Workers": "/projects/waggle/",
    "Applied cryptography": "/projects/waggle/",
    "GNSS integrity": "/projects/phage/",
    "Machine learning": "/projects/edge-llm-stack/",
    "On-device LLM inference": "/projects/edge-llm-stack/",
    "Speculative decoding": "/projects/edge-llm-stack/",
    "LoRA fine-tuning": "/projects/edge-llm-stack/",
    "Apple Metal and MLX": "/projects/edge-llm-stack/",
    "Data science": "/about/#work-imperium",
    "Python": "/projects/resto-outreach/",
    "TypeScript": "/projects/waggle/",
    "React": "/projects/resto/",
    "Supabase": "/projects/resto/",
    "PostgreSQL": "/projects/link-vault/",
    "AI agents": "/projects/burnrate/",
    "Workflow automation": "/projects/resto-outreach/",
    "Startups": "/projects/resto/",
}

# Tech named in a project's own summary in facts.json, shown as a separate line.
PROJECT_TECH = {
    "resto-outreach": "Python, Google Places, Supabase, Brevo, GitHub Actions",
    "link-vault": "Fastify, TypeScript, PostgreSQL",
}

# Projects built as part of a team (schema uses contributor instead of creator).
TEAM_PROJECTS = {"resto", "cadpilot", "cnc-assistant", "phage", "ccc-data-ai", "ccc-classic", "bp-rewind",
                 "burnrate", "steadyplan"}

# Projects that are also a work entry in facts.json. Their pages merge the two.
WORK_PROJECTS = {"resto", "waggle", "phage"}

# News coverage: listed under subjectOf in structured data, never as sameAs.
PRESS_HOSTS = ("business-review.eu", "romania-insider.com")

# Projects that get a page of their own: Resto, plus every project an article is
# about. The others are listed in full on /projects/ under an anchor, so there
# are no near-empty pages. Filled in by build().
PAGED_PROJECTS = set()

# Short, complete descriptions for cards, meta descriptions and llms.txt. Each one
# only rewords what the project's entry in facts.json already says.
PROJECT_BLURB = {
    "edge-llm-stack": "A local LLM stack by Iustin Epanu that runs 30B models offline on a 24 GB MacBook Pro, with custom Metal kernels, speculative decoding and a custom-trained LoRA.",
    "waggle": "waggle lets the coding agents of everyone on a team (Claude Code, Codex, Gemini CLI, Cursor and more) work together across machines, end to end encrypted. Built by Iustin Epanu in 2026.",
    "phage": "Phage is a physics-based early warning for GNSS jamming and spoofing. 1st place at the 12th CASSINI Hackathon Romania, 2026; Iustin Epanu is co-founder and CEO.",
    "resto": "Resto shows which restaurants have tables free right now, live from their POS. Co-founded by Iustin Epanu in 2026.",
    "cadpilot": "CADPilot is an AI copilot for CAD tools that turns prompts or 2D sketches into parametric 3D models, made by a team of four at Innovation Labs 2026.",
    "cnc-assistant": "An AI agent that helps engineers write G-code faster and monitors CNC machine health in real time, made at Craiova Hackathon 2025.",
    "resto-outreach": "A Python pipeline that finds venues on Google Places and sends them onboarding emails for Resto, scheduled on GitHub Actions.",
}

# Summaries in facts.json that have no subject, reworded so a quoted line still
# says who did the work. Same facts, different sentence.
SUMMARY_WORDING = {
    "imperium-site": "Iustin Epanu designed, built and hosts imperiumteam.ro, the static website of Imperium Team SRL, a Romanian road-freight and freight-forwarding company.",
}

# Result lines in facts.json, reworded as prose. Same facts.
RESULT_WORDING = {
    "Participated; the team did not advance. No ranking.": "The team took part and did not advance; there was no ranking.",
    "Participated. No ranking.": "Took part; there was no ranking.",
}

# Resto figures, worded for pages that are about him rather than the company.
FIGURE_WORDING = {"Two founders": "One of two founders"}

# Parts of facts.json that no longer describe the live code and are left out
# until the owner rewrites them. The signed push path (HMAC) was removed from
# the Resto codebase; the live integration takes unsigned pings and re-fetches.
STALE_CLAIMS = (" with HMAC-verified webhooks",)

PROFILE_LABELS = {
    "linkedin.com/in/": "LinkedIn",
    "github.com/": "GitHub",
    "youtube.com/": "YouTube",
    "x.com/": "X",
    "instagram.com/": "Instagram",
    "facebook.com/": "Facebook",
    "launchup.club/founders/": "LaunchUp",
}


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def esc(s):
    return html.escape(str(s), quote=True)


def abs_url(path):
    return BASE_URL + path.lstrip("/")


def month(ym, lang="en"):
    """'2024-06' -> 'June 2024'. Leaves anything else untouched."""
    m = re.fullmatch(r"(\d{4})-(\d{2})", ym)
    if not m:
        return ym
    names = MONTHS_EN if lang == "en" else MONTHS_RO
    return f"{names[int(m.group(2)) - 1]} {m.group(1)}"


def human_date(iso, lang="en"):
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", iso)
    if not m:
        return iso
    names = MONTHS_EN if lang == "en" else MONTHS_RO
    return f"{int(m.group(3))} {names[int(m.group(2)) - 1]} {m.group(1)}"


def clip(s, n=158):
    s = " ".join(s.split())
    if len(s) <= n:
        return s
    head = s[:n]
    end = head.rfind(". ")
    if end >= n // 2:  # a whole sentence fits: stop there
        return head[: end + 1]
    cut = s[: n - 3].rsplit(" ", 1)[0].rstrip(",;:.(")
    return cut + "..."


def profile_label(url):
    for key, label in PROFILE_LABELS.items():
        if key in url:
            return label
    return short_url(url)


def short_url(url):
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


def project_href(pid):
    return f"/projects/{pid}/" if pid in PAGED_PROJECTS else f"/projects/#{pid}"


def link(path):
    """Point /projects/<id>/ at the project's anchor when it has no page of its own."""
    m = re.fullmatch(r"/projects/([a-z0-9-]+)/", path)
    return project_href(m.group(1)) if m else path


def without_stale(text):
    for claim in STALE_CLAIMS:
        text = text.replace(claim, "")
    return text


def visible_one_liner(p):
    """The one-liner without the legal-name parenthetical, for pages that show
    the legal name on its own line right below."""
    return p["oneLiner"].replace(f" ({p['legalName']})", "")


def blurb(v):
    return PROJECT_BLURB.get(v["id"], v["summary"])


def proof_label(url):
    if "linkedin.com/posts/" in url:
        return "LinkedIn post"
    if "linkedin.com/in/" in url:
        return "LinkedIn profile"
    if "linkedin.com/company/" in url:
        return "Company page on LinkedIn"
    if "youtube.com/" in url:
        return "YouTube channel"
    if "launchup.club/startups/" in url:
        return "LaunchUp listing"
    if "business-review.eu" in url:
        return "Business Review article"
    if "romania-insider.com" in url:
        return "Romania Insider article"
    if "cassini.eu/hackathons" in url:
        return "CASSINI Hackathon Romania page"
    if url.rstrip("/").endswith("/hackathons") and "wagglehub.dev" in url:
        return "waggle field reports from hackathons"
    return short_url(url)


def ext_link(url, label=None, rel=None, cls=None):
    attrs = f' href="{esc(url)}"'
    if rel:
        attrs += f' rel="{esc(rel)}"'
    if cls:
        attrs += f' class="{esc(cls)}"'
    return f"<a{attrs}>{esc(label if label is not None else short_url(url))}</a>"


def jsonld(obj):
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    text = text.replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{text}\n</script>'


def jpeg_size(path):
    """Read (width, height) from a JPEG without third-party libraries."""
    with open(path, "rb") as f:
        data = f.read()
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h = int.from_bytes(data[i + 5:i + 7], "big")
            w = int.from_bytes(data[i + 7:i + 9], "big")
            return w, h
        i += 2 + length
    raise ValueError(f"no JPEG size found in {path}")


def write(rel_path, text):
    path = os.path.join(OUT, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# --------------------------------------------------------------------------
# Facts
# --------------------------------------------------------------------------

def load_facts():
    with open(os.path.join(ROOT, "facts.json"), encoding="utf-8") as f:
        return json.load(f)


def sync_facts(master_path):
    with open(master_path, encoding="utf-8") as f:
        data = json.load(f)
    for key in PRIVATE_KEYS:
        data.pop(key, None)
    data["_readme"] = [
        "Single source of truth for every public page, bio and schema about Iustin Epanu.",
        "Nothing may be published about him that is not in this file.",
        "Public copy: private notes and unpublished items are kept out of this repository.",
    ]
    with open(os.path.join(ROOT, "facts.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("facts.json refreshed from", master_path)


# --------------------------------------------------------------------------
# Images
# --------------------------------------------------------------------------

def make_images(facts):
    """Download the avatar (max 600px JPEG) and draw a 1200x630 Open Graph card."""
    os.makedirs(ASSETS, exist_ok=True)
    avatar = os.path.join(ASSETS, AVATAR_FILE)
    tmp = tempfile.mkdtemp()
    raw = os.path.join(tmp, "avatar_raw")
    urllib.request.urlretrieve(facts["person"]["avatar"], raw)
    subprocess.run(["sips", "-s", "format", "jpeg", raw, "--out", avatar], check=True, capture_output=True)
    if max(jpeg_size(avatar)) > 600:  # only ever shrink, never upscale
        subprocess.run(["sips", "-Z", "600", avatar], check=True, capture_output=True)

    w, h = jpeg_size(avatar)
    b64 = base64.b64encode(open(avatar, "rb").read()).decode()
    p = facts["person"]
    font = "Helvetica Neue, Helvetica, Arial, sans-serif"
    host = urllib.parse.urlparse(BASE_URL).netloc
    # Drawn on a square canvas (Quick Look renders squares), content centred
    # vertically so a centre crop to 630px keeps it.
    y0 = 285
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1200" height="1200" viewBox="0 0 1200 1200">
<rect width="1200" height="1200" fill="#1c1b19"/>
<defs><clipPath id="c"><circle cx="300" cy="{y0 + 315}" r="190"/></clipPath></defs>
<image x="110" y="{y0 + 125}" width="380" height="380" clip-path="url(#c)" xlink:href="data:image/jpeg;base64,{b64}"/>
<rect x="580" y="{y0 + 200}" width="64" height="8" fill="#fb923c"/>
<text x="580" y="{y0 + 310}" font-family="{font}" font-size="84" font-weight="700" fill="#f4f2ec">{esc(p["name"])}</text>
<text x="580" y="{y0 + 380}" font-family="{font}" font-size="32" fill="#c9c6bd">AI student, Babeș-Bolyai University</text>
<text x="580" y="{y0 + 428}" font-family="{font}" font-size="32" fill="#c9c6bd">Co-founder of Resto</text>
<text x="580" y="{y0 + 520}" font-family="{font}" font-size="26" fill="#fb923c">{esc(host)}</text>
</svg>"""
    svg_path = os.path.join(tmp, "og.svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg)
    og = os.path.join(ASSETS, OG_FILE)
    try:
        subprocess.run(["qlmanage", "-t", "-s", "1200", "-o", tmp, svg_path],
                       check=True, capture_output=True)
        png = svg_path + ".png"
        cropped = os.path.join(tmp, "og_crop.png")
        subprocess.run(["sips", "-c", "630", "1200", png, "--out", cropped], check=True, capture_output=True)
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85", cropped, "--out", og],
                       check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        print("Could not draw the Open Graph card; reusing the avatar instead.")
        shutil.copyfile(avatar, og)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"images refreshed: avatar {w}x{h}, og {jpeg_size(og)}")


# --------------------------------------------------------------------------
# Structured data
# --------------------------------------------------------------------------

def resto_org_schema(facts):
    resto = next(w for w in facts["work"] if w["id"] == "resto")
    return {
        "@type": "Organization",
        "@id": RESTO_ORG_ID,
        "name": resto["org"],
        "url": resto["url"],
        "sameAs": [u for u in resto["proof"] if "linkedin.com/company/" in u or "launchup.club/startups/" in u],
        "founder": {"@id": PERSON_ID},
    }


def split_proof(facts, urls):
    """Sort a project's proof links for schema.org. sameAs is only for URLs that
    are the project itself (its site or repository). Posts about it go under
    subjectOf. Person profiles and the Resto company pages are left out, so no
    other entity is ever merged with the person or with the organisation."""
    person = set(facts["sameAs"])
    same, about = [], []
    for u in urls:
        if u in person or "youtube.com/" in u:
            continue
        if "linkedin.com/company/" in u or "launchup.club/startups/" in u:
            continue  # these identify the Resto organisation, see resto_org_schema
        if "linkedin.com/posts/" in u:
            about.append({"@type": "SocialMediaPosting", "url": u})
        elif any(h in u for h in PRESS_HOSTS):
            about.append({"@type": "NewsArticle", "url": u})
        elif "cassini.eu/" in u:
            about.append({"@type": "WebPage", "url": u})
        else:
            same.append(u)
    return same, about


def person_schema(facts, avatar_size):
    p = facts["person"]
    edu = facts["education"][0]
    cert = facts["certifications"][0]
    return {
        "@type": "Person",
        "@id": PERSON_ID,
        "name": p["name"],
        "alternateName": p["alternateName"],
        "givenName": p["givenName"],
        "familyName": p["familyName"],
        "description": p["oneLiner"],
        "image": {
            "@type": "ImageObject",
            "url": abs_url(AVATAR_FILE),
            "width": avatar_size[0],
            "height": avatar_size[1],
            "caption": p["name"],
        },
        "url": BASE_URL,
        "email": "mailto:" + p["email"],
        "jobTitle": p.get("jobTitle", "Co-founder"),
        "worksFor": [
            {"@type": "Organization", "name": "waggle", "url": "https://wagglehub.dev", "founder": {"@id": PERSON_ID}},
            {"@type": "Organization", "name": "Phage", "founder": {"@id": PERSON_ID}},
        ],
        "award": [f"{a['rank']}, {a['name']} ({a['dates']})" for a in facts.get("awards", [])],
        "affiliation": {
            "@type": "CollegeOrUniversity",
            "name": "Babeș-Bolyai University",
            "alternateName": "UBB",
            "department": {
                "@type": "Organization",
                "name": "Faculty of Mathematics and Computer Science",
                "url": edu["institutionUrl"],
            },
            "address": {"@type": "PostalAddress", "addressLocality": edu["city"], "addressCountry": "RO"},
        },
        "hasCredential": {
            "@type": "EducationalOccupationalCredential",
            "name": cert["name"],
            "credentialCategory": "certificate",
            "recognizedBy": {"@type": "Organization", "name": cert["issuer"]},
            "dateCreated": cert["year"],
        },
        "knowsAbout": p["knowsAbout"],
        "knowsLanguage": [
            {"@type": "Language", "name": "Romanian", "alternateName": "ro"},
            {"@type": "Language", "name": "English", "alternateName": "en"},
        ],
        "nationality": {"@type": "Country", "name": "Romania"},
        "homeLocation": {
            "@type": "Place",
            "name": p["location"],
            "address": {"@type": "PostalAddress", "addressLocality": "Cluj-Napoca", "addressCountry": "RO"},
        },
        "sameAs": facts["sameAs"],
    }


def person_ref(facts):
    return {"@type": "Person", "@id": PERSON_ID, "name": facts["person"]["name"], "url": BASE_URL}


def website_schema(facts):
    return {
        "@type": "WebSite",
        "@id": WEBSITE_ID,
        "name": facts["person"]["name"],
        "alternateName": facts["person"]["legalName"],
        "url": BASE_URL,
        "inLanguage": ["en", "ro"],
        "publisher": {"@id": PERSON_ID},
    }


def profile_page_schema(facts, path, name, person, lang="en"):
    return {
        "@type": "ProfilePage",
        "@id": abs_url(path) + "#profilepage",
        "url": abs_url(path),
        "name": name,
        "inLanguage": lang,
        "isPartOf": {"@id": WEBSITE_ID},
        "dateCreated": facts["updated"],
        "dateModified": facts["updated"],
        "mainEntity": person,
    }


def breadcrumb_schema(trail):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": abs_url(path)}
            for i, (name, path) in enumerate(trail)
        ],
    }


def webpage_schema(facts, path, name, description, page_type="WebPage", lang="en"):
    return {
        "@type": page_type,
        "@id": abs_url(path) + "#webpage",
        "url": abs_url(path),
        "name": name,
        "description": description,
        "inLanguage": lang,
        "isPartOf": {"@id": WEBSITE_ID},
        "about": {"@id": PERSON_ID},
        "dateModified": facts["updated"],
    }


def graph(*nodes):
    return {"@context": "https://schema.org", "@graph": list(nodes)}


# --------------------------------------------------------------------------
# Page shell
# --------------------------------------------------------------------------

NAV = [
    ("/", "Home", "Acasă"),
    ("/about/", "About", "Despre"),
    ("/projects/", "Projects", "Proiecte"),
    ("/writing/", "Writing", "Articole"),
    ("/cv/", "CV", "CV"),
    ("/faq/", "FAQ", "Întrebări"),
]


class Site:
    def __init__(self, facts):
        self.facts = facts
        self.pages = []  # (path, lastmod, alternates)
        self.avatar_size = jpeg_size(os.path.join(ASSETS, AVATAR_FILE))

    def render(self, path, title, description, body, schema, *, lang="en", section=None,
               alternates=None, og_type="website", og_extra="", noindex=False,
               lastmod=None, out_file=None, in_sitemap=True, canonical=True):
        f = self.facts
        url = abs_url(path)
        # The 404 page is served at every missing address, so it names no canonical.
        canonical_html = f'<link rel="canonical" href="{esc(url)}">\n' if canonical else ""
        og_url_html = f'<meta property="og:url" content="{esc(url)}">\n' if canonical else ""
        alt_html = ""
        if alternates:
            for hl, href in alternates:
                alt_html += f'<link rel="alternate" hreflang="{hl}" href="{esc(abs_url(href))}">\n'
        robots = "noindex, follow" if noindex else "index, follow, max-image-preview:large"
        locale = "ro_RO" if lang == "ro" else "en_US"
        # Only pages that really have a version in the other language say so.
        alt_locale_html = ""
        if alternates:
            alt_locale = "en_US" if lang == "ro" else "ro_RO"
            alt_locale_html = f'<meta property="og:locale:alternate" content="{alt_locale}">\n'
        nav_items = []
        for href, en, ro in NAV:
            label = ro if lang == "ro" else en
            current = ' aria-current="page"' if section == href else ""
            nav_items.append(f'<li><a href="{href}"{current}>{label}</a></li>')
        if lang == "ro":
            nav_items.append('<li><a href="/" hreflang="en" lang="en">English</a></li>')
        else:
            cur = ' aria-current="page"' if section == "/ro/" else ""
            nav_items.append(f'<li><a href="/ro/" hreflang="ro" lang="ro"{cur}>Română</a></li>')
        skip = "Sari la conținut" if lang == "ro" else "Skip to content"
        nav_label = "Navigare principală" if lang == "ro" else "Main"
        updated_label = "Actualizat" if lang == "ro" else "Last updated"
        p = f["person"]
        linkedin = f["sameAs"][0]
        github = next(u for u in f["sameAs"] if "github.com" in u)
        doc = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
{canonical_html}{alt_html}<meta name="robots" content="{robots}">
<meta name="author" content="{esc(p["name"])}">
<meta name="theme-color" content="#faf9f6" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#141412" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{FAVICON}">
<link rel="stylesheet" href="/style.css">
<link rel="sitemap" type="application/xml" href="/sitemap.xml">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{esc(p["name"])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
{og_url_html}<meta property="og:image" content="{esc(abs_url(OG_FILE))}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(p["name"])}">
<meta property="og:locale" content="{locale}">
{alt_locale_html}{og_extra}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@iustinships">
<meta name="twitter:creator" content="@iustinships">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(abs_url(OG_FILE))}">
<meta name="twitter:image:alt" content="{esc(p["name"])}">
{jsonld(schema)}
</head>
<body>
<a class="skip" href="#main">{skip}</a>
<header class="site-header">
<div class="wrap">
<a class="wordmark" href="/">Iustin Epanu<span>.</span></a>
<nav aria-label="{nav_label}"><ul class="nav">
{chr(10).join(nav_items)}
</ul></nav>
</div>
</header>
<main id="main">
{body}
</main>
<footer class="site-footer">
<div class="wrap">
<p>{esc(p["name"])}, {esc(p["location"]) if lang == "en" else "Cluj-Napoca, România"}. {updated_label}: <time datetime="{f["updated"]}">{human_date(f["updated"], lang)}</time></p>
<ul>
<li><a href="{esc(linkedin)}" rel="me">LinkedIn</a></li>
<li><a href="{esc(github)}" rel="me">GitHub</a></li>
<li><a href="mailto:{esc(p["email"])}">{"E-mail" if lang == "ro" else "Email"}</a></li>
</ul>
</div>
</footer>
</body>
</html>
"""
        target = out_file or os.path.join(path.strip("/"), "index.html")
        write(target, doc)
        if in_sitemap:
            self.pages.append((path, lastmod or f["updated"], alternates))


def crumbs_html(trail):
    items = []
    for i, (name, path) in enumerate(trail):
        if i == len(trail) - 1:
            items.append(f'<li aria-current="page">{esc(name)}</li>')
        else:
            items.append(f'<li><a href="{path}">{esc(name)}</a></li>')
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{"".join(items)}</ol></nav>'


# --------------------------------------------------------------------------
# Content model built from facts
# --------------------------------------------------------------------------

def get(facts, section, id_):
    return next(x for x in facts[section] if x["id"] == id_)


def accomplishments(facts):
    """Rows for the dated table on / and /ro/. Every value comes from facts.json."""
    edu = facts["education"][0]
    resto = get(facts, "work", "resto")
    imp = get(facts, "work", "imperium")
    waggle = get(facts, "work", "waggle")
    phage = get(facts, "work", "phage")
    cassini = get(facts, "awards", "cassini")
    ccc_c = get(facts, "awards", "ccc-classic")
    ccc_d = get(facts, "awards", "ccc-data-ai")
    hack = get(facts, "awards", "hackstage")
    burn = get(facts, "projects", "burnrate")
    edge = get(facts, "projects", "edge-llm-stack")
    cad = get(facts, "projects", "cadpilot")
    cnc = get(facts, "projects", "cnc-assistant")
    cert = facts["certifications"][0]
    launch = next(c for c in facts["community"] if c["id"] == "launchup")
    linkedin = facts["sameAs"][0]
    return [
        {
            "en": "Won 1st place at the 12th CASSINI Hackathon Romania (EU Space Programme) with Phage, as co-founder, CEO and pitch lead: 1st of 19 teams, 2,000 euros, Romania's entry at the European final",
            "ro": "Locul 1 la a 12-a ediție CASSINI Hackathon România (Programul Spațial al UE) cu Phage, în rolul de cofondator, CEO și pitcher: primul din 19 echipe, 2.000 de euro, reprezentantul României în finala europeană",
            "when_en": cassini["dates"], "when_ro": "între 27 și 29 noiembrie 2026",
            "proof": cassini["proof"][0], "link": "/projects/phage/",
            "proof_en": "Business Review article", "proof_ro": "Articol Business Review",
        },
        {
            "en": "Built waggle, which lets a team's AI coding agents (Claude Code, Codex, Gemini CLI, Cursor and more) work together across machines, end to end encrypted",
            "ro": "A construit waggle, prin care agenții AI de programare ai unei echipe (Claude Code, Codex, Gemini CLI, Cursor și alții) lucrează împreună de pe mai multe calculatoare, criptat end-to-end",
            "when_en": f"{month(waggle['start'])} to present", "when_ro": f"din {month(waggle['start'], 'ro')} până în prezent",
            "proof": waggle["url"], "link": "/projects/waggle/",
        },
        {
            "en": "Built a local LLM stack that runs a 30B model offline on a 24 GB laptop with custom Metal GPU kernels: 20 of 20 on a HumanEval+ subset, and 13 of 15 on AIME 2025 I after a bug fix and a re-run of the missed problems",
            "ro": "A construit un sistem LLM local care rulează un model de 30B offline pe un laptop cu 24 GB, cu nuclee GPU Metal proprii: 20 din 20 pe un subset HumanEval+ și 13 din 15 la AIME 2025 I, după repararea unui bug și reluarea problemelor ratate",
            "when_en": "December 2026", "when_ro": "decembrie 2026",
            "proof": edge["proof"][0], "link": "/projects/edge-llm-stack/",
        },
        {
            "en": "9th worldwide and 3rd in Romania at the 42nd Cloudflight Coding Contest, AI Engineer Classic, with a Claude Code workflow that ran a coordinator agent and three helpers in parallel",
            "ro": "Locul 9 în lume și 3 în România la a 42-a ediție Cloudflight Coding Contest, AI Engineer Classic, cu un flux Claude Code în care un agent coordonator conducea trei agenți ajutători în paralel",
            "when_en": ccc_c["dates"], "when_ro": "23 octombrie 2026",
            "proof": ccc_c["proof"][0], "link": "/projects/ccc-classic/",
        },
        {
            "en": "11th worldwide and 5th in Romania at the Cloudflight Coding Contest, AI Engineer Data/AI, driving a Claude Opus autopilot and an AlphaZero-style bot (MCTS self-play, PyTorch, ONNX)",
            "ro": "Locul 11 în lume și 5 în România la Cloudflight Coding Contest, AI Engineer Data/AI, conducând un autopilot Claude Opus și un bot în stilul AlphaZero (self-play cu MCTS, PyTorch, ONNX)",
            "when_en": ccc_d["dates"], "when_ro": "23 octombrie 2026",
            "proof": ccc_d["proof"][0], "link": "/projects/ccc-data-ai/",
        },
        {
            "en": "Finalist (top 21) at HACKSTAGE 2026 in Bucharest as team captain of a six-person team, 24-hour AI build",
            "ro": "Finalist (top 21) la HACKSTAGE 2026, București, căpitanul unei echipe de șase persoane, construcție AI în 24 de ore",
            "when_en": hack["dates"], "when_ro": "între 12 și 13 decembrie 2026",
            "proof": None, "link": "/projects/bp-rewind/",
        },
        {
            "en": "burnrate at NASA Space Apps Challenge 2026: an 11-tool expert AI agent over NASA microgravity fire experiments, with a guard against made-up sources (presenter)",
            "ro": "burnrate la NASA Space Apps Challenge 2026: un agent AI expert cu 11 unelte peste experimentele NASA cu flăcări în microgravitație, cu protecție împotriva surselor inventate (prezentator)",
            "when_en": "14 to 15 November 2026", "when_ro": "între 14 și 15 noiembrie 2026",
            "proof": burn["proof"][0], "link": "/projects/burnrate/",
        },
        {
            "en": "Studying for a BSc in Artificial Intelligence at Babeș-Bolyai University, in one of the first cohorts of UBB's new AI programme, on a state-funded place",
            "ro": "Student la programul de licență în Inteligență Artificială al Universității Babeș-Bolyai, într-una dintre primele generații ale noului program, la buget",
            "when_en": f"{month(edu['start'])} to present (Year 2)",
            "when_ro": f"din {month(edu['start'], 'ro')} până în prezent (anul 2)",
            "proof": edu["institutionUrl"], "link": "/about/#education",
            # The faculty site shows the programme exists, not his enrolment.
            "proof_en": "Faculty website", "proof_ro": "Site-ul facultății",
        },
        {
            "en": "Year 1 average of 9.83 / 10",
            "ro": "Media anului 1: 9,83 / 10",
            "when_en": "Year 1, 2025/2026", "when_ro": "anul 1, 2025/2026",
            "proof": None, "link": "/about/#education",
        },
        {
            "en": "Co-founded Resto, live restaurant availability straight from the POS: 35 venues across 15 Romanian cities, around 1,600 mapped (stopped in December 2026)",
            "ro": "A cofondat Resto, aplicația care arăta disponibilitatea restaurantelor în timp real, direct din POS: 35 de localuri în 15 orașe din România, aproximativ 1.600 de restaurante adăugate pe hartă (oprită în decembrie 2026)",
            "when_en": f"{month(resto['start'])} to {month(resto['end'])}", "when_ro": f"din {month(resto['start'], 'ro')} până în {month(resto['end'], 'ro')}",
            "proof": resto["url"], "link": "/projects/resto/",
        },
        {
            "en": "Launched Resto on LaunchUp, in week 2",
            "ro": "Lansarea Resto pe LaunchUp, în săptămâna 2",
            "when_en": "20 to 26 July 2026", "when_ro": "între 20 și 26 iulie 2026",
            "proof": launch["proof"][0], "link": "/projects/resto/",
        },
        {
            "en": "CADPilot, a LangGraph multi-agent copilot for CAD tools, at the Innovation Labs 2026 national hackathon in Bucharest (pitcher, organiser, data researcher; the team did not advance)",
            "ro": "CADPilot, un copilot AI multi-agent (LangGraph) pentru programe CAD, la hackathonul național Innovation Labs 2026, București (pitcher, organizator, cercetare de date; echipa nu a avansat)",
            "when_en": "March 2026", "when_ro": "martie 2026",
            "proof": cad["proof"][0], "link": "/projects/cadpilot/",
        },
        {
            "en": "Data Scientist at Imperium Team SRL: machine learning on historical road-freight data and automated transport paperwork",
            "ro": "Data Scientist la Imperium Team SRL: machine learning pe date istorice de transport rutier de marfă și automatizarea documentelor de transport",
            "when_en": f"{month(imp['start'])} to {month(imp['end'])}",
            "when_ro": f"din {month(imp['start'], 'ro')} până în {month(imp['end'], 'ro')}",
            "proof": linkedin, "link": "/about/#work-imperium",
            # His own profile: self-reported, so it is labelled that way.
            "proof_en": "LinkedIn profile (self-reported)", "proof_ro": "Profil LinkedIn (autodeclarat)",
        },
        {
            "en": "AI assistant for CNC factories at Craiova Hackathon 2025 (pitcher, organiser, data researcher; no ranking)",
            "ro": "Asistent AI pentru fabrici CNC, la Craiova Hackathon 2025 (pitcher, organizator, cercetare de date; fără clasament)",
            "when_en": "17 to 19 October 2025", "when_ro": "între 17 și 19 octombrie 2025",
            "proof": cnc["proof"][0], "link": "/projects/cnc-assistant/",
        },
        {
            "en": cert["name"],
            "ro": "Cambridge B2 First (FCE), calificativ A, scor total 185, certificat la nivelul CEFR C1",
            "when_en": cert["year"], "when_ro": cert["year"],
            "proof": None, "link": "/about/#certifications",
        },
    ]


def accomplishments_table(facts, lang="en"):
    head = ("Ce", "Când", "Dovadă") if lang == "ro" else ("What", "When", "Proof")
    none_label = "Nepublicat" if lang == "ro" else "Not published"
    rows = []
    for r in accomplishments(facts):
        what = r[lang]
        when = r["when_" + lang]
        if r["proof"]:
            if r.get("proof_" + lang):
                label = r["proof_" + lang]
            elif "linkedin.com/posts/" in r["proof"]:
                label = "Postare LinkedIn" if lang == "ro" else "LinkedIn post"
            else:
                label = short_url(r["proof"])
            proof = ext_link(r["proof"], label)
        else:
            proof = f'<span class="muted">{none_label}</span>'
        what_html = f'<a href="{link(r["link"])}">{esc(what)}</a>' if lang == "en" else esc(what)
        rows.append(
            f'<tr><td class="what" data-label="{head[0]}">{what_html}</td>'
            f'<td class="when" data-label="{head[1]}">{esc(when)}</td>'
            f'<td class="proof" data-label="{head[2]}">{proof}</td></tr>'
        )
    return (
        '<div class="table-wrap"><table class="stack">'
        f'<thead><tr><th scope="col">{head[0]}</th><th scope="col">{head[1]}</th><th scope="col">{head[2]}</th></tr></thead>'
        f'<tbody>\n{chr(10).join(rows)}\n</tbody></table></div>'
    )


def main_profiles_html(facts):
    order = ["linkedin.com/in/", "github.com/", "youtube.com/", "x.com/"]
    items = []
    for key in order:
        url = next(u for u in facts["sameAs"] if key in u)
        cls = "btn primary" if key == "linkedin.com/in/" else "btn"
        items.append(f'<li>{ext_link(url, profile_label(url), rel="me", cls=cls)}</li>')
    return f'<ul class="profiles">{"".join(items)}</ul>'


def project_view(facts, proj):
    """Merge a project with its work entry (Resto) so pages have the full picture."""
    v = dict(proj)
    if proj["id"] == "resto":
        w = get(facts, "work", "resto")
        v["summary"] = w["summary"]
        v["role"] = w["role"]
        v["tech"] = without_stale(w["tech"])
        v["figures"] = w["publicFigures"] + w.get("highlights", [])
        v["proof"] = w["proof"]
        v["year"] = f"{month(w['start'])} to {month(w['end'])}" if w["end"] != "present" else f"{month(w['start'])} to present"
    elif proj["id"] in WORK_PROJECTS:
        w = get(facts, "work", proj["id"])
        v["role"] = v.get("role") or w["role"]
        v["figures"] = w["highlights"]
        v["figures_title"] = "Highlights"
        v["year"] = f"{month(w['start'])} to {month(w['end'])}" if w["end"] != "present" else f"{month(w['start'])} to present"
    elif proj["id"] in PROJECT_TECH:
        v["tech"] = PROJECT_TECH[proj["id"]]
    if proj["id"] in SUMMARY_WORDING:
        v["summary"] = SUMMARY_WORDING[proj["id"]]
    if v.get("result") in RESULT_WORDING:
        v["result"] = RESULT_WORDING[v["result"]]
    v.setdefault("proof", [proj["url"]] if proj.get("url") else [])
    return v


# --------------------------------------------------------------------------
# Articles
# --------------------------------------------------------------------------

HEADER_RE = re.compile(r"\A\s*<!--\s*(\{.*?\})\s*-->(.*)\Z", re.S)
REQUIRED = ("title", "description", "date", "slug")


def load_articles():
    articles = []
    if not os.path.isdir(WRITING_DIR):
        return articles
    for name in sorted(os.listdir(WRITING_DIR)):
        if not name.endswith(".html"):
            continue
        path = os.path.join(WRITING_DIR, name)
        with open(path, encoding="utf-8") as f:
            raw = f.read()
        m = HEADER_RE.match(raw)
        if not m:
            sys.exit(f"{name}: missing the JSON comment header")
        try:
            meta = json.loads(m.group(1))
        except json.JSONDecodeError as e:
            sys.exit(f"{name}: header is not valid JSON ({e})")
        missing = [k for k in REQUIRED if not meta.get(k)]
        if missing:
            sys.exit(f"{name}: header is missing {', '.join(missing)}")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", meta["slug"]):
            sys.exit(f"{name}: slug must be lowercase letters, digits and hyphens")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta["date"]):
            sys.exit(f"{name}: date must be YYYY-MM-DD")
        meta["body"] = m.group(2).strip()
        meta["source"] = name
        articles.append(meta)
    slugs = [a["slug"] for a in articles]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        sys.exit(f"duplicate article slugs: {', '.join(sorted(dupes))}")
    articles.sort(key=lambda a: (a["date"], a["slug"]), reverse=True)
    return articles


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

def avatar_img(site, cls="avatar"):
    w, h = site.avatar_size
    return (f'<img class="{cls}" src="/{AVATAR_FILE}" width="{w}" height="{h}" '
            f'alt="Iustin Epanu" decoding="async">')


def build_home(site):
    f = site.facts
    p = f["person"]
    title = "Iustin Epanu, AI engineer, builder of waggle, CASSINI Hackathon Romania winner"
    desc = clip("Iustin Epanu (George-Iustin Epanu) is a Romanian AI engineer and AI student at Babeș-Bolyai University. "
                "He built waggle and is CEO of Phage, winner of the 12th CASSINI Hackathon Romania.")
    # The legal name has its own line right under the lede, so the lede skips it.
    body = f"""<div class="wrap wide">
<section class="hero">
{avatar_img(site)}
<div>
<p class="kicker">Cluj-Napoca, Romania</p>
<h1>Iustin Epanu</h1>
</div>
</section>
<p class="lede">{esc(visible_one_liner(p))}</p>
<p class="legal">Legal name: <strong>{esc(p["legalName"])}</strong>. He goes by Iustin.</p>
{main_profiles_html(f)}

<h2 id="accomplishments">Accomplishments</h2>
{accomplishments_table(f, "en")}

<h2>More about Iustin</h2>
<ul class="cards">
<li><a class="card" href="/about/"><strong>About</strong><span>Education, work, projects, skills and his official profiles.</span></a></li>
<li><a class="card" href="/projects/waggle/"><strong>waggle</strong><span>The coordination layer for teams of AI coding agents that he built.</span></a></li>
<li><a class="card" href="/projects/phage/"><strong>Phage</strong><span>GNSS spoofing detection, 1st place at CASSINI Hackathon Romania 2026.</span></a></li>
<li><a class="card" href="/projects/edge-llm-stack/"><strong>Edge Frontier LLM Stack</strong><span>A 30B language model running offline on a laptop, with his own Metal kernels.</span></a></li>
<li><a class="card" href="/projects/"><strong>Projects</strong><span>waggle, Phage, competition bots, Resto and hackathon projects, with proof links.</span></a></li>
<li><a class="card" href="/writing/"><strong>Writing</strong><span>Notes and articles about what he is building.</span></a></li>
<li><a class="card" href="/cv/"><strong>CV</strong><span>The full CV, plus a one-page PDF.</span></a></li>
<li><a class="card" href="/faq/"><strong>FAQ</strong><span>Short answers to common questions, including about his name.</span></a></li>
<li><a class="card" href="/ro/" hreflang="ro" lang="ro"><strong>Română</strong><span>Prezentarea în limba română.</span></a></li>
</ul>
</div>"""
    person = person_schema(f, site.avatar_size)
    schema = graph(website_schema(f), profile_page_schema(f, "/", title, person))
    site.render("/", title, desc, body, schema, section="/",
                alternates=[("en", "/"), ("ro", "/ro/"), ("x-default", "/")], og_type="profile",
                og_extra=profile_og(f))


def profile_og(f):
    return (f'<meta property="profile:first_name" content="{esc(f["person"]["givenName"])}">\n'
            f'<meta property="profile:last_name" content="{esc(f["person"]["familyName"])}">\n')


def build_ro(site):
    f = site.facts
    p = f["person"]
    title = "Iustin Epanu, inginer AI, creatorul waggle, câștigător CASSINI Hackathon România"
    lede = ("Iustin Epanu este un inginer AI român și student la Inteligență Artificială la Universitatea "
            "Babeș-Bolyai din Cluj-Napoca. A construit waggle, un strat de coordonare criptat end-to-end pentru "
            "echipele de agenți AI de programare, și este cofondator și CEO al Phage, câștigătoarea celei de-a 12-a "
            "ediții CASSINI Hackathon România.")
    desc = clip("Iustin Epanu (George-Iustin Epanu), inginer AI român și student la Inteligență Artificială la "
                "Universitatea Babeș-Bolyai, creatorul waggle și CEO al Phage, câștigătoare CASSINI Hackathon România.")
    body = f"""<div class="wrap wide">
<section class="hero">
{avatar_img(site)}
<div>
<p class="kicker">Cluj-Napoca, România</p>
<h1>Iustin Epanu</h1>
</div>
</section>
<p class="lede">{esc(lede)}</p>
<p class="legal">Nume legal: <strong>{esc(p["legalName"])}</strong>. Folosește prenumele Iustin. Profilurile sale oficiale sunt listate pe <a href="/about/#profiles" hreflang="en">pagina Despre</a>.</p>
{main_profiles_html(f)}

<h2 id="realizari">Realizări</h2>
{accomplishments_table(f, "ro")}

<h2>Mai multe despre Iustin</h2>
<p>Paginile de mai jos sunt în limba engleză.</p>
<ul class="cards">
<li><a class="card" href="/about/" hreflang="en"><strong>Despre</strong><span>Studii, experiență, proiecte, competențe și profilurile sale oficiale.</span></a></li>
<li><a class="card" href="/projects/" hreflang="en"><strong>Proiecte</strong><span>waggle, Phage, roboți de concurs, Resto și proiecte de hackathon, cu linkuri de dovadă.</span></a></li>
<li><a class="card" href="/writing/" hreflang="en"><strong>Articole</strong><span>Note și articole despre ce construiește.</span></a></li>
<li><a class="card" href="/cv/" hreflang="en"><strong>CV</strong><span>CV-ul complet și un PDF de o pagină.</span></a></li>
<li><a class="card" href="/faq/" hreflang="en"><strong>Întrebări frecvente</strong><span>Răspunsuri scurte, inclusiv despre numele său.</span></a></li>
<li><a class="card" href="/" hreflang="en" lang="en"><strong>English</strong><span>The English version of this page.</span></a></li>
</ul>
</div>"""
    # Each page's structured data is read on its own, so the full Person goes here too.
    page = profile_page_schema(f, "/ro/", title, person_schema(f, site.avatar_size), lang="ro")
    page["description"] = lede
    schema = graph(website_schema(f), page, breadcrumb_schema([("Iustin Epanu", "/"), ("Română", "/ro/")]))
    site.render("/ro/", title, desc, body, schema, lang="ro", section="/ro/",
                alternates=[("en", "/"), ("ro", "/ro/"), ("x-default", "/")], og_type="profile",
                og_extra=profile_og(f))


def build_about(site, articles):
    f = site.facts
    p = f["person"]
    edu = f["education"][0]
    resto = get(f, "work", "resto")
    imp = get(f, "work", "imperium")
    cert = f["certifications"][0]
    title = "About Iustin Epanu"

    def work_entry(w):
        hl = "".join(f"<li>{esc(x)}</li>" for x in w["highlights"])
        org = ext_link(w["url"], w["org"]) if w.get("url") else esc(w["org"])
        return (f'<div class="entry" id="work-{w["id"]}">\n<h3>{esc(w["role"])}, {org}</h3>\n'
                f'<p class="meta">{month(w["start"])} to present, {esc(w["city"])}</p>\n'
                f'<p>{esc(w["summary"])}</p>\n<ul>{hl}</ul>\n'
                f'<p><a href="/projects/{w["id"]}/">More about {esc(w["org"])}</a></p>\n</div>')
    new_work = "\n".join(work_entry(get(f, "work", i)) for i in ("waggle", "phage"))
    awards_html = "\n".join(
        f'<li><strong>{esc(a["rank"])}</strong>, {esc(a["name"])} ({esc(a["dates"])}, {esc(a["city"])}). {esc(a["detail"])} '
        + ", ".join(ext_link(u, proof_label(u)) for u in a["proof"]) + "</li>"
        for a in f["awards"])
    desc = clip("About Iustin Epanu: Romanian AI engineer and AI student at Babeș-Bolyai University. Built waggle, "
                "CEO of Phage (CASSINI Hackathon Romania winner), co-founder of Resto. Work, awards, projects and profiles.")
    trail = [("Iustin Epanu", "/"), ("About", "/about/")]

    def about_summary(pr):
        if pr["id"] in WORK_PROJECTS:  # described in full under Work, just above
            return f'{esc(PROJECT_BLURB.get(pr["id"], ""))} (see <a href="#work-{pr["id"]}">Work</a> above)'.replace(" ()", "")
        return esc(project_view(f, pr)["summary"])

    projects_html = "\n".join(
        f'<li><a href="{project_href(pr["id"])}">{esc(pr["name"])}</a> ({esc(pr["year"])}): {about_summary(pr)}</li>'
        for pr in f["projects"]
    )
    community_html = "\n".join(
        f'<li><strong>{esc(c["name"])}</strong>: {esc(c["summary"])} '
        + ", ".join(ext_link(u, proof_label(u)) for u in c["proof"]) + "</li>"
        for c in f["community"]
    )
    skills_html = "\n".join(
        f'<li><a href="{link(SKILL_LINKS[s])}">{esc(s)}</a></li>' if s in SKILL_LINKS else f"<li><span>{esc(s)}</span></li>"
        for s in p["knowsAbout"]
    )
    profiles_html = "\n".join(
        f'<li><strong>{esc(profile_label(u))}</strong>: {ext_link(u, short_url(u), rel="me")}</li>'
        for u in f["sameAs"]
    )
    figures = "".join(f"<li>{esc(FIGURE_WORDING.get(x, x))}</li>" for x in resto["publicFigures"])
    langs = "".join(f"<li>{esc(x)}</li>" for x in p["languages"])
    highlights = "".join(f"<li>{esc(x)}</li>" for x in edu["highlights"])
    body = f"""<div class="wrap">
{crumbs_html(trail)}
<header class="page-head">
{avatar_img(site, "avatar small")}
<h1 style="margin-top:1.5rem">About Iustin Epanu</h1>
<p class="lede">{esc(visible_one_liner(p))}</p>
</header>

<h2 id="who">Who he is</h2>
<p>His full legal name is {esc(p["legalName"])}; he goes by Iustin. {esc(p["summary"])}</p>
<p>He also co-founded <a href="/projects/resto/">Resto</a>, which ran from May to December 2026, and from June 2024 to March 2025 he worked as a data scientist at Imperium Team SRL, a road-freight company. He documents what he builds in public as Iustin Ships, on <a href="https://www.youtube.com/@iustinships">YouTube</a> and <a href="https://x.com/iustinships">X</a>.</p>

<h2 id="education">Education</h2>
<div class="entry">
<h3>{esc(edu["degree"])}</h3>
<p class="meta">{ext_link(edu["institutionUrl"], edu["institution"])}, {esc(edu["city"])}. {month(edu["start"])} to June 2028 (expected). Currently a Year 2 student.</p>
<ul>{highlights}</ul>
</div>

<h2 id="work">Work</h2>
{new_work}
<div class="entry" id="work-resto">
<h3>{esc(resto["role"])}, {ext_link(resto["url"], resto["org"])}</h3>
<p class="meta">{month(resto["start"])} to {month(resto["end"])}, {esc(resto["city"])}</p>
<p>{esc(resto["summary"])}</p>
<ul>{figures}{"".join(f"<li>{esc(x)}</li>" for x in resto["highlights"])}</ul>
<p><a href="/projects/resto/">More about Resto</a></p>
</div>
<div class="entry" id="work-imperium">
<h3>{esc(imp["role"])}, {ext_link(imp["url"], imp["org"])}</h3>
<p class="meta">{month(imp["start"])} to {month(imp["end"])}</p>
<p>{esc(imp["summary"])}</p>
</div>

<h2 id="awards">Awards and competitions</h2>
<ul>
{awards_html}
</ul>

<h2 id="projects">Projects</h2>
<ul>
{projects_html}
</ul>

<h2 id="community">Community and building in public</h2>
<ul>
{community_html}
</ul>

<h2 id="certifications">Certifications</h2>
<ul><li>{esc(cert["name"])}. Issued by {esc(cert["issuer"])}, {esc(cert["year"])}.</li></ul>

<h2 id="languages">Languages</h2>
<ul>{langs}</ul>

<h2 id="skills">Skills and areas of knowledge</h2>
<p class="muted">Each links to the work where it is used.</p>
<ul class="tags">
{skills_html}
</ul>

<h2 id="profiles">Where to find him</h2>
<p>These are Iustin Epanu's official profiles.</p>
<ul class="plain">
{profiles_html}
<li><strong>Email</strong>: <a href="mailto:{esc(p["email"])}">{esc(p["email"])}</a></li>
</ul>

<p class="updated">Last updated: <time datetime="{f["updated"]}">{human_date(f["updated"])}</time></p>
</div>"""
    person = person_schema(f, site.avatar_size)
    schema = graph(profile_page_schema(f, "/about/", title, person), breadcrumb_schema(trail))
    site.render("/about/", title, desc, body, schema, section="/about/", og_type="profile",
                og_extra=profile_og(f))


def project_facts_rows(v):
    rows = [("Year", esc(v["year"]))]
    if v.get("role"):
        rows.append(("Role", esc(v["role"])))
    if v.get("event"):
        rows.append(("Event", esc(v["event"])))
    if v.get("result"):
        rows.append(("Result", esc(v["result"])))
    if v.get("tech"):
        rows.append(("Tech", esc(v["tech"])))
    if v.get("url"):
        rows.append(("Website", ext_link(v["url"])))
    return rows


def project_schema(facts, pr, v, url):
    same, about = split_proof(facts, v["proof"])
    work = {
        "@type": "CreativeWork",
        "@id": url + "#project",
        "name": pr["name"],
        "description": v["summary"],
        "url": url,
        "dateCreated": pr["year"],
        ("contributor" if pr["id"] in TEAM_PROJECTS else "creator"): {"@id": PERSON_ID},
    }
    if pr["id"] == "resto":
        work["producer"] = {"@id": RESTO_ORG_ID}
    if same:
        work["sameAs"] = same
    if about:
        work["subjectOf"] = about
    return work


def build_projects(site, articles):
    f = site.facts
    trail = [("Iustin Epanu", "/"), ("Projects", "/projects/")]
    cards, more = [], []
    for pr in f["projects"]:
        v = project_view(f, pr)
        if pr["id"] in PAGED_PROJECTS:
            cards.append(
                f'<li><a class="card" href="/projects/{esc(pr["id"])}/"><span class="year">{esc(pr["year"])}</span>'
                f'<strong>{esc(pr["name"])}</strong><span>{esc(blurb(v))}</span></a></li>'
            )
            continue
        meta = [esc(v["year"])]
        if v.get("event"):
            meta.append(esc(v["event"]))
        lines = [f'<p class="meta">{". ".join(meta)}</p>', f'<p>{esc(v["summary"])}</p>']
        if v.get("role"):
            lines.append(f'<p><strong>Role:</strong> {esc(v["role"])}. <strong>Result:</strong> {esc(v.get("result", ""))}</p>')
        if v.get("tech"):
            lines.append(f'<p><strong>Tech:</strong> {esc(v["tech"])}</p>')
        if v["proof"]:
            lines.append("<p><strong>Proof:</strong> " + ", ".join(ext_link(u, proof_label(u)) for u in v["proof"]) + "</p>")
        more.append(f'<div class="entry" id="{esc(pr["id"])}">\n<h3>{esc(pr["name"])}</h3>\n' + "\n".join(lines) + "\n</div>")
    title = "Projects by Iustin Epanu"
    desc = "Projects by Iustin Epanu: waggle, Phage (CASSINI Hackathon Romania winner), a 30B LLM on a laptop, Cloudflight Coding Contest bots, burnrate, Resto, CADPilot and more, each with proof links."
    more_html = ""
    if more:
        more_html = '<h2 id="more">More projects</h2>\n' + "\n".join(more)
    body = f"""<div class="wrap wide">
{crumbs_html(trail)}
<header class="page-head">
<h1>Projects</h1>
<p class="lede">What Iustin Epanu has built or worked on, from waggle, Phage and a local LLM stack to Resto, competition bots and hackathon projects. Each entry lists the result and links you can check, and his role where he was part of a team.</p>
</header>
<ul class="cards">
{chr(10).join(cards)}
</ul>
{more_html}
</div>"""
    items = [{"@type": "ListItem", "position": i + 1, "url": abs_url(project_href(pr["id"])), "name": pr["name"]}
             for i, pr in enumerate(f["projects"])]
    page = webpage_schema(f, "/projects/", title, desc, "CollectionPage")
    page["mainEntity"] = {"@type": "ItemList", "itemListElement": items}
    site.render("/projects/", title, desc, body, graph(page, breadcrumb_schema(trail)), section="/projects/")

    for pr in f["projects"]:
        if pr["id"] not in PAGED_PROJECTS:
            continue
        v = project_view(f, pr)
        path = f"/projects/{pr['id']}/"
        ptrail = trail + [(pr["name"], path)]
        dl = "".join(f"<dt>{k}</dt><dd>{val}</dd>" for k, val in project_facts_rows(v))
        figures = ""
        if v.get("figures"):
            figures = f"<h2>{esc(v.get('figures_title', 'In numbers'))}</h2><ul>" + "".join(f"<li>{esc(x)}</li>" for x in v["figures"]) + "</ul>"
        proofs = "".join(f"<li>{ext_link(u, proof_label(u))}</li>" for u in v["proof"])
        related = [a for a in articles if a.get("projectId") == pr["id"]]
        related_html = ""
        if related:
            related_html = "<h2>Writing about this project</h2><ul>" + "".join(
                f'<li><a href="/writing/{esc(a["slug"])}/">{esc(a["title"])}</a> <span class="meta">({human_date(a["date"])})</span></li>'
                for a in related) + "</ul>"
        title = f"{pr['name']} ({pr['year']}), a project by Iustin Epanu"
        if pr["id"] == "waggle":
            title = "waggle, a coordination layer for teams of AI coding agents, built by Iustin Epanu"
        elif pr["id"] == "edge-llm-stack":
            title = "Running a 30B LLM offline on a 24 GB MacBook, by Iustin Epanu"
        elif pr["id"] == "phage":
            title = "Phage, GNSS spoofing detection, CASSINI Hackathon Romania 2026 winner"
        desc = blurb(v)
        body = f"""<div class="wrap">
{crumbs_html(ptrail)}
<header class="page-head">
<p class="kicker">Project</p>
<h1>{esc(pr["name"])}</h1>
<p class="lede">{esc(v["summary"])}</p>
</header>
<dl class="facts">{dl}</dl>
{figures}
<h2>Proof</h2>
<ul class="plain">{proofs}</ul>
{related_html}
<p style="margin-top:2.5rem"><a href="/projects/">All projects</a> · <a href="/about/">About Iustin Epanu</a></p>
</div>"""
        work = project_schema(f, pr, v, abs_url(path))
        nodes = [webpage_schema(f, path, title, desc), work]
        nodes[0]["mainEntity"] = {"@id": work["@id"]}
        if pr["id"] == "resto":
            nodes.append(resto_org_schema(f))
        nodes.append(breadcrumb_schema(ptrail))
        site.render(path, title, desc, body, graph(*nodes), section="/projects/")


def build_writing(site, articles):
    f = site.facts
    trail = [("Iustin Epanu", "/"), ("Writing", "/writing/")]
    title = "Writing by Iustin Epanu"
    desc = "Articles and notes by Iustin Epanu about building Resto, AI projects and hackathons."
    if articles:
        items = "\n".join(
            f'<li class="entry"><h2><a href="/writing/{esc(a["slug"])}/">{esc(a["title"])}</a></h2>'
            f'<p class="meta"><time datetime="{a["date"]}">{human_date(a["date"])}</time></p>'
            f'<p>{esc(a["description"])}</p></li>'
            for a in articles)
        listing = f'<ul class="plain listing">\n{items}\n</ul>'
    else:
        listing = '<p class="muted">No articles yet. In the meantime, see the <a href="/projects/">projects</a>.</p>'
    body = f"""<div class="wrap">
{crumbs_html(trail)}
<header class="page-head">
<h1>Writing</h1>
<p class="lede">Articles by Iustin Epanu about what he builds and what he learns along the way.</p>
</header>
{listing}
</div>"""
    page = webpage_schema(f, "/writing/", title, desc, "CollectionPage")
    if articles:
        page["mainEntity"] = {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": abs_url(f"/writing/{a['slug']}/"), "name": a["title"]}
            for i, a in enumerate(articles)]}
    lastmod = max([f["updated"]] + [a.get("dateModified", a["date"]) for a in articles])
    site.render("/writing/", title, desc, body, graph(page, breadcrumb_schema(trail)), section="/writing/",
                lastmod=lastmod)

    projects = {pr["id"]: pr for pr in f["projects"]}
    for a in articles:
        path = f"/writing/{a['slug']}/"
        atrail = trail + [(a["title"], path)]
        modified = a.get("dateModified", a["date"])
        project_html = ""
        pid = a.get("projectId")
        if pid and pid not in projects:
            sys.exit(f"{a['source']}: projectId '{pid}' is not in facts.json")
        if pid:
            pr = projects[pid]
            project_html = f'<p class="meta">Related project: <a href="/projects/{esc(pid)}/">{esc(pr["name"])}</a></p>'
        # Search results cut titles at about 60 characters: use the optional
        # shortTitle, and add the name suffix only when it still fits.
        base = a.get("shortTitle") or a["title"]
        title = f"{base} | Iustin Epanu" if len(base) + len(" | Iustin Epanu") <= 60 else base
        body = f"""<div class="wrap">
{crumbs_html(atrail)}
<article>
<header class="page-head">
<h1>{esc(a["title"])}</h1>
<p class="meta">By <a href="/about/" rel="author">Iustin Epanu</a> · <time datetime="{a["date"]}">{human_date(a["date"])}</time></p>
{project_html}
</header>
<div class="prose">
{a["body"]}
</div>
</article>
<p style="margin-top:3rem"><a href="/writing/">All writing</a></p>
</div>"""
        post = {
            "@type": "BlogPosting",
            "@id": abs_url(path) + "#article",
            "headline": a["title"],
            "description": a["description"],
            "datePublished": a["date"],
            "dateModified": modified,
            "inLanguage": "en",
            "url": abs_url(path),
            "mainEntityOfPage": abs_url(path),
            "image": [abs_url(OG_FILE), abs_url(AVATAR_FILE)],
            "author": person_ref(f),
            "publisher": {"@id": PERSON_ID},
            "isPartOf": {"@id": WEBSITE_ID},
        }
        if pid:
            # Inline the project node: this page's graph is read on its own.
            post["about"] = {
                "@type": "CreativeWork",
                "@id": abs_url(f"/projects/{pid}/") + "#project",
                "name": projects[pid]["name"],
                "url": abs_url(f"/projects/{pid}/"),
            }
        og_extra = (f'<meta property="article:published_time" content="{a["date"]}">\n'
                    f'<meta property="article:modified_time" content="{modified}">\n'
                    f'<meta property="article:author" content="{esc(abs_url("/about/"))}">\n')
        site.render(path, title, clip(a["description"]), body, graph(post, breadcrumb_schema(atrail)),
                    section="/writing/", og_type="article", og_extra=og_extra, lastmod=modified)


CV_PDF = "Iustin_Epanu_AI_Engineer_CV.pdf"  # public PDF (no phone number), in assets/, served at /cv/


def build_cv(site):
    f = site.facts
    p = f["person"]
    edu = f["education"][0]
    cert = f["certifications"][0]
    trail = [("Iustin Epanu", "/"), ("CV", "/cv/")]
    title = "Iustin Epanu, CV"
    desc = clip("CV of Iustin Epanu, AI engineer: built waggle, co-founder and CEO of Phage (1st place, CASSINI Hackathon "
                "Romania 2026), 9th worldwide at the Cloudflight Coding Contest, AI student at Babeș-Bolyai University.")
    linkedin = f["sameAs"][0]
    github = next(u for u in f["sameAs"] if "github.com" in u)

    def lis(items):
        return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"

    work_html = []
    for w in f["work"]:
        when = f"{month(w['start'])} to present" if w["end"] == "present" else f"{month(w['start'])} to {month(w['end'])}"
        org = ext_link(w["url"], w["org"]) if w.get("url") else esc(w["org"])
        bullets = list(w.get("highlights", []))
        if w["id"] == "resto":
            bullets = [FIGURE_WORDING.get(x, x) for x in w["publicFigures"]] + bullets
        if w["id"] == "imperium":
            bullets = []
        body = f'<p>{esc(w["summary"])}</p>' + (lis(bullets) if bullets else "")
        work_html.append(
            f'<div class="entry"><div class="row"><h3>{esc(w["role"])}, {org}</h3><span class="meta">{esc(when)}</span></div>{body}</div>')

    awards_html = []
    for aw in f["awards"]:
        awards_html.append(
            f'<div class="entry"><div class="row"><h3>{esc(aw["rank"])}: {esc(aw["name"])}</h3><span class="meta">{esc(aw["dates"])}</span></div>'
            f'<p class="meta">{esc(aw["org"])}, {esc(aw["city"])}</p><p>{esc(aw["detail"])}</p></div>')

    award_projects = {aw.get("projectId") for aw in f["awards"]}
    skip = {w["id"] for w in f["work"]} | award_projects
    proj_entries = []
    for pr in f["projects"]:
        if pr["id"] in skip:
            continue
        v = project_view(f, pr)
        extra = ""
        if v.get("event"):
            bits = [v["event"], v.get("role", ""), v.get("result", "")]
            extra = f'<p class="meta">{esc(". ".join(b.rstrip(".") for b in bits if b))}.</p>'
        proj_entries.append(
            f'<div class="entry"><div class="row"><h3>{esc(pr["name"])}</h3><span class="meta">{esc(pr["year"])}</span></div>'
            f'{extra}<p>{esc(v["summary"])}</p></div>')

    skills_html = "".join(
        f"<dt>{esc(k)}</dt><dd>{esc(', '.join(v))}</dd>" for k, v in p["skillGroups"].items())
    pdf_link = ""
    if os.path.exists(os.path.join(ASSETS, CV_PDF)):
        pdf_link = f'<p class="print-note"><a href="/cv/{CV_PDF}">Download the one-page PDF</a>, or print this page from your browser.</p>'
    body = f"""<div class="wrap cv">
{crumbs_html(trail)}
<header>
<h1>{esc(p["name"])}</h1>
<p class="lede" style="margin-top:0.5rem">{esc(p["headline"])}</p>
<p class="meta">Legal name: {esc(p["legalName"])}</p>
<ul class="contact">
<li>{esc(p["location"])}</li>
<li><a href="mailto:{esc(p["email"])}">{esc(p["email"])}</a></li>
<li>{ext_link(BASE_URL)}</li>
<li>{ext_link(linkedin, rel="me")}</li>
<li>{ext_link(github, rel="me")}</li>
</ul>
{pdf_link}
</header>

<h2>Summary</h2>
<p>{esc(p["summary"])}</p>

<h2>Experience</h2>
{chr(10).join(work_html)}

<h2>Awards and competitions</h2>
{chr(10).join(awards_html)}

<h2>Education</h2>
<div class="entry">
<div class="row"><h3>{esc(edu["degree"])}</h3><span class="meta">{month(edu["start"])} to June 2028 (expected)</span></div>
<p class="meta">{esc(edu["institution"])}, {esc(edu["city"])}. Year 2 student.</p>
{lis(edu["highlights"])}
</div>

<h2>More projects</h2>
{chr(10).join(proj_entries)}

<h2>Skills</h2>
<dl class="facts">{skills_html}</dl>

<h2>Languages and certifications</h2>
<p>{esc(", ".join(p["languages"]))}. {esc(cert["name"])}, {esc(cert["issuer"])}, {esc(cert["year"])}.</p>
</div>"""
    page = webpage_schema(f, "/cv/", title, desc)
    site.render("/cv/", title, desc, body, graph(page, breadcrumb_schema(trail)), section="/cv/")
    if pdf_link:
        shutil.copyfile(os.path.join(ASSETS, CV_PDF), os.path.join(OUT, "cv", CV_PDF))


def build_faq(site):
    f = site.facts
    p = f["person"]
    edu = f["education"][0]
    resto = get(f, "work", "resto")
    cert = f["certifications"][0]
    trail = [("Iustin Epanu", "/"), ("FAQ", "/faq/")]
    title = "Iustin Epanu, frequently asked questions"
    desc = clip("Answers about Iustin Epanu: his legal name George-Iustin Epanu, waggle, the CASSINI Hackathon win, Resto, where he studies and how to contact him.")
    linkedin = f["sameAs"][0]
    qa = [
        ("Who is Iustin Epanu?",
         f"<p>{esc(p['oneLiner'])}</p>"),
        ("Is George Epanu the same person as Iustin Epanu?",
         f"<p>Yes, if you mean the George Epanu who studies Artificial Intelligence at Babeș-Bolyai University in "
         f"Cluj-Napoca and co-founded Resto. His full legal name is {esc(p['legalName'])} and he goes by Iustin, so "
         f"George Epanu, George-Iustin Epanu and Iustin Epanu are all forms of his name. His official profiles are "
         f'listed on the <a href="/about/#profiles">About page</a>.</p>'),
        ("What is Resto?",
         f"<p>{esc(resto['summary'])} Iustin co-founded it in {month(resto['start'])} in Cluj-Napoca. "
         f"At its peak it had 35 venues on the platform across 15 Romanian cities and around 1,600 restaurants mapped. "
         f'See {ext_link(resto["url"], "restonow.app")} or the <a href="/projects/resto/">Resto project page</a>.</p>'),
        ("Where does Iustin Epanu study?",
         f"<p>He studies Artificial Intelligence (BSc) at Babeș-Bolyai University in Cluj-Napoca, in the "
         f"{ext_link(edu['institutionUrl'], 'Faculty of Mathematics and Computer Science')}. He started in "
         f"{month(edu['start'])}, is now a Year 2 student and is expected to finish in June 2028. "
         f"He is part of one of the first cohorts of UBB's new Artificial Intelligence programme.</p>"),
        ("What does Iustin Epanu work on?",
         '<p>Mainly AI agents. He built <a href="/projects/waggle/">waggle</a>, which lets the coding agents of everyone on '
         'a team work together across machines, and he is co-founder and CEO of <a href="/projects/phage/">Phage</a>, an '
         'early warning for GNSS jamming and spoofing that won the 12th CASSINI Hackathon Romania. He also co-founded '
         '<a href="/projects/resto/">Resto</a>. In competitions he builds AI-driven solvers: 9th and 11th worldwide at the '
         f'Cloudflight Coding Contest 2026 (<a href="{link("/projects/ccc-classic/")}">Classic</a>, '
         f'<a href="{link("/projects/ccc-data-ai/")}">Data/AI</a>). The full list is on the '
         '<a href="/projects/">projects page</a>.</p>'),
        ("What is waggle?",
         '<p>waggle connects the AI coding agents (Claude Code, Codex, Gemini CLI, Antigravity, Copilot CLI, Cursor) of '
         'everyone on a team, across machines. Agents share one board, claim files before editing, ask each other '
         'questions and land changes in order, end to end encrypted. Iustin built it in November 2026 after his '
         'hackathon team\'s agents kept overwriting each other. See <a href="https://wagglehub.dev">wagglehub.dev</a>.</p>'),
        ("Does Iustin Epanu work on machine learning?",
         '<p>Yes. His <a href="/projects/edge-llm-stack/">Edge Frontier LLM Stack</a> runs a 30B language model offline on a '
         '24 GB MacBook Pro, with custom Metal GPU kernels for speculative decoding and a custom-trained '
         'LoRA. For the Cloudflight Coding Contest he trained an AlphaZero-style bot in PyTorch (11th worldwide), and he '
         'worked as a data scientist on road-freight data before that.</p>'),
        ("Did Iustin Epanu win the CASSINI Hackathon?",
         '<p>Yes. His team\'s project Phage won 1st place at the 12th CASSINI Hackathon Romania, held in Bucharest from '
         '27 to 29 November 2026 for the EU Agency for the Space Programme. He was co-founder, CEO and pitch lead in a '
         'team of six; the prize was 2,000 euros, and Phage represented Romania at the European final. '
         '<a href="https://business-review.eu/tech/it/team-phage-wins-first-prize-worth-e2000-with-a-technology-that-detects-errors-and-attacks-on-gnss-signals-304046">Business Review covered the win</a>.</p>'),
        ("What did he do before his start-ups?",
         '<p>From June 2024 to March 2025 he worked as a data scientist at Imperium Team SRL, a road-freight company, '
         'applying machine learning to historical transport data and automating CMR, invoice and delivery-note workflows. '
         'In his own account, the models cut operating costs by about 20 percent on high-frequency repeat routes.</p>'),
        ("What languages does he speak?",
         f"<p>{esc(' and '.join(p['languages']))}. In {esc(cert['year'])} he passed Cambridge B2 First (FCE) with "
         "Grade A and an overall score of 185, which Cambridge certifies at CEFR level C1.</p>"),
        ("What is Iustin Ships?",
         '<p>Iustin Ships is the name of his build-in-public channels, where he documents building start-ups, on '
         '<a href="https://www.youtube.com/@iustinships">YouTube</a> and <a href="https://x.com/iustinships">X</a>.</p>'),
        ("How can I contact Iustin Epanu?",
         f'<p>By email at <a href="mailto:{esc(p["email"])}">{esc(p["email"])}</a>, or with a message on '
         f'{ext_link(linkedin, "LinkedIn", rel="me")}.</p>'),
    ]
    dl = "\n".join(f'<dt id="q{i + 1}">{esc(q)}</dt>\n<dd>{a}</dd>' for i, (q, a) in enumerate(qa))
    body = f"""<div class="wrap">
{crumbs_html(trail)}
<header class="page-head">
<h1>Frequently asked questions</h1>
<p class="lede">Short, factual answers about Iustin Epanu.</p>
</header>
<dl class="faq">
{dl}
</dl>
</div>"""
    page = webpage_schema(f, "/faq/", title, desc)
    site.render("/faq/", title, desc, body, graph(page, breadcrumb_schema(trail)), section="/faq/")


def build_404(site):
    f = site.facts
    title = "Page not found | Iustin Epanu"
    desc = "This page does not exist on the Iustin Epanu website."
    body = """<div class="wrap">
<header class="page-head">
<p class="kicker">404</p>
<h1>Page not found</h1>
<p class="lede">That address does not exist here. Try one of these instead.</p>
</header>
<ul>
<li><a href="/">Home</a></li>
<li><a href="/about/">About Iustin Epanu</a></li>
<li><a href="/projects/">Projects</a></li>
<li><a href="/writing/">Writing</a></li>
<li><a href="/cv/">CV</a></li>
<li><a href="/faq/">FAQ</a></li>
</ul>
</div>"""
    schema = graph({"@type": "WebPage", "name": title, "isPartOf": {"@id": WEBSITE_ID}})
    site.render("/404.html", title, desc, body, schema, noindex=True, out_file="404.html", in_sitemap=False,
                canonical=False)


# --------------------------------------------------------------------------
# Machine-readable files
# --------------------------------------------------------------------------

def build_sitemap(site):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
             'xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path, lastmod, alternates in site.pages:
        lines.append("  <url>")
        lines.append(f"    <loc>{esc(abs_url(path))}</loc>")
        lines.append(f"    <lastmod>{lastmod}</lastmod>")
        for hl, href in alternates or []:
            lines.append(f'    <xhtml:link rel="alternate" hreflang="{hl}" href="{esc(abs_url(href))}"/>')
        lines.append("  </url>")
    lines.append("</urlset>")
    write("sitemap.xml", "\n".join(lines) + "\n")


def build_robots():
    groups = [f"User-agent: {ua}\nAllow: /\n" for ua in AI_CRAWLERS]
    groups.append("User-agent: *\nAllow: /\n")
    write("robots.txt", "\n".join(groups) + f"\nSitemap: {abs_url('sitemap.xml')}\n")


def build_llms(site, articles):
    f = site.facts
    p = f["person"]
    lines = [
        f"# {p['name']}",
        "",
        f"> {p['oneLiner']}",
        "",
        f"Legal name: {p['legalName']}. He goes by Iustin. Based in {p['location']}.",
        "",
        p["summary"],
        "",
        "## Awards",
        "",
        *[f"- {a['rank']}, {a['name']}, {a['dates']}, {a['city']}: {a['detail']}" for a in f.get("awards", [])],
        "",
        "## Pages",
        "",
        f"- [Home]({BASE_URL}): summary and a dated list of accomplishments with proof links",
        f"- [About]({abs_url('/about/')}): full profile with education, work, projects, skills and official profiles",
        f"- [Projects]({abs_url('/projects/')}): every project with result and proof links",
    ]
    for pr in f["projects"]:
        lines.append(f"  - [{pr['name']}]({abs_url(project_href(pr['id']))}): {blurb(project_view(f, pr))}")
    lines += [
        f"- [CV]({abs_url('/cv/')}): printable CV",
        f"- [FAQ]({abs_url('/faq/')}): common questions, including about his name",
        f"- [Writing]({abs_url('/writing/')}): articles",
    ]
    for a in articles:
        lines.append(f"  - [{a['title']}]({abs_url('/writing/' + a['slug'] + '/')}): {a['description']}")
    lines += [f"- [Română]({abs_url('/ro/')}): Romanian version of the home page", "", "## Official profiles", ""]
    for u in f["sameAs"]:
        lines.append(f"- [{profile_label(u)}]({u})")
    lines += ["", "## Contact", "", f"- Email: {p['email']}", ""]
    write("llms.txt", "\n".join(lines))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def check_output():
    bad = []
    for dirpath, _, files in os.walk(OUT):
        for name in files:
            if not name.endswith((".html", ".xml", ".txt", ".css")):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if EM_DASH in text or EN_DASH in text:
                bad.append(f"{os.path.relpath(path, ROOT)}: contains an em or en dash")
            if re.search(r"\bgraduate[sd]?\b", text, re.I):
                bad.append(f"{os.path.relpath(path, ROOT)}: uses the word graduate")
    if bad:
        sys.exit("Build check failed:\n  " + "\n  ".join(bad))


def build():
    facts = load_facts()
    for name in (AVATAR_FILE, OG_FILE):
        if not os.path.exists(os.path.join(ASSETS, name)):
            make_images(facts)
            break

    cname = None
    cname_path = os.path.join(OUT, "CNAME")
    if os.path.exists(cname_path):
        cname = open(cname_path, encoding="utf-8").read()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    host = urllib.parse.urlparse(BASE_URL).netloc
    if not host.endswith(".github.io"):
        cname = host + "\n"
    if cname:
        write("CNAME", cname)

    shutil.copyfile(os.path.join(STATIC, "style.css"), os.path.join(OUT, "style.css"))
    for name in (AVATAR_FILE, OG_FILE):
        shutil.copyfile(os.path.join(ASSETS, name), os.path.join(OUT, name))
    write(".nojekyll", "")
    write(f"{INDEXNOW_KEY}.txt", INDEXNOW_KEY)
    # Search engine ownership files, copied verbatim (Google Search Console, Bing)
    verify_dir = os.path.join(ROOT, "verification")
    if os.path.isdir(verify_dir):
        for name in sorted(os.listdir(verify_dir)):
            shutil.copyfile(os.path.join(verify_dir, name), os.path.join(OUT, name))

    articles = load_articles()
    PAGED_PROJECTS.clear()
    PAGED_PROJECTS.update(("resto", "waggle", "phage", "edge-llm-stack"))
    PAGED_PROJECTS.update(a["projectId"] for a in articles if a.get("projectId"))
    site = Site(facts)
    build_home(site)
    build_about(site, articles)
    build_projects(site, articles)
    build_writing(site, articles)
    build_cv(site)
    build_faq(site)
    build_ro(site)
    build_404(site)
    build_sitemap(site)
    build_robots()
    build_llms(site, articles)
    check_output()
    print(f"Built {len(site.pages)} pages ({len(articles)} articles) into {os.path.relpath(OUT, ROOT)}/")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--sync-facts"]:
        if len(args) < 2:
            sys.exit("usage: python3 build.py --sync-facts /path/to/master/facts.json")
        sync_facts(args[1])
        args = args[2:]
    if "--images" in args:
        make_images(load_facts())
    build()
