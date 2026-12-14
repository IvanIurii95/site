#!/usr/bin/env python3
"""Build the static site into public/ from site.json.

    python3 scripts/build.py [--config site.json] [--out public]

Fails (exit 1) when developer_name or contact_email is empty: a privacy policy
without a real contact is rejected by Google Play. app-ads.txt is written only
when admob_publisher_id is set. Stdlib only. Docs: README.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
PUB_ID_RE = re.compile(r"^pub-\d{10,20}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Google's certification authority id for AdMob; fixed by the app-ads.txt spec.
GOOGLE_CERT_ID = "f08c47fec0942fa0"


class SiteError(Exception):
    pass


def load(config_path: Path) -> dict:
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SiteError(f"Cannot read {config_path}: {error}") from error
    validate(config)
    return config


def validate(config: dict) -> None:
    if not config.get("developer_name", "").strip():
        raise SiteError("developer_name is empty in site.json")
    if not EMAIL_RE.match(config.get("contact_email", "")):
        raise SiteError("contact_email is empty or invalid in site.json")
    pub_id = config.get("admob_publisher_id", "")
    if pub_id and not PUB_ID_RE.match(pub_id):
        raise SiteError(f"admob_publisher_id {pub_id!r} must look like pub-1234567890123456")
    seen: set[str] = set()
    for app in config.get("apps", []):
        name = app.get("name", "")
        if not NAME_RE.match(name):
            raise SiteError(f"Invalid app name {name!r}")
        if name in seen:
            raise SiteError(f"Duplicate app {name!r}")
        seen.add(name)
        if not app.get("display_name", "").strip():
            raise SiteError(f"App {name!r} has no display_name")
        dt.date.fromisoformat(app.get("policy_effective_date", ""))


def render(template: str, **values: str) -> str:
    # Values are escaped here, so templates can never inject markup.
    out = template
    for key, value in values.items():
        out = out.replace("{" + key + "}", value)
    leftover = re.findall(r"\{[a-z_]+\}", out)
    if leftover:
        raise SiteError(f"Unfilled template fields: {sorted(set(leftover))}")
    return out


def build(config: dict, out_dir: Path) -> list[Path]:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    written: list[Path] = []

    def write(relative: str, content: str) -> None:
        path = out_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written.append(path)

    esc = {
        "developer_name": html.escape(config["developer_name"]),
        "contact_email": html.escape(config["contact_email"]),
    }
    privacy_template = (TEMPLATES / "privacy.html").read_text(encoding="utf-8")
    items = []
    for app in config.get("apps", []):
        name = app["name"]
        display = html.escape(app["display_name"])
        write(
            f"{name}/privacy/index.html",
            render(
                privacy_template,
                display_name=display,
                effective_date=app["policy_effective_date"],
                **esc,
            ),
        )
        store = app.get("play_url")
        store_link = f' · <a href="{html.escape(store)}">Google Play</a>' if store else ""
        items.append(f'<li>{display} — <a href="{name}/privacy/">Privacy policy</a>{store_link}</li>')

    write(
        "index.html",
        render(
            (TEMPLATES / "index.html").read_text(encoding="utf-8"),
            app_items="\n".join(items),
            **esc,
        ),
    )
    write("style.css", (TEMPLATES / "style.css").read_text(encoding="utf-8"))
    if config.get("admob_publisher_id"):
        write("app-ads.txt", f"google.com, {config['admob_publisher_id']}, DIRECT, {GOOGLE_CERT_ID}\n")
    if config.get("domain"):
        write("CNAME", config["domain"].strip() + "\n")
    # Pages would otherwise run Jekyll and drop files it does not know.
    write(".nojekyll", "")
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--config", type=Path, default=ROOT / "site.json")
    parser.add_argument("--out", type=Path, default=ROOT / "public")
    args = parser.parse_args(argv)
    try:
        config = load(args.config)
        written = build(config, args.out)
    except (SiteError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if not config.get("admob_publisher_id"):
        print("warning: admob_publisher_id empty, app-ads.txt not written", file=sys.stderr)
    for path in written:
        print(path.relative_to(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
