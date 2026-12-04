"""Hard boundaries for the harvest system.

Every file access must go through safe_path()/safe_open(), and every network call
through check_url(). Anything outside ROOT, or any host not explicitly allowed,
raises GuardError. ROOT is the KitchenBase_cosecha folder that contains this package.
"""
import json
import os
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
LOCAL_OLLAMA_HOSTS = {"127.0.0.1", "localhost"}
LOCAL_OLLAMA_PORT = 11434


class GuardError(PermissionError):
    """Raised when an action would leave the allowed folder or hosts."""


def safe_path(relative):
    """Resolve a path and refuse it unless it stays inside ROOT (symlinks included)."""
    text = str(relative)
    if ":" in text.replace(str(ROOT), "", 1):
        raise GuardError(f"Blocked drive or stream path: {text}")
    candidate = Path(relative)
    if candidate.is_absolute() or candidate.drive:
        full = candidate.resolve()
    else:
        full = (ROOT / candidate).resolve()
    if full != ROOT and ROOT not in full.parents:
        raise GuardError(f"Blocked path outside the harvest folder: {full}")
    return full


def safe_open(relative, mode="r", **kwargs):
    path = safe_path(relative)
    if any(flag in mode for flag in "wax+"):
        path.parent.mkdir(parents=True, exist_ok=True)
        safe_path(path.parent)  # re-check after mkdir, in case of junctions
    if "b" not in mode:
        kwargs.setdefault("encoding", "utf-8")
    return open(path, mode, **kwargs)


def load_settings():
    with safe_open("config/settings.json") as f:
        return json.load(f)


def check_url(url, settings=None):
    """Allow only https to listed domains, or http to the local Ollama server."""
    settings = settings or load_settings()
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host in LOCAL_OLLAMA_HOSTS and parsed.port == LOCAL_OLLAMA_PORT and parsed.scheme == "http":
        return url
    allowed = [d.lower() for d in settings.get("allowed_domains", [])]
    if parsed.scheme != "https" or not any(host == d or host.endswith("." + d) for d in allowed):
        raise GuardError(f"Blocked network access to: {url}")
    return url


def enter_root():
    """Make ROOT the working directory so relative paths cannot drift."""
    os.chdir(ROOT)
