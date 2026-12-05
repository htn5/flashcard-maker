#!/usr/bin/env python3
"""Tiny always-on helper behind the Chrome bookmark.

  http://127.0.0.1:8799/start   starts the app (dev.sh) if needed, then sends
                                the browser to it once it is ready.
  /ping?id=<tab>&state=open|closed
                                sent by the app's tabs. When the last tab
                                closes, the app and Anki are shut down.

Standard library only; it listens on this computer only.
"""
from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORT = int(os.environ.get("LAUNCHER_PORT", "8799"))
APP_URL = os.environ.get("APP_URL", "http://localhost:3000")
ROOT = Path(__file__).resolve().parent.parent
# What to run. Overridable so it can be tested without starting everything.
COMMAND = os.environ.get("LAUNCH_COMMAND", str(ROOT / "dev.sh"))
QUIT_ANKI = os.environ.get("QUIT_ANKI", "1") == "1"

# A tab closing is confirmed after this long, so a page reload (which
# also "closes" the tab for a moment) does not stop the app.
GRACE_SECONDS = 8
# A tab that stops reporting without saying goodbye (crash, sleep) is dropped
# after this long. Long, because Chrome slows timers in background tabs.
STALE_SECONDS = 180

LOG_FILE = Path(os.environ.get("LAUNCHER_LOG", "/tmp/flashcard-launcher.log"))


def log(message: str) -> None:
    with LOG_FILE.open("a") as handle:
        handle.write(f"{time.strftime('%H:%M:%S')} {message}\n")


lock = threading.Lock()
process: subprocess.Popen | None = None
tabs: dict[str, float] = {}  # tab id -> last time heard from
last_closed_at: float | None = None
ever_opened = False


def running() -> bool:
    return process is not None and process.poll() is None


def start_app() -> None:
    global process, ever_opened, last_closed_at
    with lock:
        if running():
            return
        env = {**os.environ, "NO_BROWSER": "1"}
        # Own session, so the whole tree can be stopped with one signal.
        process = subprocess.Popen(
            [COMMAND], cwd=ROOT, env=env, start_new_session=True
        )
        ever_opened = False
        last_closed_at = None


def listeners(port: int) -> list[int]:
    out = subprocess.run(
        ["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    return [int(pid) for pid in out.split()]


def stop_app() -> None:
    global process
    log("stopping app")
    # An app started by hand (./dev.sh in a terminal) is not our child, so
    # also stop whatever is serving the app's ports.
    for port in (3000, 8000):
        for pid in listeners(port):
            try:
                os.kill(pid, signal.SIGINT)
            except ProcessLookupError:
                pass
    if running():
        os.killpg(process.pid, signal.SIGINT)  # dev.sh cleans up on SIGINT
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
    process = None
    if QUIT_ANKI:
        result = subprocess.run(
            ["osascript", "-e", 'tell application "Anki" to quit'],
            capture_output=True,
            text=True,
            check=False,
        )
        # Anki answers "User canceled (-128)" while it is quitting. It does
        # quit, so that message is not a failure.
        log(f"quit Anki -> code {result.returncode} {result.stderr.strip()}")


def watchdog() -> None:
    global last_closed_at
    while True:
        time.sleep(1)
        with lock:
            now = time.time()
            for tab_id, seen in list(tabs.items()):
                if now - seen > STALE_SECONDS:
                    del tabs[tab_id]
                    last_closed_at = now
            should_stop = (
                ever_opened
                and not tabs
                and last_closed_at is not None
                and now - last_closed_at > GRACE_SECONDS
            )
        if should_stop:
            stop_app()
            with lock:
                last_closed_at = None


START_PAGE = """<!doctype html><meta charset="utf-8"><title>Starting...</title>
<body style="font-family:system-ui;text-align:center;margin-top:20vh">
<h2>Starting Flashcard Maker...</h2><p>The first start loads the translation
model and can take a minute.</p>
<script>
const url = %r;
async function wait() {
  try { await fetch(url, {mode: "no-cors"}); location.replace(url); }
  catch { setTimeout(wait, 1000); }
}
wait();
</script>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code=200, body=b"", content_type="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global ever_opened, last_closed_at
        url = urlparse(self.path)
        query = parse_qs(url.query)

        if url.path == "/start":
            start_app()
            page = (START_PAGE % APP_URL).encode()
            return self.reply(200, page, "text/html; charset=utf-8")

        if url.path == "/ping":
            tab_id = query.get("id", [""])[0]
            state = query.get("state", ["open"])[0]
            log(f"ping {state} tab={tab_id[:8]} tabs={len(tabs)}")
            with lock:
                if state == "closed":
                    tabs.pop(tab_id, None)
                    if not tabs:
                        last_closed_at = time.time()
                elif tab_id:
                    tabs[tab_id] = time.time()
                    ever_opened = True
                    last_closed_at = None
            return self.reply(204)

        self.reply(404)


if __name__ == "__main__":
    threading.Thread(target=watchdog, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
