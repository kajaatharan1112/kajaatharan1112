#!/usr/bin/env python3
"""Build every generated asset for the GitHub profile README.

Static assets (always rebuilt, no network):
  assets/banners/header-{dark,light}.svg
  assets/cards/tech-stack-{dark,light}.svg
  assets/icons/lucide/*.svg              (accent-coloured copies of Lucide icons)

Live assets (need the GitHub API; skipped and left untouched if the API fails):
  assets/analytics/stats-{dark,light}.svg
  assets/analytics/languages-{dark,light}.svg
  assets/projects/<repo>-{dark,light}.svg
  README.md section between <!-- ACTIVITY:START --> and <!-- ACTIVITY:END -->

Standard library only. Set GITHUB_TOKEN for higher rate limits and the
contribution count (GraphQL needs a token; without one that tile is hidden).
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config" / "profile.json").read_text(encoding="utf-8"))
ICONS_SRC = ROOT / "assets" / "icons"
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

SANS = "Inter, Geist, 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES = {
    "dark": {
        "bg": "#0D1117", "card": "#161B22", "elevated": "#21262D", "border": "#30363D",
        "text": "#F0F6FC", "muted": "#8B949E", "accent": "#58A6FF", "success": "#3FB950",
        "grid": "#58A6FF", "grid_opacity": "0.07",
    },
    "light": {
        "bg": "#FFFFFF", "card": "#F6F8FA", "elevated": "#EAEEF2", "border": "#D0D7DE",
        "text": "#1F2328", "muted": "#59636E", "accent": "#0969DA", "success": "#1A7F37",
        "grid": "#0969DA", "grid_opacity": "0.06",
    },
}
# Mid-tone blue that reads on both GitHub themes; used for icons placed in Markdown.
MARKDOWN_ICON_COLOR = "#2F81F7"

# Monochrome logos and the colour to paint them with ("text" = theme text colour).
MONO_ICON_FILL = {"flask": "text", "x": "text", "linux": "#E7B416", "kalilinux": "#367BF0"}
# Dark fills inside multi-colour logos that disappear on a dark background.
DARK_RECOLOR = ["#252f3e", "#231f20", "#000000", "#000"]


# ----------------------------------------------------------------- helpers
def e(text) -> str:
    return escape(str(text), {'"': "&quot;"})


def write_if_changed(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"  wrote {path.relative_to(ROOT).as_posix()}")
    return True


def lucide_inner(name: str) -> str:
    raw = (ICONS_SRC / "lucide-src" / f"{name}.svg").read_text(encoding="utf-8")
    body = raw.split(">", 2)[2] if raw.startswith("<!--") else raw.split(">", 1)[1]
    return body.rsplit("</svg>", 1)[0].strip()


def lucide(name: str, x: float, y: float, size: float, color: str, width: float = 2) -> str:
    s = size / 24
    return (f'<g transform="translate({x} {y}) scale({s:.4f})" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{lucide_inner(name)}</g>')


def tech_icon(name: str, x: float, y: float, size: float, t: dict) -> str:
    svg = (ICONS_SRC / "tech-src" / f"{name}.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S).strip()
    if name in MONO_ICON_FILL:
        fill = MONO_ICON_FILL[name]
        fill = t["text"] if fill == "text" else fill
        svg = svg.replace("<svg ", f'<svg fill="{fill}" ', 1)
    elif t is THEMES["dark"]:
        for c in DARK_RECOLOR:
            svg = re.sub(re.escape(c) + r'(?=["; ])', t["text"], svg, flags=re.I)
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (f'<image x="{x}" y="{y}" width="{size}" height="{size}" '
            f'href="data:image/svg+xml;base64,{data}"/>')


def text_w(text: str, px: float, mono: bool = False) -> float:
    """Rough rendered width; good enough for layout of short labels."""
    return len(text) * px * (0.62 if mono else 0.56)


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= max_chars:
            cur = f"{cur} {w}".strip()
        else:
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


# ----------------------------------------------------------------- static
def banner(t: dict) -> str:
    W, H = 880, 232
    c = CONFIG
    p = []
    p.append(f'<defs><pattern id="g" width="24" height="24" patternUnits="userSpaceOnUse">'
             f'<path d="M24 0H0V24" fill="none" stroke="{t["grid"]}" stroke-width="1"/></pattern>'
             f'<linearGradient id="fade" x1="0" x2="1"><stop offset="0.35" stop-color="#fff" stop-opacity="0"/>'
             f'<stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient>'
             f'<mask id="m"><rect width="{W}" height="{H}" fill="url(#fade)"/></mask>'
             f'<clipPath id="r"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12"/></clipPath></defs>')
    p.append(f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{t["card"]}" stroke="{t["border"]}"/>')
    p.append(f'<g clip-path="url(#r)"><rect width="{W}" height="{H}" fill="url(#g)" opacity="{t["grid_opacity"]}" mask="url(#m)"/></g>')

    # left: typography
    p.append(f'<rect x="40" y="44" width="3" height="16" rx="1.5" fill="{t["accent"]}"/>')
    p.append(f'<text x="54" y="57" font-family="{MONO}" font-size="12" font-weight="600" letter-spacing="4" fill="{t["muted"]}">{e(c["eyebrow"])}</text>')
    p.append(f'<text x="38" y="108" font-family="{SANS}" font-size="40" font-weight="700" letter-spacing="-0.5" fill="{t["text"]}">{e(c["name"])}</text>')
    p.append(f'<text x="40" y="142" font-family="{SANS}" font-size="19" font-weight="600" fill="{t["accent"]}">{e(c["headline"])}</text>')
    p.append(f'<text x="40" y="171" font-family="{SANS}" font-size="15" fill="{t["muted"]}">{e(c["tagline"])}</text>')
    p.append(f'<circle cx="45" cy="199" r="4.5" fill="{t["success"]}"/>')
    p.append(f'<text x="58" y="203.5" font-family="{MONO}" font-size="13" fill="{t["text"]}">{e(c["role"])}</text>')

    # right: minimal request-path diagram (gateway -> modules -> database)
    def node(x, y, w, label, icon):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="34" rx="7" fill="{t["bg"]}" stroke="{t["border"]}"/>'
                + lucide(icon, x + 10, y + 9, 16, t["accent"], 2)
                + f'<text x="{x+33}" y="{y+21.5}" font-family="{MONO}" font-size="11.5" fill="{t["text"]}">{e(label)}</text>')

    line = f'fill="none" stroke="{t["border"]}" stroke-width="1.5"'
    p.append(f'<path d="M688 66V86M688 86H632V104M688 86H744V104" {line}/>')
    p.append(f'<path d="M632 138V156H688V172M744 138V156H688" {line}/>')
    for cx, cy in [(688, 86), (688, 156)]:
        p.append(f'<circle cx="{cx}" cy="{cy}" r="3" fill="{t["accent"]}"/>')
    p.append(node(628, 32, 120, "api-gateway", "shield-check"))
    p.append(node(578, 104, 108, "identity", "lock"))
    p.append(node(694, 104, 108, "tenant-a", "layers"))
    p.append(node(628, 172, 120, "postgres", "database"))
    return svg_doc(W, H, f'{c["name"]} — {c["headline"]}. {c["tagline"]} {c["role"]}.', "".join(p))


def tech_stack(t: dict) -> str:
    W, ROW, LABEL_W, PAD = 880, 46, 176, 16
    groups = CONFIG["tech_stack"]
    chips = CONFIG["architecture_chips"]
    rows = len(groups) + 2
    H = PAD * 2 + rows * ROW
    p = [f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>',
         f'<line x1="{LABEL_W}" y1="1" x2="{LABEL_W}" y2="{H-1}" stroke="{t["border"]}"/>']
    alt = []
    y = PAD
    for i, g in enumerate(groups):
        cy = y + ROW / 2
        p.append(f'<text x="24" y="{cy+5}" font-family="{SANS}" font-size="14" font-weight="600" fill="{t["text"]}">{e(g["group"])}</text>')
        x = LABEL_W + 24
        for label, icon in g["items"]:
            p.append(tech_icon(icon, x, cy - 11, 22, t))
            p.append(f'<text x="{x+30}" y="{cy+4.5}" font-family="{SANS}" font-size="13" fill="{t["text"]}">{e(label)}</text>')
            x += 30 + text_w(label, 13) + 30
        alt.append(f'{g["group"]}: ' + ", ".join(lbl for lbl, _ in g["items"]))
        y += ROW
        p.append(f'<line x1="1" y1="{y}" x2="{W-1}" y2="{y}" stroke="{t["border"]}" stroke-opacity="0.7"/>')

    for label, items, dashed in [("Architecture", chips["used"], False), ("Exploring", chips["exploring"], True)]:
        cy = y + ROW / 2
        p.append(f'<text x="24" y="{cy+5}" font-family="{SANS}" font-size="14" font-weight="600" fill="{t["text"]}">{e(label)}</text>')
        x = LABEL_W + 24
        for chip in items:
            w = text_w(chip, 12, mono=True) + 22
            dash = ' stroke-dasharray="3 3"' if dashed else ""
            fill = "none" if dashed else t["elevated"]
            color = t["muted"] if dashed else t["text"]
            p.append(f'<rect x="{x}" y="{cy-12}" width="{w:.0f}" height="24" rx="12" fill="{fill}" stroke="{t["border"]}"{dash}/>')
            p.append(f'<text x="{x+11}" y="{cy+4}" font-family="{MONO}" font-size="12" fill="{color}">{e(chip)}</text>')
            x += w + 8
        alt.append(f'{label}: ' + ", ".join(items))
        y += ROW
        if label == "Architecture":
            p.append(f'<line x1="1" y1="{y}" x2="{W-1}" y2="{y}" stroke="{t["border"]}" stroke-opacity="0.7"/>')
    return svg_doc(W, H, "Technology stack. " + ". ".join(alt), "".join(p))


def build_markdown_icons() -> None:
    for src in sorted((ICONS_SRC / "lucide-src").glob("*.svg")):
        body = lucide_inner(src.stem)
        out = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
               f'stroke="{MARKDOWN_ICON_COLOR}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
               f'{body}</svg>\n')
        write_if_changed(ICONS_SRC / "lucide" / src.name, out)


# ----------------------------------------------------------------- live data
def api(url: str, body: dict | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-builder"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch() -> dict:
    u = CONFIG["username"]
    user = api(f"https://api.github.com/users/{u}")
    repos = api(f"https://api.github.com/users/{u}/repos?per_page=100&type=owner&sort=pushed")
    repos = [r for r in repos if not r.get("private")]
    st = CONFIG["stats"]
    counted = [r for r in repos if r["name"] not in st["exclude_repos"]
               and not (st["exclude_forks"] and r["fork"])]
    langs: dict[str, int] = {}
    for r in counted:
        for lang, n in api(r["languages_url"]).items():
            if lang not in st["exclude_languages"]:
                langs[lang] = langs.get(lang, 0) + n
    contributions = None
    if TOKEN:
        try:
            q = {"query": "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{totalContributions}}}}",
                 "variables": {"l": u}}
            res = api("https://api.github.com/graphql", q)
            contributions = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
        except Exception as ex:  # contribution tile is optional
            print(f"  ! contributions unavailable: {ex}", file=sys.stderr)
    return {
        "user": user, "repos": repos, "langs": langs, "contributions": contributions,
        "stars": sum(r["stargazers_count"] for r in repos if not r["fork"]),
    }


def stats_card(t: dict, d: dict) -> str:
    tiles = [
        ("folder-git-2", d["user"]["public_repos"], "Public repositories"),
        ("star", d["stars"], "Stars received"),
        ("users", d["user"]["followers"], "Followers"),
        ("user-round", d["user"]["following"], "Following"),
    ]
    if d["contributions"] is not None:
        tiles.append(("activity", d["contributions"], "Contributions, past year"))
    W, H, GAP = 880, 112, 12
    tw = (W - GAP * (len(tiles) - 1)) / len(tiles)
    p, alt = [], []
    for i, (icon, value, label) in enumerate(tiles):
        x = i * (tw + GAP)
        cx = x + tw / 2
        p.append(f'<rect x="{x+0.5:.1f}" y="0.5" width="{tw-1:.1f}" height="{H-1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>')
        p.append(lucide(icon, cx - 10, 18, 20, t["accent"]))
        p.append(f'<text x="{cx:.1f}" y="70" text-anchor="middle" font-family="{SANS}" font-size="26" font-weight="700" fill="{t["text"]}">{value:,}</text>')
        p.append(f'<text x="{cx:.1f}" y="93" text-anchor="middle" font-family="{SANS}" font-size="12" fill="{t["muted"]}">{e(label)}</text>')
        alt.append(f"{label}: {value:,}")
    return svg_doc(W, H, "GitHub statistics. " + "; ".join(alt), "".join(p))


def languages_card(t: dict, d: dict) -> str:
    W, H = 880, 0  # H is set once the legend size is known
    total = sum(d["langs"].values()) or 1
    ranked = sorted(d["langs"].items(), key=lambda kv: -kv[1])
    top = ranked[: CONFIG["stats"]["top_languages"]]
    other = total - sum(n for _, n in top)
    items = [(k, n / total) for k, n in top] + ([("Other", other / total)] if other > 0 else [])
    colors = CONFIG["language_colors"]
    p = [f'<defs><clipPath id="bar"><rect x="24" y="58" width="{W-48}" height="10" rx="5"/></clipPath></defs>',
         f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>',
         f'<text x="24" y="36" font-family="{SANS}" font-size="14" font-weight="600" fill="{t["text"]}">Most used languages</text>',
         f'<text x="{W-24}" y="36" text-anchor="end" font-family="{SANS}" font-size="12" fill="{t["muted"]}">share of code bytes across public repositories</text>',
         '<g clip-path="url(#bar)">']
    x = 24.0
    for name, share in items:
        w = (W - 48) * share
        col = colors.get(name, t["muted"])
        p.append(f'<rect x="{x:.2f}" y="58" width="{w + 0.5:.2f}" height="10" fill="{col}"/>')
        x += w
    p.append("</g>")
    col_w = (W - 48) / 4
    for i, (name, share) in enumerate(items):
        lx = 24 + (i % 4) * col_w
        ly = 94 + (i // 4) * 22
        p.append(f'<circle cx="{lx+5:.1f}" cy="{ly-4}" r="5" fill="{colors.get(name, t["muted"])}"/>')
        p.append(f'<text x="{lx+16:.1f}" y="{ly}" font-family="{SANS}" font-size="12.5" fill="{t["text"]}">{e(name)} '
                 f'<tspan fill="{t["muted"]}">{share*100:.1f}%</tspan></text>')
    H = 94 + ((len(items) - 1) // 4) * 22 + 24
    p[1] = f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>'
    alt = ", ".join(f"{n} {s*100:.1f}%" for n, s in items)
    return svg_doc(W, H, f"Most used languages: {alt}", "".join(p))


def project_card(t: dict, proj: dict, repo: dict) -> str:
    W, H = 430, 150
    desc = repo.get("description") or ""
    lang = proj.get("language") or repo.get("language") or ""
    colors = CONFIG["language_colors"]
    p = [f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>',
         lucide(proj["icon"], 20, 20, 18, t["accent"]),
         f'<text x="48" y="34" font-family="{SANS}" font-size="15" font-weight="600" fill="{t["accent"]}">{e(proj["title"])}</text>',
         lucide("external-link", W - 36, 20, 16, t["muted"])]
    for i, line in enumerate(wrap(desc, 56, 3)):
        p.append(f'<text x="20" y="{64 + i*19}" font-family="{SANS}" font-size="13" fill="{t["muted"]}">{e(line)}</text>')
    x, y = 20, 112
    tags = [g for g in proj["tags"] if g != lang]
    if lang:
        p.append(f'<circle cx="{x+6}" cy="{y+12}" r="5" fill="{colors.get(lang, t["muted"])}"/>')
        p.append(f'<text x="{x+17}" y="{y+16.5}" font-family="{SANS}" font-size="12.5" fill="{t["text"]}">{e(lang)}</text>')
        x += 17 + text_w(lang, 12.5) + 16
    for tag in tags:
        w = text_w(tag, 11.5, mono=True) + 20
        p.append(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="24" rx="12" fill="{t["elevated"]}" stroke="{t["border"]}"/>')
        p.append(f'<text x="{x+10}" y="{y+16}" font-family="{MONO}" font-size="11.5" fill="{t["text"]}">{e(tag)}</text>')
        x += w + 8
    if repo.get("stargazers_count"):
        p.append(lucide("star", W - 58, y + 4, 15, t["muted"]))
        p.append(f'<text x="{W-38}" y="{y+16}" font-family="{SANS}" font-size="12.5" fill="{t["muted"]}">{repo["stargazers_count"]}</text>')
    return svg_doc(W, H, f'{proj["title"]}: {desc} ({", ".join([lang] + tags)})', "".join(p))


def activity_markdown(d: dict) -> str:
    cfg = CONFIG["activity"]
    repos = [r for r in d["repos"] if r["name"] not in cfg["exclude_repos"] and not r["fork"]]
    repos.sort(key=lambda r: r["pushed_at"] or "", reverse=True)
    rows = []
    for r in repos[: cfg["max_entries"]]:
        when = datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00")).strftime("%d %b %Y")
        desc = (r.get("description") or "").replace("|", "/").strip()
        rows.append(f'| [{r["name"]}]({r["html_url"]}) | {e(desc) or "—"} | {when} |')
    if not rows:
        return "_No recent public activity._"
    return "| Repository | About | Updated |\n|---|---|---|\n" + "\n".join(rows)


def update_readme(block: str) -> None:
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    start, end = "<!-- ACTIVITY:START -->", "<!-- ACTIVITY:END -->"
    if start not in text or end not in text:
        print("  ! activity markers not found in README.md", file=sys.stderr)
        return
    new = re.sub(re.escape(start) + r".*?" + re.escape(end), f"{start}\n{block}\n{end}", text, flags=re.S)
    write_if_changed(path, new)


# ----------------------------------------------------------------- main
def main() -> int:
    print("static assets")
    build_markdown_icons()
    for mode, t in THEMES.items():
        write_if_changed(ROOT / f"assets/banners/header-{mode}.svg", banner(t))
        write_if_changed(ROOT / f"assets/cards/tech-stack-{mode}.svg", tech_stack(t))

    if "--static-only" in sys.argv:
        return 0
    print("live assets")
    try:
        d = fetch()
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as ex:
        print(f"  ! GitHub API failed, keeping previous live assets: {ex}", file=sys.stderr)
        return 0
    by_name = {r["name"]: r for r in d["repos"]}
    for mode, t in THEMES.items():
        write_if_changed(ROOT / f"assets/analytics/stats-{mode}.svg", stats_card(t, d))
        write_if_changed(ROOT / f"assets/analytics/languages-{mode}.svg", languages_card(t, d))
        for proj in CONFIG["projects"]:
            repo = by_name.get(proj["repo"])
            if repo is None:
                print(f"  ! project repo not public/found: {proj['repo']}", file=sys.stderr)
                continue
            write_if_changed(ROOT / f"assets/projects/{proj['repo']}-{mode}.svg", project_card(t, proj, repo))
    update_readme(activity_markdown(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
