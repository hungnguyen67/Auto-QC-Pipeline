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
INDEX_HTML = WEB_DIR / "index.html"
STYLES_CSS = WEB_DIR / "styles.css"
APP_JS = WEB_DIR / "app.js"

REQUIRED_IDS = [
    # Top Command Bar
    "gate-badge",
    "telemetry-strip",
    "btn-run-qc",
    "btn-export-csv",
    "btn-export-json",
    # Left Activity Bar
    "btn-toggle-sidebar",
    # Left Explorer / Config Sidebar
    "sidebar",
    "select-profile",
    "select-format",
    "select-preset",
    "btn-run-preset",
    "input-file",
    "guideline-drop-zone",
    "btn-download-guideline-template",
    "input-guideline-file",
    "guideline-preview",
    "btn-apply-guideline",
    "btn-clear-guideline",
    "active-source-label",
    "input-images-dir",
    "images-dir-warning",
    "field-ins-seg-dir",
    "input-ins-seg-dir",
    "slider-tol",
    "val-tol",
    "slider-min-w",
    "val-min-w",
    "slider-dup-iou",
    "val-dup-iou",
    "slider-warn-hold",
    "val-warn-hold",
    # Center Main Area
    "main-workspace",
    "view-workbench",
    "viewport-tabs",
    "toggle-show-all",
    "toggle-zoom-crop",
    "toggle-show-repair",
    "btn-zoom-reset",
    "zoom-indicator",
    "viewport-canvas-wrap",
    "overlay-img",
    "viewport-empty",
    "problems-count",
    "filter-severity",
    "filter-category",
    "input-search",
    "problems-list",
    "problems-empty",
    "view-analytics",
    "chart-by-type",
    "chart-by-class",
    "view-consistency",
    "consistency-tbody",
    # Right Inspector Drawer
    "inspector-pane",
    "inspector-empty",
    "inspector-content",
    "warning-review-box",
    "input-review-reason",
    "btn-ack-warning",
    "btn-unack-warning",
    "issue-copy-mode",
    "issue-code-box",
    "btn-copy-issue",
    # Bottom Status Bar
    "status-profile",
    "status-sha",
    "status-coords",
    "status-problem-pos",
    # Toast container
    "toast-container",
]

REQUIRED_DATA_VIEWS = [
    'data-view="workbench"',
    'data-view="analytics"',
    'data-view="consistency"',
]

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


