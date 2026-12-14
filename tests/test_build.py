from __future__ import annotations

import json
from pathlib import Path

import pytest

import build
from build import SiteError

VALID = {
    "domain": "apps.example.com",
    "developer_name": "Dev <Studio>",
    "contact_email": "dev@example.com",
    "admob_publisher_id": "pub-1234567890123456",
    "apps": [
        {
            "name": "water",
            "display_name": "Water & Co",
            "policy_effective_date": "2026-12-14",
            "play_url": "https://play.google.com/store/apps/details?id=com.example.water",
        }
    ],
}


def write_config(tmp_path: Path, **overrides: object) -> Path:
    path = tmp_path / "site.json"
    path.write_text(json.dumps({**VALID, **overrides}), encoding="utf-8")
    return path


def test_full_build(tmp_path: Path) -> None:
    out = tmp_path / "public"
    assert build.main(["--config", str(write_config(tmp_path)), "--out", str(out)]) == 0

    privacy = (out / "water/privacy/index.html").read_text(encoding="utf-8")
    assert "Water &amp; Co" in privacy
    assert "Dev &lt;Studio&gt;" in privacy, "developer name must be escaped"
    assert "mailto:dev@example.com" in privacy
    assert "2026-12-14" in privacy
    assert (out / "app-ads.txt").read_text() == (
        "google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0\n"
    )
    assert (out / "CNAME").read_text() == "apps.example.com\n"
    assert (out / ".nojekyll").exists()
    assert 'href="water/privacy/"' in (out / "index.html").read_text(encoding="utf-8")


def test_no_publisher_id_skips_app_ads(tmp_path: Path) -> None:
    out = tmp_path / "public"
    assert (
        build.main(["--config", str(write_config(tmp_path, admob_publisher_id="")), "--out", str(out)]) == 0
    )
    assert not (out / "app-ads.txt").exists()


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"developer_name": ""}, "developer_name"),
        ({"contact_email": ""}, "contact_email"),
        ({"contact_email": "not-an-email"}, "contact_email"),
        ({"admob_publisher_id": "ca-app-pub-123"}, "admob_publisher_id"),
        (
            {"apps": [{"name": "Bad Name", "display_name": "x", "policy_effective_date": "2026-01-01"}]},
            "name",
        ),
        (
            {"apps": [{"name": "a1", "display_name": "x", "policy_effective_date": "2026-01-01"}] * 2},
            "Duplicate",
        ),
    ],
)
def test_validation(overrides: dict, message: str) -> None:
    with pytest.raises(SiteError, match=message):
        build.validate({**VALID, **overrides})


def test_bad_date(tmp_path: Path) -> None:
    config = write_config(
        tmp_path, apps=[{"name": "a1", "display_name": "x", "policy_effective_date": "soon"}]
    )
    assert build.main(["--config", str(config), "--out", str(tmp_path / "p")]) == 1


def test_repo_site_json_is_not_publishable_yet() -> None:
    # Guards against shipping a policy without real contact details.
    with pytest.raises(SiteError):
        build.load(build.ROOT / "site.json")
