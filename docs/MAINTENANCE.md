# Maintenance

## Layout of the README

| Part | Maintained by |
|---|---|
| Banner (`assets/banners/profile-banner.webp`) | You. Source image kept as `profile-banner-original.png` |
| Contact buttons, focus, tech stack, building, learning, principle cards | `config/profile.json` → `scripts/build_profile.py` |
| About me, section headings, notes | You, directly in `README.md` |
| Status cards, stats, languages, project cards | Script, from GitHub API + config |
| Blocks between `<!-- PROFILE:<NAME>:START -->` and `<!-- PROFILE:<NAME>:END -->` | Script only. Do not edit inside markers |

Markers: `STAMP`, `RECENT_PROJECTS`, `ANALYTICS` (static pictures, left alone), `ACTIVITY`, `RELEASES`, `ARTICLES`. An empty `RELEASES` or `ARTICLES` block means the section is hidden.

## Automation

`.github/workflows/update-profile.yml` runs:

- daily at 00:30 UTC (06:00 Sri Lanka),
- on demand (Actions → Update profile assets → Run workflow),
- on pushes to `main` that change `config/`, `scripts/` or the workflow.

It uses only the built-in `GITHUB_TOKEN` (permission `contents: write`), Python's standard library and two SHA-pinned actions. It commits only when a generated file changed, with the message `chore(bot): refresh profile data from GitHub API`. These commits are automation, not engineering work. Commits made with `GITHUB_TOKEN` do not start new workflow runs, so there is no loop.

The script never creates commits, releases or activity on other repositories. It only reads public data.

### No timestamp churn

`assets/analytics/state.json` stores a hash of all generated live content and the date it last changed. The "Profile data last changed" line uses that date, so a day with no new data produces no diff and no commit. Running the script twice in a row changes nothing.

### Failures

If any GitHub API call fails (outage, rate limit), the script keeps every previously generated live file and exits successfully. Every SVG is parsed as XML before it is written, and files are replaced atomically.

## Data sources and metric definitions

| Shown | Source | Note |
|---|---|---|
| Public repositories | `GET /users/{user}` → `public_repos` | Includes this profile repository. Logged in, GitHub also counts your private repositories, so you may see a higher number than visitors do |
| Stars on my repos | Sum of `stargazers_count` over own non-fork public repos | The "Stars" tab on GitHub counts repositories **you** starred, a different metric |
| Followers / Following | `GET /users/{user}` | |
| Contributions, 12 months | GraphQL `contributionCalendar.totalContributions` | Same calendar as the native graph. Private contributions appear only if enabled in your GitHub settings. Can lag the native graph by up to a day |
| Languages | `GET /repos/{repo}/languages` summed over own public non-fork repos | Excludes this repository and `stats.exclude_languages` (Flutter platform boilerplate) |
| Last push | Repository `pushed_at` | Time of the last push to any branch, not a commit date |
| Recent activity | Repository `pushed_at` + public events (new repositories, releases, opened/merged PRs) | Only repositories owned by `activity.owners`; forks, this repository and bots excluded; one entry per repository per day; max 5. Organization repositories (e.g. company work) are excluded on purpose |
| Latest releases | `GET /repos/{repo}/releases` (published, non-draft) | Hidden when there are none |
| Articles | `articles.items` and optional `articles.rss_url` | Hidden when there are none |
| Focus, building phase, learning | `config/profile.json` | Hand-maintained. Phases: Planning, Designing, In development, Released (+ Maintained/Archived if you add them) |

GitHub's public events API only returns about the last 90 days, and push events no longer include commit counts, so the timeline says "Pushed changes" rather than inventing a number.

## Common edits

- **Change the building phase:** edit `status.phase` and `building.phase` in `config/profile.json`. Once the project has a public repository, set `building.repo` and `building.note`.
- **Feature a different project:** edit `projects`, then add or remove the matching `<picture>` in `README.md`. Optional per project: `language`, `status`, `description`.
- **Add an article:** add `{ "title": "...", "url": "https://..." }` to `articles.items`, or set `articles.rss_url`.
- **Add a technology:** put its SVG in `assets/icons/tech-src/` and add `["Label", "file-name"]` (or `"lucide:icon-name"`) to a `tech_stack` group.
- **Show organization activity:** add the organization login to `activity.owners`. Make sure nothing confidential is public there first.
- **Replace the banner:** overwrite `profile-banner-original.png`, then regenerate the WebP (see below).

## Running locally

```sh
python scripts/build_profile.py --static-only                    # config-driven cards only
GITHUB_TOKEN=$(gh auth token) python scripts/build_profile.py   # everything, with contribution count
```

Banner WebP (needs Pillow; not used in CI):

```sh
python -c "from PIL import Image; Image.open('assets/banners/profile-banner-original.png').convert('RGB').save('assets/banners/profile-banner.webp','WEBP',quality=88,method=6)"
```