def test_root_serves_orca_index_html_with_required_landmarks() -> None:
    assert INDEX_HTML.is_file(), f"Missing {INDEX_HTML}"
    client = TestClient(orca_server.app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("content-type", "")

    html = resp.text
    assert "<!DOCTYPE html>" in html
    assert '<html lang="vi">' in html
    assert "IBM+Plex+Sans" in html
    assert "JetBrains+Mono" in html
    assert 'href="/static/styles.css"' in html
    assert 'src="/static/app.js' in html
    assert 'type="module"' in html

    for element_id in REQUIRED_IDS:
        assert f'id="{element_id}"' in html, f"Missing landmark id={element_id!r}"

    for data_view in REQUIRED_DATA_VIEWS:
        assert data_view in html, f"Missing {data_view}"

    assert 'id="gate-badge"' in html
    assert 'role="status"' in html
    assert "<svg" in html
    assert 'aria-hidden="true"' in html
    assert "aria-label=" in html
    assert "<label for=" in html
    assert 'id="overlay-img"' in html and 'draggable="false"' in html
    assert 'value="cvat_semantic_seg"' in html
    assert 'value="bdd100k"' in html


def test_guideline_upload_ui_calls_preview_and_requires_confirmation() -> None:
    app_js = APP_JS.read_text(encoding="utf-8")
    assert '"/api/guideline/preview"' in app_js
    assert 'fd.append("guideline_config"' in app_js
    assert "saveConfirmedGuideline" in app_js


def test_styles_css_has_oled_tokens_fonts_and_a11y_rules() -> None:
    assert STYLES_CSS.is_file(), f"Missing {STYLES_CSS}"
    css = STYLES_CSS.read_text(encoding="utf-8")

    expected_tokens = [
        "--orca-bg-void: #090D16",
        "--orca-bg-editor: #0F172A",
        "--orca-bg-panel: #151E2E",
        "--orca-bg-elevated: #1E293B",
        "--orca-border: #283548",
        "--orca-text: #F8FAFC",
        "--orca-text-dim: #94A3B8",
        "--orca-error: #EF4444",
        "--orca-warn: #F59E0B",
        "--orca-pass: #22C55E",
        "--orca-accent: #3B82F6",
    ]
    for token in expected_tokens:
        assert token.lower() in css.lower(), f"Missing CSS token: {token}"

    assert "IBM Plex Sans" in css
    assert "JetBrains Mono" in css
    assert "100vh" in css
    assert "100vw" in css
    assert "overflow: hidden" in css
    assert "1024px" in css
    assert ":focus-visible" in css
    assert "prefers-reduced-motion: reduce" in css
    assert "150ms" in css
    assert "cursor: pointer" in css


def test_no_emoji_characters_in_html_or_css() -> None:
    assert INDEX_HTML.is_file(), f"Missing {INDEX_HTML}"
    assert STYLES_CSS.is_file(), f"Missing {STYLES_CSS}"

    for path in (INDEX_HTML, STYLES_CSS):
        content = path.read_text(encoding="utf-8")
        matches = EMOJI_PATTERN.findall(content)
        assert not matches, f"Found forbidden emoji characters in {path.name}: {matches}"


def test_app_js_served_and_binds_all_api_routes_without_emojis() -> None:
    assert APP_JS.is_file(), f"Missing {APP_JS}"
    client = TestClient(orca_server.app)
    resp = client.get("/static/app.js")
    assert resp.status_code == 200
    assert "javascript" in resp.headers.get("content-type", "")

    js = resp.text
    for token in (
        "escapeHtml",
        "/api/config",
        "/api/presets",
        "/api/run",
        "/api/session/",
        "t022_last_qc_session",
        "t022_qc_uploads",
        "restoreSavedUpload",
        "saveUploadedFile",
        "restoreLastRun",
        "preset_id",
        "/api/overlay/",
        "/api/reviewed",
        "/api/export/",
        "ArrowDown",
        "ArrowUp",
    ):
        assert token in js, f"Missing required binding/token in app.js: {token}"

    matches = EMOJI_PATTERN.findall(js)
    assert not matches, f"Found forbidden emoji characters in app.js: {matches}"


def test_cvat_local_landmarks_and_bindings_present() -> None:
    assert INDEX_HTML.is_file(), f"Missing {INDEX_HTML}"
    assert STYLES_CSS.is_file(), f"Missing {STYLES_CSS}"
    assert APP_JS.is_file(), f"Missing {APP_JS}"

    html = INDEX_HTML.read_text(encoding="utf-8")
    for element_id in (
        "input-cvat-url",
        "input-cvat-job-id",
        "input-cvat-token",
        "btn-cvat-test",
        "btn-cvat-pull",
        "btn-cvat-disconnect",
        "chk-cvat-remember",
        "cvat-history-list",
        "btn-cvat-clear-history",
        "cvat-conn-status",
        "btn-open-cvat-frame",
    ):
        assert f'id="{element_id}"' in html, f"Missing CVAT landmark id={element_id!r}"

    js = APP_JS.read_text(encoding="utf-8")
    for token in (
        "/api/cvat/test",
        "/api/cvat/pull",
        "X-CVAT-Token",
        "cvat_context",
    ):
        assert token in js, f"Missing CVAT binding/token in app.js: {token}"

    for path in (INDEX_HTML, STYLES_CSS, APP_JS):
        content = path.read_text(encoding="utf-8")
        matches = EMOJI_PATTERN.findall(content)
        assert not matches, f"Found forbidden emoji characters in {path.name}: {matches}"


def test_escalation_case_loop_landmarks_and_bindings_present() -> None:
    html = INDEX_HTML.read_text(encoding="utf-8")
    for element_id in (
        "input-actor-name",
        "lane-chip",
        "precedent-banner",
        "input-case-question",
        "btn-open-case",
        "btn-send-message",
        "cases-list",
        "btn-submit-ruling",
    ):
        assert f'id="{element_id}"' in html, f"Missing escalation landmark id={element_id!r}"
    assert 'id="select-actor-role"' not in html
    assert "Người dùng &amp; Vai trò" not in html

    js = APP_JS.read_text(encoding="utf-8")
    for token in ("/api/cases", "/api/precedents", "/api/cases/"):
        assert token in js, f"Missing escalation API binding {token!r} in app.js"

    for path in (INDEX_HTML, STYLES_CSS, APP_JS):
        content = path.read_text(encoding="utf-8")
        matches = EMOJI_PATTERN.findall(content)
        assert not matches, f"Found forbidden emoji characters in {path.name}: {matches}"
