"""One-command launcher for the T022 ORCA Web IDE."""
from __future__ import annotations

import argparse
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _wait_and_open_browser(url: str, timeout_s: float = 10.0) -> None:
    """Poll /api/config briefly until the server is ready, then open the default browser."""
    health_url = f"{url}/api/config"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=0.5) as resp:
                if resp.status == 200:
                    break
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.25)
    webbrowser.open(url)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the ORCA Web IDE demo launcher."""
    parser = argparse.ArgumentParser(
        description="Launch the T022 ORCA Web IDE and optionally open it in your browser.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Local TCP port to bind uvicorn (default: 8000).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the server without opening a browser tab automatically.",
    )
    parser.add_argument(
        "--no-reload",
        action="store_true",
        help="Disable automatic server reload when Python files change.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Start uvicorn for app.orca_server:app on 127.0.0.1:<port>."""
    args = parse_args(argv)
    os.chdir(ROOT)

    url = f"http://127.0.0.1:{args.port}"
    print(f"Starting T022 ORCA Web IDE at {url} ...")

    if not args.no_browser:
        opener = threading.Thread(
            target=_wait_and_open_browser,
            args=(url,),
            daemon=True,
        )
        opener.start()

    import uvicorn

    uvicorn.run(
        "app.orca_server:app",
        host="127.0.0.1",
        port=args.port,
        reload=not args.no_reload,
        reload_dirs=[str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "configs")],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
