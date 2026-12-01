#!/usr/bin/env python3
"""Build every generated asset and dynamic README section for the profile.

Static assets (from config/profile.json, no network):
  assets/cards/contact-*.svg, focus-*.svg, tech-*.svg, principle-*.svg,
  building.svg, learning.svg                       (each in -dark / -light)
  assets/icons/lucide/*.svg                        (accent-coloured Lucide icons)

Live assets (GitHub API; on any API failure they are left untouched):
  assets/analytics/status-{now,latest}-*.svg, stats-*.svg, languages-*.svg
  assets/projects/<repo>-*.svg
  README.md blocks between <!-- PROFILE:<NAME>:START/END --> markers
  assets/analytics/state.json                     (hash + date of last data change)

Standard library only. Running it twice on unchanged data changes nothing.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
import xml.dom.minidom
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config" / "profile.json").read_text(encoding="utf-8"))
ICONS = ROOT / "assets" / "icons"
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
USER = CONFIG["username"]

SANS = "Inter, Geist, 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES = {
    "dark": {"bg": "#0D1117", "card": "#161B22", "elevated": "#21262D", "border": "#30363D",
             "text": "#F0F6FC", "muted": "#8B949E", "accent": "#58A6FF", "success": "#3FB950"},
    "light": {"bg": "#FFFFFF", "card": "#F6F8FA", "elevated": "#EAEEF2", "border": "#D0D7DE",
              "text": "#1F2328", "muted": "#59636E", "accent": "#0969DA", "success": "#1A7F37"},
}
MARKDOWN_ICON_COLOR = "#2F81F7"  # readable on both themes; used for icons placed in Markdown
MONO_ICON_FILL = {"flask": "text", "x": "text", "linux": "#E7B416", "kalilinux": "#367BF0"}
DARK_RECOLOR = ["#252f3e", "#231f20", "#000000", "#000"]
RADIUS = 12
HALF_W = 410   # two cards per row fit the 831 px README column; they stack on narrow screens
THIRD_W = 272  # three cards per row

GENERATED: list[str] = []


# ================================================================ helpers
def e(text) -> str:
    return escape(str(text), {'"': "&quot;"})


def md(text: str) -> str:
    """Escape API-derived text for Markdown/HTML."""
    text = html.escape(str(text), quote=True)
    return re.sub(r"([\\`*_\[\]|#])", r"\\\1", text)


def safe_url(url: str, prefix: str = "https://") -> str | None:
    return url if isinstance(url, str) and url.startswith(prefix) and '"' not in url else None


def atomic_write(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    os.replace(tmp, path)
    print(f"  wrote {path.relative_to(ROOT).as_posix()}")
    return True


def write_svg(rel: str, content: str) -> None:
    xml.dom.minidom.parseString(content.encode("utf-8"))  # raises on malformed SVG
    GENERATED.append(rel)
    atomic_write(ROOT / rel, content)


def lucide_inner(name: str) -> str:
    raw = (ICONS / "lucide-src" / f"{name}.svg").read_text(encoding="utf-8")
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S).strip()
    return raw.split(">", 1)[1].rsplit("</svg>", 1)[0].strip()


def lucide(name: str, x: float, y: float, size: float, color: str, width: float = 2) -> str:
    return (f'<g transform="translate({x} {y}) scale({size / 24:.4f})" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{lucide_inner(name)}</g>')


def tech_icon(name: str, x: float, y: float, size: float, t: dict) -> str:
    svg = (ICONS / "tech-src" / f"{name}.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S).strip()
    if name in MONO_ICON_FILL:
        fill = MONO_ICON_FILL[name]
        svg = svg.replace("<svg ", f'<svg fill="{t["text"] if fill == "text" else fill}" ', 1)
    elif t is THEMES["dark"]:
        for c in DARK_RECOLOR:
            svg = re.sub(re.escape(c) + r'(?=["; ])', t["text"], svg, flags=re.I)
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="data:image/svg+xml;base64,{data}"/>'


def icon(spec: str, x: float, y: float, size: float, t: dict) -> str:
    if spec.startswith("lucide:"):
        return lucide(spec[7:], x, y, size, t["accent"])
    return tech_icon(spec.removeprefix("tech:"), x, y, size, t)


def text_w(text: str, px: float, mono: bool = False) -> float:
    return len(text) * px * (0.62 if mono else 0.56)


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        if len(cur) + len(w) + (1 if cur else 0) <= max_chars:
            cur = f"{cur} {w}".strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;: ")[: max_chars - 1] + "…"
    return lines


def svg_doc(w: int, h: int, title: str, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{e(title)}"><title>{e(title)}</title>{body}</svg>\n')


def card(w: float, h: float, t: dict, dashed: bool = False) -> str:
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    return (f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{RADIUS}" '
            f'fill="{t["card"]}" stroke="{t["border"]}"{dash}/>')


def label(x, y, s, t, size=11, color=None) -> str:
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" font-weight="600" '
            f'letter-spacing="1.6" fill="{color or t["muted"]}">{e(s.upper())}</text>')


def txt(x, y, s, size, color, weight=400, mono=False, anchor="start") -> str:
    fam = MONO if mono else SANS
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return (f'<text x="{x}" y="{y}"{a} font-family="{fam}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}">{e(s)}</text>')


def chips(items, x0, y0, max_x, t, size=12.5, dashed=False, gap=8, h=26) -> tuple[str, float]:
    out, x, y = [], x0, y0
    for item in items:
        w = text_w(item, size, mono=True) + 22
        if x + w > max_x and x > x0:
            x, y = x0, y + h + 8
        dash = ' stroke-dasharray="3 3"' if dashed else ""
        out.append(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="{h}" rx="{h / 2}" '
                   f'fill="{"none" if dashed else t["elevated"]}" stroke="{t["border"]}"{dash}/>')
        out.append(txt(x + 11, y + h / 2 + size * 0.36, item, size, t["muted"] if dashed else t["text"], mono=True))
        x += w + gap
    return "".join(out), y + h


def fmt_date(iso: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%d %b %Y").lstrip("0")


def themed(name: str, build) -> None:
    for mode, t in THEMES.items():
        write_svg(f"{name}-{mode}.svg", build(t))


# ================================================================ static cards
def contact_button(t, c) -> str:
    w = int(18 + 20 + 10 + text_w(c["label"], 15) + 22)
    body = (card(w, 46, t) + icon(c["icon"], 18, 13, 20, t)
            + txt(48, 28.5, c["label"], 15, t["text"], 600))
    return svg_doc(w, 46, c["label"], body)


def focus_card(t, f) -> str:
    W, H = HALF_W, 132
    body = [card(W, H, t),
            f'<rect x="22" y="22" width="40" height="40" rx="10" fill="{t["elevated"]}" stroke="{t["border"]}"/>',
            lucide(f["icon"], 31, 31, 22, t["accent"]),
            txt(76, 48, f["title"], 18, t["text"], 700)]
    for i, line in enumerate(wrap(f["text"], 44, 2)):
        body.append(txt(22, 92 + i * 21, line, 15, t["muted"]))
    return svg_doc(W, H, f'{f["title"]}: {f["text"]}', "".join(body))


def tech_card(t, g, rows_h) -> str:
    W, H = HALF_W, 64 + rows_h * 42 + 8
    ex = g.get("exploring", False)
    body = [card(W, H, t, dashed=ex), txt(22, 38, g["group"], 16, t["text"], 700)]
    if ex:
        w = len("NOT YET IN PRODUCTION") * (10 * 0.62 + 1.6) + 18
        body.append(f'<rect x="{W - 22 - w:.0f}" y="21" width="{w:.0f}" height="22" rx="11" fill="none" '
                    f'stroke="{t["border"]}" stroke-dasharray="3 3"/>')
        body.append(label(W - 22 - w + 9, 36, "not yet in production", t, 10))
    for i, (name, spec) in enumerate(g["items"]):
        x = 22 + (i % 2) * 196
        y = 60 + (i // 2) * 42
        body.append(icon(spec, x, y, 28, t))
        body.append(txt(x + 40, y + 19, name, 15, t["muted"] if ex else t["text"]))
    alt = f'{g["group"]}: ' + ", ".join(n for n, _ in g["items"])
    return svg_doc(W, H, alt, "".join(body))


def principle_card(t, p) -> str:
    W, H = THIRD_W, 128
    body = [card(W, H, t), lucide(p["icon"], 20, 20, 22, t["accent"]),
            txt(52, 37, p["title"], 15.5, t["text"], 700)]
    for i, line in enumerate(wrap(p["text"], 30, 3)):
        body.append(txt(20, 74 + i * 20, line, 14, t["muted"]))
    return svg_doc(W, H, f'{p["title"]}: {p["text"]}', "".join(body))


def building_card(t, b, H) -> str:
    W = HALF_W
    phases, current = b["phases"], b["phases"].index(b["phase"])
    body = [card(W, H, t), label(22, 34, "personal initiative", t),
            txt(22, 62, b["title"], 18, t["text"], 700), txt(22, 84, b["note"], 13.5, t["muted"])]
    # phase stepper
    x0, x1, y = 34, W - 34, 116
    step = (x1 - x0) / (len(phases) - 1)
    body.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{t["border"]}" stroke-width="2"/>')
    if current:
        body.append(f'<line x1="{x0}" y1="{y}" x2="{x0 + step * current}" y2="{y}" stroke="{t["accent"]}" stroke-width="2"/>')
    for i, ph in enumerate(phases):
        cx = x0 + step * i
        if i < current:
            body.append(f'<circle cx="{cx}" cy="{y}" r="6" fill="{t["accent"]}"/>')
        elif i == current:
            body.append(f'<circle cx="{cx}" cy="{y}" r="9" fill="{t["card"]}" stroke="{t["accent"]}" stroke-width="2"/>'
                        f'<circle cx="{cx}" cy="{y}" r="4" fill="{t["accent"]}"/>')
        else:
            body.append(f'<circle cx="{cx}" cy="{y}" r="6" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="2"/>')
        anchor = "start" if i == 0 else "end" if i == len(phases) - 1 else "middle"
        lx = cx - 12 if i == 0 else cx + 12 if i == len(phases) - 1 else cx
        body.append(txt(lx, y + 30, ph, 12.5, t["accent"] if i == current else t["muted"],
                        700 if i == current else 400, anchor=anchor))
    c, _ = chips(b["tags"], 22, 168, W - 22, t, size=12)
    body.append(c)
    alt = f'{b["title"]} — {b["note"]}. Current phase: {b["phase"]} (of {", ".join(phases)}). {", ".join(b["tags"])}.'
    return svg_doc(W, H, alt, "".join(body))


def building_height(b) -> int:
    _, bottom = chips(b["tags"], 22, 168, HALF_W - 22, THEMES["dark"], size=12)
    return int(bottom + 22)


def learning_card(t, items, H) -> str:
    W = HALF_W
    body = [card(W, H, t), label(22, 34, "learning, not yet expertise", t)]
    for i, it in enumerate(items):
        y = 56 + i * 50
        body.append(f'<rect x="22" y="{y}" width="34" height="34" rx="9" fill="{t["elevated"]}" stroke="{t["border"]}"/>')
        body.append(lucide(it["icon"], 30, y + 8, 18, t["accent"]))
        body.append(txt(70, y + 15, it["title"], 15, t["text"], 600))
        body.append(txt(70, y + 33, it["detail"], 13, t["muted"]))
    alt = "Currently learning: " + "; ".join(f'{i["title"]} ({i["detail"]})' for i in items)
    return svg_doc(W, H, alt, "".join(body))


def build_markdown_icons() -> None:
    for src in sorted((ICONS / "lucide-src").glob("*.svg")):
        out = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
               f'stroke="{MARKDOWN_ICON_COLOR}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
               f'{lucide_inner(src.stem)}</svg>\n')
        atomic_write(ICONS / "lucide" / src.name, out)


def build_static() -> None:
    build_markdown_icons()
    for c in CONFIG["contact"]:
        themed(f"assets/cards/contact-{c['key']}", lambda t, c=c: contact_button(t, c))
    for f in CONFIG["focus"]:
        themed(f"assets/cards/focus-{f['key']}", lambda t, f=f: focus_card(t, f))
    groups = CONFIG["tech_stack"]
    for i in range(0, len(groups), 2):  # cards side by side share a height
        pair = groups[i:i + 2]
        rows = max((len(g["items"]) + 1) // 2 for g in pair)
        for g in pair:
            themed(f"assets/cards/tech-{g['key']}", lambda t, g=g, r=rows: tech_card(t, g, r))
    for p in CONFIG["principles"]:
        themed(f"assets/cards/principle-{p['key']}", lambda t, p=p: principle_card(t, p))
    b, learn = CONFIG["building"], CONFIG["learning"]
    H = max(building_height(b), 56 + len(learn) * 50 + 12)
    themed("assets/cards/building", lambda t: building_card(t, b, H))
    themed("assets/cards/learning", lambda t: learning_card(t, learn, H))


# ================================================================ live data
def api(url: str, body: dict | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-builder",
               "X-GitHub-Api-Version": "2022-11-28"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch() -> dict:
    user = api(f"https://api.github.com/users/{USER}")
    repos = [r for r in api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&sort=pushed")
             if not r.get("private")]
    st = CONFIG["stats"]
    own = [r for r in repos if r["name"] not in st["exclude_repos"] and not (st["exclude_forks"] and r["fork"])]
    langs: dict[str, int] = {}
    releases = []
    for r in own:
        for lang, n in api(r["languages_url"]).items():
            if lang not in st["exclude_languages"]:
                langs[lang] = langs.get(lang, 0) + n
        for rel in api(f'{r["url"]}/releases?per_page=5'):
            if not rel.get("draft") and rel.get("published_at"):
                releases.append({"repo": r["name"], "tag": rel["tag_name"], "name": rel.get("name") or rel["tag_name"],
                                 "date": rel["published_at"], "url": rel["html_url"], "prerelease": rel.get("prerelease")})
    events = api(f"https://api.github.com/users/{USER}/events/public?per_page=100")
    contributions = None
    if TOKEN:
        try:
            q = {"query": "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{totalContributions}}}}",
                 "variables": {"l": USER}}
            contributions = api("https://api.github.com/graphql", q)["data"]["user"]["contributionsCollection"][
                "contributionCalendar"]["totalContributions"]
        except Exception as ex:  # optional tile
            print(f"  ! contributions unavailable: {ex}", file=sys.stderr)
    articles = list(CONFIG["articles"]["items"])
    rss = CONFIG["articles"].get("rss_url")
    if rss and safe_url(rss):
        try:
            with urllib.request.urlopen(urllib.request.Request(rss, headers={"User-Agent": "profile-readme-builder"}), timeout=30) as r:
                root = ET.fromstring(r.read())
            for it in root.iter("item"):
                articles.append({"title": it.findtext("title", ""), "url": it.findtext("link", ""),
                                 "date": it.findtext("pubDate", "")})
        except Exception as ex:
            print(f"  ! RSS unavailable, keeping manual articles only: {ex}", file=sys.stderr)
    return {"user": user, "repos": repos, "own": own, "langs": langs, "releases": releases, "events": events,
            "contributions": contributions, "articles": articles,
            "stars": sum(r["stargazers_count"] for r in repos if not r["fork"])}


# ================================================================ live cards
def stats_card(t, d) -> str:
    tiles = [("folder-git-2", d["user"]["public_repos"], "Public repositories"),
             ("star", d["stars"], "Stars on my repos"),
             ("users", d["user"]["followers"], "Followers"),
             ("user-round", d["user"]["following"], "Following")]
    if d["contributions"] is not None:
        tiles.append(("activity", d["contributions"], "Contributions, 12 months"))
    W, H, GAP = 880, 120, 12
    tw = (W - GAP * (len(tiles) - 1)) / len(tiles)
    p, alt = [], []
    for i, (ic, value, lab) in enumerate(tiles):
        x = i * (tw + GAP)
        cx = x + tw / 2
        p.append(f'<rect x="{x + 0.5:.1f}" y="0.5" width="{tw - 1:.1f}" height="{H - 1}" rx="{RADIUS}" '
                 f'fill="{t["card"]}" stroke="{t["border"]}"/>')
        p.append(lucide(ic, cx - 11, 18, 22, t["accent"]))
        p.append(txt(round(cx, 1), 76, f"{value:,}", 28, t["text"], 700, anchor="middle"))
        p.append(txt(round(cx, 1), 100, lab, 13, t["muted"], anchor="middle"))
        alt.append(f"{lab}: {value:,}")
    return svg_doc(W, H, "GitHub statistics. " + "; ".join(alt), "".join(p))


def languages_card(t, d) -> str:
    W = 880
    total = sum(d["langs"].values()) or 1
    ranked = sorted(d["langs"].items(), key=lambda kv: (-kv[1], kv[0]))
    top = ranked[: CONFIG["stats"]["top_languages"]]
    other = total - sum(n for _, n in top)
    items = [(k, n / total) for k, n in top] + ([("Other", other / total)] if other > 0 else [])
    colors = CONFIG["language_colors"]
    H = 100 + ((len(items) - 1) // 4) * 24 + 26
    p = [f'<defs><clipPath id="bar"><rect x="24" y="60" width="{W - 48}" height="10" rx="5"/></clipPath></defs>',
         card(W, H, t), txt(24, 38, "Most used languages", 16, t["text"], 700),
         txt(W - 24, 38, "share of code bytes in my public repositories", 13, t["muted"], anchor="end"),
         '<g clip-path="url(#bar)">']
    x = 24.0
    for name, share in items:
        w = (W - 48) * share
        p.append(f'<rect x="{x:.2f}" y="60" width="{w + 0.5:.2f}" height="10" fill="{colors.get(name, t["muted"])}"/>')
        x += w
    p.append("</g>")
    col_w = (W - 48) / 4
    for i, (name, share) in enumerate(items):
        lx, ly = 24 + (i % 4) * col_w, 102 + (i // 4) * 24
        p.append(f'<circle cx="{lx + 5:.1f}" cy="{ly - 5}" r="5" fill="{colors.get(name, t["muted"])}"/>')
        p.append(f'<text x="{lx + 17:.1f}" y="{ly}" font-family="{SANS}" font-size="14" fill="{t["text"]}">{e(name)} '
                 f'<tspan fill="{t["muted"]}">{share * 100:.1f}%</tspan></text>')
    return svg_doc(W, H, "Most used languages: " + ", ".join(f"{n} {s * 100:.1f}%" for n, s in items), "".join(p))


def project_card(t, proj, repo) -> str:
    W, H = HALF_W, 204
    desc = repo.get("description") or proj.get("description") or ""
    lang = proj.get("language") or repo.get("language") or ""
    colors = CONFIG["language_colors"]
    status = "Archived" if repo.get("archived") else proj.get("status")
    p = [card(W, H, t), lucide(proj["icon"], 22, 22, 20, t["accent"]),
         txt(52, 38, proj["title"], 17, t["accent"], 700), lucide("external-link", W - 40, 22, 18, t["muted"])]
    for i, line in enumerate(wrap(desc, 46, 3)):
        p.append(txt(22, 72 + i * 22, line, 14.5, t["muted"]))
    x, y = 22, 134
    if lang:
        p.append(f'<circle cx="{x + 6}" cy="{y + 13}" r="6" fill="{colors.get(lang, t["muted"])}"/>')
        p.append(txt(x + 18, y + 18, lang, 14, t["text"], 600))
        x += 18 + text_w(lang, 14) + 18
    c, _ = chips([g for g in proj["tags"] if g != lang], x, y, W - 22, t, size=12)
    p.append(c)
    meta = f'Last push {fmt_date(repo["pushed_at"])}' if repo.get("pushed_at") else ""
    if status:
        meta += f" · {status}"
    if repo.get("stargazers_count"):
        meta += f' · {repo["stargazers_count"]} stars'
    p.append(f'<line x1="22" y1="172" x2="{W - 22}" y2="172" stroke="{t["border"]}"/>')
    p.append(txt(22, 192, meta, 12.5, t["muted"], mono=True))
    return svg_doc(W, H, f'{proj["title"]}: {desc} ({lang}; {", ".join(proj["tags"])}). {meta}', "".join(p))


def latest_push(d) -> dict | None:
    excl = CONFIG["activity"]["exclude_repos"]
    cands = [r for r in d["own"] if r["name"] not in excl and r.get("pushed_at")]
    return max(cands, key=lambda r: r["pushed_at"]) if cands else None


def status_rows(t, rows, W=HALF_W) -> str:
    """Card with stacked label / value / detail rows; labels sit in a fixed left column."""
    H = 20 + len(rows) * 58
    p = [card(W, H, t)]
    for i, (lab, value, detail, accent) in enumerate(rows):
        y = 22 + i * 58
        if i:
            p.append(f'<line x1="22" y1="{y - 6}" x2="{W - 22}" y2="{y - 6}" stroke="{t["border"]}"/>')
        p.append(label(22, y + 19, lab, t, 10.5))
        p.append(txt(132, y + 19, value, 15.5, t["text"], 700))
        if detail:
            if accent:
                p.append(f'<circle cx="136" cy="{y + 36}" r="4" fill="{t["accent"]}"/>')
            p.append(txt(148 if accent else 132, y + 40.5, detail, 13.5, t["accent"] if accent else t["muted"], 600 if accent else 400))
    return "".join(p), H


def fit(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def status_now(t) -> str:
    s = CONFIG["status"]
    body, H = status_rows(t, [("focus", s["focus"], s["focus_detail"], False),
                              ("building", s["building"], f'Phase: {s["phase"]}', True)])
    return svg_doc(HALF_W, H, f'Current focus: {s["focus"]} {s["focus_detail"]}. Building: {s["building"]}, phase {s["phase"]}.', body)


def status_latest(t, d) -> str:
    lp = latest_push(d)
    rel = max(d["releases"], key=lambda r: r["date"]) if d["releases"] else None
    body, H = status_rows(t, [
        ("last push", fit(lp["name"], 30) if lp else "None", fmt_date(lp["pushed_at"]) if lp else "", False),
        ("release", fit(f'{rel["repo"]} {rel["tag"]}', 30) if rel else "None yet",
         fmt_date(rel["date"]) if rel else "No public releases", False)])
    alt = (f'Latest public push: {lp["name"]} on {fmt_date(lp["pushed_at"])}. ' if lp else "") +           (f'Latest release: {rel["repo"]} {rel["tag"]}.' if rel else "No public releases yet.")
    return svg_doc(HALF_W, H, alt, body)


# ================================================================ dynamic Markdown
def ic(name: str, size: int = 16) -> str:
    return f'<img src="assets/icons/lucide/{name}.svg" width="{size}" height="{size}" alt="" />'


def activity_block(d) -> str:
    cfg = CONFIG["activity"]
    owners = set(cfg["owners"])
    by_name = {r["full_name"]: r for r in d["repos"]}
    items = []

    def ok(full: str) -> bool:
        owner, _, name = full.partition("/")
        r = by_name.get(full)
        return owner in owners and name not in cfg["exclude_repos"] and r is not None and not r["fork"]

    for ev in d["events"]:
        full = ev["repo"]["name"]
        if not ok(full) or ev.get("actor", {}).get("login", "").endswith("[bot]"):
            continue
        pl, r = ev["payload"], by_name[full]
        if ev["type"] == "CreateEvent" and pl.get("ref_type") == "repository":
            items.append((ev["created_at"], "folder-plus", "New repository", r["name"], r["html_url"], r.get("description") or ""))
        elif ev["type"] == "ReleaseEvent" and pl.get("action") == "published":
            rel = pl["release"]
            items.append((ev["created_at"], "tag", f'Released {rel["tag_name"]}', r["name"], rel["html_url"], rel.get("name") or ""))
        elif ev["type"] == "PullRequestEvent" and pl.get("action") in ("opened", "closed"):
            pr = pl["pull_request"]
            if pl["action"] == "closed" and not pr.get("merged"):
                continue
            kind = "Merged pull request" if pl["action"] == "closed" else "Opened pull request"
            items.append((ev["created_at"], "git-pull-request", kind, r["name"], pr["html_url"], pr.get("title") or ""))
    # last push per repository (from the repository API: this is the push time, not an edit time)
    for r in d["own"]:
        if ok(r["full_name"]) and r.get("pushed_at"):
            items.append((r["pushed_at"], "git-commit-horizontal", "Pushed changes", r["name"], r["html_url"], r.get("description") or ""))
    # one entry per repository per day, keeping the most specific event
    rank = {"folder-plus": 0, "tag": 0, "git-pull-request": 1, "git-commit-horizontal": 2}
    seen, out = set(), []
    for it in sorted(items, key=lambda i: (i[0][:10], -rank[i[1]], i[0]), reverse=True):
        key = (it[3], it[0][:10])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    lines = []
    for when, icon_name, kind, repo, url, desc in out[: cfg["max_entries"]]:
        if not safe_url(url, "https://github.com/"):
            continue
        short = desc if len(desc) <= 90 else desc[:89].rstrip() + "…"
        lines.append(f'{ic(icon_name)}&nbsp; <b>{kind}</b> · <a href="{url}">{md(repo)}</a> · {fmt_date(when)}'
                     + (f'<br /><sub>{md(short)}</sub>' if short else ""))
    return "\n\n".join(lines) if lines else "<sub>No recent public activity.</sub>"


def releases_block(d) -> str:
    rels = sorted(d["releases"], key=lambda r: r["date"], reverse=True)[: CONFIG["releases"]["max_entries"]]
    rels = [r for r in rels if safe_url(r["url"], "https://github.com/")]
    if not rels:
        return ""  # section hidden
    rows = [f'{ic("tag")}&nbsp; <b>{md(r["repo"])}</b> <a href="{r["url"]}">{md(r["tag"])}</a>'
            f'{" (pre-release)" if r["prerelease"] else ""} · {fmt_date(r["date"])}' for r in rels]
    return f'<h2>{ic("tag", 22)}&nbsp;Latest releases</h2>\n\n' + "\n\n".join(rows)


def articles_block(d) -> str:
    arts = [a for a in d["articles"] if a.get("title") and safe_url(a.get("url", ""))]
    arts = arts[: CONFIG["articles"]["max_entries"]]
    if not arts:
        return ""  # section hidden
    rows = [f'{ic("newspaper")}&nbsp; <a href="{a["url"]}">{md(a["title"])}</a>' for a in arts]
    return f'<h2>{ic("newspaper", 22)}&nbsp;Technical articles</h2>\n\n' + "\n\n".join(rows)


def recent_projects_block(d) -> str:
    cfg = CONFIG["recently_active"]
    featured = {p["repo"] for p in CONFIG["projects"]}
    excl = set(CONFIG["activity"]["exclude_repos"])
    cutoff = datetime.now(timezone.utc) - timedelta(days=cfg["days"])
    cands = [r for r in d["own"] if r["name"] not in featured | excl and not r.get("archived")
             and r.get("pushed_at") and datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00")) >= cutoff]
    cands.sort(key=lambda r: r["pushed_at"], reverse=True)
    links = [f'<a href="{r["html_url"]}">{md(r["name"])}</a>' for r in cands[: cfg["max"]]
             if safe_url(r["html_url"], "https://github.com/")]
    return f'<sub>Also recently active: {" · ".join(links)}</sub>' if links else ""


def stamp_block(changed: str) -> str:
    return (f'<sub>Status comes from <code>config/profile.json</code> and public GitHub data. '
            f'Profile data last changed {changed} (UTC); this is not a live online indicator.</sub>')


def replace_block(text: str, name: str, block: str) -> str:
    start, end = f"<!-- PROFILE:{name}:START -->", f"<!-- PROFILE:{name}:END -->"
    if start not in text or end not in text:
        print(f"  ! README markers for {name} not found", file=sys.stderr)
        return text
    inner = f"\n{block}\n" if block else "\n"
    return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: f"{start}{inner}{end}", text, flags=re.S)


# ================================================================ main
def build_live(d) -> None:
    rendered: dict[str, str] = {}
    for mode, t in THEMES.items():
        rendered[f"assets/analytics/stats-{mode}.svg"] = stats_card(t, d)
        rendered[f"assets/analytics/languages-{mode}.svg"] = languages_card(t, d)
        rendered[f"assets/analytics/status-now-{mode}.svg"] = status_now(t)
        rendered[f"assets/analytics/status-latest-{mode}.svg"] = status_latest(t, d)
    by_name = {r["name"]: r for r in d["repos"]}
    for proj in CONFIG["projects"]:
        repo = by_name.get(proj["repo"])
        if repo is None:
            print(f"  ! featured repo not public/found: {proj['repo']}", file=sys.stderr)
            continue
        for mode, t in THEMES.items():
            rendered[f"assets/projects/{proj['repo']}-{mode}.svg"] = project_card(t, proj, repo)
    blocks = {"ACTIVITY": activity_block(d), "RELEASES": releases_block(d), "ARTICLES": articles_block(d),
              "RECENT_PROJECTS": recent_projects_block(d)}

    # The "last changed" date moves only when the data itself changes, so an
    # unchanged day produces no diff and no commit.
    digest = hashlib.sha256(json.dumps([rendered, blocks], sort_keys=True).encode()).hexdigest()
    state_path = ROOT / "assets/analytics/state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if state.get("hash") != digest:
        state = {"hash": digest, "changed": datetime.now(timezone.utc).strftime("%d %b %Y").lstrip("0")}
    blocks["STAMP"] = stamp_block(state["changed"])

    for rel, svg in rendered.items():
        write_svg(rel, svg)
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    for name, block in blocks.items():
        text = replace_block(text, name, block)
    atomic_write(readme, text)
    atomic_write(state_path, json.dumps(state, indent=2) + "\n")


def main() -> int:
    print("static assets")
    build_static()
    if "--static-only" in sys.argv:
        return 0
    print("live data")
    try:
        d = fetch()
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as ex:
        print(f"  ! GitHub API failed, keeping previous live assets: {ex}", file=sys.stderr)
        return 0
    build_live(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
