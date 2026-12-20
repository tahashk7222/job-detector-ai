"""Start a temporary local Streamlit server, check health, then stop it."""

from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    process = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(root / "streamlit_app.py"),
            "--server.address=127.0.0.1", f"--server.port={port}",
            "--server.headless=true", "--browser.gatherUsageStats=false",
            "--server.fileWatcherType=none",
        ],
        cwd=root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    # A local request should never be routed through a system HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if process.poll() is not None:
                print("FAIL: Streamlit exited before becoming healthy.")
                return 1
            try:
                with opener.open(f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as response:
                    healthy = response.status == 200 and response.read().strip() == b"ok"
                if healthy:
                    with opener.open(f"http://127.0.0.1:{port}/", timeout=2) as response:
                        if response.status == 200:
                            print("PASS: Streamlit server health and homepage both returned HTTP 200.")
                            return 0
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                pass
            time.sleep(0.25)
        print("FAIL: Streamlit did not become healthy within 30 seconds.")
        return 1
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
