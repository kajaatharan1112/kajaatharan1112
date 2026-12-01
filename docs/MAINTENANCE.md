# Maintenance

## How it updates

`.github/workflows/update-profile.yml` runs daily (00:30 UTC) and on demand (Actions → Update profile assets → Run workflow). It runs `scripts/build_profile.py` with the built-in `GITHUB_TOKEN` and commits only if a file changed.

If the GitHub API fails, the script keeps the previous stats, language, project and activity files and still exits successfully.

## What is generated

| File | Source |
|---|---|
| `assets/banners/header-*.svg` | `config/profile.json` (name, headline, tagline, role) |
| `assets/cards/tech-stack-*.svg` | `config/profile.json` → `tech_stack`, `architecture_chips` |
| `assets/analytics/stats-*.svg` | GitHub API: public repos, stars on own repos, followers, following, contributions in the last year |
| `assets/analytics/languages-*.svg` | GitHub API: bytes per language over own public, non-fork repos, minus `stats.exclude_languages` |
| `assets/projects/<repo>-*.svg` | GitHub API repo description + `config/profile.json` → `projects` |
| README between `<!-- ACTIVITY:START -->` and `<!-- ACTIVITY:END -->` | The 5 most recently pushed public repos |

Do not edit generated files by hand; change the config or the script.

## Common edits

- **Change a featured project:** edit `projects` in `config/profile.json`, and the matching `<picture>` block in `README.md`.
- **Add a technology:** drop its SVG in `assets/icons/tech-src/` and add `["Label", "file-name"]` to a `tech_stack` group. Then update the tech stack `alt` text in `README.md`.
- **Move a topic from Exploring to Architecture:** move it between the two lists in `architecture_chips`.
- **Update the "Currently building" status:** edit the text in `README.md` (it is plain Markdown).

## Running locally

```sh
python scripts/build_profile.py                 # everything (uses the API)
python scripts/build_profile.py --static-only   # banner, tech stack, icons only
GITHUB_TOKEN=$(gh auth token) python scripts/build_profile.py   # includes contribution count
```
