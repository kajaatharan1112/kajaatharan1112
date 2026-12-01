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

## Card sizes

| Card | Size |
|---|---|
| Header banner | 880 × 232 |
| Tech stack | 880 × variable (46 px rows) |
| Stats tiles | 880 × 112 |
| Languages | 880 × variable |
| Project card | 430 × 150 (two per row at 49 %) |

## Licences

- Lucide icons — ISC licence, © Lucide contributors (`assets/icons/lucide-src`, from lucide-static 0.469.0).
- Devicon — MIT licence (`assets/icons/tech-src/*-original*.svg`, from devicon v2.16.0).
- Simple Icons — CC0 (`linux`, `kalilinux`, `flask`, `x` in `assets/icons/tech-src`, from simple-icons 13.21.0). Brand logos remain trademarks of their owners.
