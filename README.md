# Apps site (public)

Static site on GitHub Pages: privacy policy per app + `app-ads.txt`.
This repo is **public** (free GitHub Pages requires it): never commit anything
but what the site shows. Process docs: `/home/navi/home_tz/mobile-dev/hq/docs/SITE.md`.

```
site.json            the only input: developer, contact, AdMob publisher id, apps
templates/           privacy.html, index.html, style.css
scripts/build.py     site.json -> public/
.github/workflows/   build + deploy to Pages on every push to main
```

## Add an app

Append to `apps` in `site.json`, then push:

```json
{"name": "water_tracker", "display_name": "Water Tracker",
 "policy_effective_date": "2026-12-14", "play_url": null}
```

The policy URL becomes `https://<domain>/<name>/privacy/`: the same value as
`[site].base_url` in `hq/hq.toml` + `/<name>/privacy/`, which new apps embed.

## Local check

```bash
uv run pytest -q
python3 scripts/build.py && python3 -m http.server -d public 8000
```

The build fails while `developer_name` / `contact_email` are empty — by design.
The privacy text in `templates/privacy.html` is a starting template, not legal
advice: review it, and update it when an app adds an SDK or collects new data.
