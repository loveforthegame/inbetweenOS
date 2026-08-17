"""`uvx jobseeker-os` / `python -m app`: start uvicorn and open the browser."""
from __future__ import annotations

import socket
import threading
import webbrowser

import uvicorn

from app.config import get_settings


def free_port(host: str, preferred: int) -> int:
    """Take the preferred port when it is free, otherwise the next one that is. Two
    installs on one machine should not fight."""
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, port)) != 0:
                return port
    return preferred


def main() -> None:
    s = get_settings()
    s.ensure_dirs()
    port = free_port(s.host, s.port)
    url = f"http://{s.host}:{port}/"
    if s.open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f"Job Seeker OS is running at {url}")
    print(f"Everything lives in {s.home}. Back it up by copying that folder.")
    uvicorn.run("app.main:app", host=s.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
