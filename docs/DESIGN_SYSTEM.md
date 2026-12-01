# Design system

All generated SVGs come from `scripts/build_profile.py`, which holds the tokens below in `THEMES`. Change them there, not in the SVG files.

## Colour tokens

| Token | Dark | Light |
|---|---|---|
| Background | `#0D1117` | `#FFFFFF` |
| Card | `#161B22` | `#F6F8FA` |
| Elevated surface | `#21262D` | `#EAEEF2` |
| Border | `#30363D` | `#D0D7DE` |
| Primary text | `#F0F6FC` | `#1F2328` |
| Secondary text | `#8B949E` | `#59636E` |
| Accent blue | `#58A6FF` | `#0969DA` |
| Success green | `#3FB950` | `#1A7F37` |

Icons placed directly in Markdown (`assets/icons/lucide/`) use one mid blue, `#2F81F7`, because a plain `<img>` cannot switch with the theme.

## Typography

- Display text in SVGs: `Inter, Geist, 'Segoe UI', …, sans-serif`
- Technical labels: `'JetBrains Mono', SFMono-Regular, Consolas, …, monospace`
- Everything else is plain Markdown in GitHub's own font.

SVGs shown through `<img>` cannot load web fonts, so Inter / JetBrains Mono render only where installed; the fallbacks keep the layout.

## Rules

- Light and dark variants for every card, chosen with `<picture>` + `prefers-color-scheme`.
- 10–12 px corner radius, 1 px border, no shadows or glow.
- Blue is the only accent; brand colours only inside technology logos.
- No emojis. Section icons are Lucide (stroke 2); technology logos are Devicon or Simple Icons.
- Text that should be searchable stays in Markdown; every SVG has descriptive `alt` text and an SVG `<title>`.

## Banner

`assets/banners/profile-banner.webp` (2172 × 724, 3:1, ~159 KB) is shown at 100 % width. It is a dark image and is used for both themes. Its text is already part of the image, so nothing is overlaid; the `alt` text repeats it for screen readers and search.

## Layout and card sizes

The README column on a desktop profile page is 831 px wide. Cards use fixed pixel widths so they sit side by side on desktop and stack one per row on phones (GitHub caps images at 100 % width).

| Card | Size |
|---|---|
| Contact button | auto × 46 |
| Focus, tech group, project, status, building, learning | 410 × variable (two per row) |
| Principle | 272 × 128 (three per row) |
| Stats tiles, languages | 880 × variable, shown at 100 % |

Two tech-stack cards that share a row also share a height.

## Type scale inside SVGs

| Use | Size / weight |
|---|---|
| Card title | 16–18 px, 700 |
| Body / description | 14–15 px, 400 |
| Metadata | 12.5–13.5 px |
| Eyebrow labels | 10.5–11 px JetBrains Mono, uppercase, letter-spacing 1.6 |
| Big numbers | 28 px, 700 |

## Status colours

Blue marks the current phase or focus. Green is not used for status, so nothing suggests a live "online" state.

## Licences

- Lucide icons — ISC licence, © Lucide contributors (`assets/icons/lucide-src`, from lucide-static 0.469.0).
- Devicon — MIT licence (`assets/icons/tech-src/*-original*.svg`, from devicon v2.16.0).
- Simple Icons — CC0 (`linux`, `kalilinux`, `flask`, `x` in `assets/icons/tech-src`, from simple-icons 13.21.0). Brand logos remain trademarks of their owners.
