from __future__ import annotations

import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import orca_server  # noqa: E402

WEB_DIR = ROOT / "app" / "web"
LANDING_HTML = WEB_DIR / "landing.html"
LANDING_CSS = WEB_DIR / "landing.css"
LANDING_JS = WEB_DIR / "landing.js"

EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F700-\U0001F77F"
    "\U0001F780-\U0001F7FF"
    "\U0001F800-\U0001F8FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA00-\U0001FA6F"
    "\U0001FA70-\U0001FAFF"
    "\u2600-\u26FF"
    "\u2700-\u27BF"
    "\uFE0F"
    "]+",
    flags=re.UNICODE,
)


def test_landing_route_serves_html_with_landmarks() -> None:
    """Verify GET /landing serves semantic HTML with required fonts, links, and inline SVG."""
    client = TestClient(orca_server.app)
    resp = client.get("/landing")
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("content-type", "")

    html = resp.text
    assert "<header" in html
    assert "<main" in html
    assert "<footer" in html
    assert 'href="/"' in html
    assert "/static/landing.css" in html
    assert "/static/landing.js" in html
    assert "IBM+Plex+Sans" in html
    assert "JetBrains+Mono" in html
    assert "<svg" in html


def test_landing_css_and_js_served_and_accessible() -> None:
    """Verify landing CSS and JS static routes are served with DESIGN.md and a11y rules."""
    client = TestClient(orca_server.app)
    css_resp = client.get("/static/landing.css")
    assert css_resp.status_code == 200

    css = css_resp.text
    for token in ("#f4f3ee", "#1e3a5f"):
        assert token in css.lower(), f"Missing DESIGN.md token {token.upper()} in landing.css"
    for rule in (":focus-visible", "prefers-reduced-motion: reduce", "cursor: pointer"):
        assert rule in css, f"Missing accessibility/interaction rule {rule!r} in landing.css"

    js_resp = client.get("/static/landing.js")
    assert js_resp.status_code == 200
    assert "javascript" in js_resp.headers.get("content-type", "")


def test_landing_assets_have_zero_emojis() -> None:
    """Verify landing HTML, CSS, and JS contain zero emoji characters."""
    for path in (LANDING_HTML, LANDING_CSS, LANDING_JS):
        assert path.is_file(), f"Missing {path}"
        content = path.read_text(encoding="utf-8")
        matches = EMOJI_PATTERN.findall(content)
        assert not matches, f"Found forbidden emoji characters in {path.name}: {matches}"
