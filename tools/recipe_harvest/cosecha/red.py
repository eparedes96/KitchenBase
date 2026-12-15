"""Polite network access for the downloader. Every request goes through the guard.

- Only allowlisted https hosts (check_url), also for every redirect hop.
- robots.txt is read once per host and obeyed.
- A fixed pause between requests to the same host (settings: request_pause_seconds,
  per-source override in fuentes.json -> pause_seconds), or the site's robots.txt
  Crawl-delay when that is longer.
- A redirect to another host (Hugging Face -> its CDN) must pass the allowlist AND that
  host's robots.txt too.
- Two retries, slower each time (settings: retry_waits_seconds, default 30 s and 120 s).
  After that a FetchFailed is raised and the caller pauses that source.
"""
import ssl
import time
import urllib.error
import urllib.request
import urllib.robotparser
from urllib.parse import urlparse

from .guard import GuardError, check_url

RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}


class FetchFailed(RuntimeError):
    """The request kept failing after the retries (or robots.txt forbids it)."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status  # HTTP status of the last answer, when there was one


def tls_context():
    """Certificate check with certifi's up-to-date roots when installed: the Anaconda store on
    Enrique's PC rejects Let's Encrypt certificates (es.wikibooks.org) as expired (D-063).
    Verification is never switched off."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


class _GuardedRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, settings, client=None):
        self.settings = settings
        self.client = client

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl, self.settings)  # a redirect cannot leave the allowlist
        if self.client is not None and not self.client.allowed_by_robots(newurl):
            raise FetchFailed(f"robots.txt forbids the redirect target {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, settings, pause_seconds=None, sleep=time.sleep, opener=None):
        self.settings = settings
        self.pause = float(settings.get("request_pause_seconds", 5) if pause_seconds is None
                           else pause_seconds)
        self.retry_waits = list(settings.get("retry_waits_seconds", [30, 120]))
        self.user_agent = settings.get("user_agent", "KitchenBase-cosecha")
        self.sleep = sleep
        self.opener = opener or urllib.request.build_opener(_GuardedRedirects(settings, self),
                                                            urllib.request.HTTPSHandler(context=tls_context()))
        self._last = {}
        self._robots = {}
        self._crawl_delay = {}

    def _wait_turn(self, host):
        last = self._last.get(host)
        if last is not None:
            gap = max(self.pause, self._crawl_delay.get(host, 0)) - (time.monotonic() - last)
            if gap > 0:
                self.sleep(gap)
        self._last[host] = time.monotonic()

    def _raw(self, url, headers=None, timeout=60):
        check_url(url, self.settings)
        self._wait_turn(urlparse(url).hostname)
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent, **(headers or {})})
        with self.opener.open(req, timeout=timeout) as resp:
            return resp.read()

    def allowed_by_robots(self, url):
        parsed = urlparse(url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base not in self._robots:
            parser = urllib.robotparser.RobotFileParser()
            try:
                parser.parse(self._raw(base + "/robots.txt").decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as exc:
                # No robots.txt (4xx) means everything is allowed; 5xx means wait and stop.
                if exc.code >= 500:
                    raise FetchFailed(f"robots.txt unavailable for {base}: HTTP {exc.code}")
                parser.parse([])
            self._robots[base] = parser
            delay = parser.crawl_delay(self.user_agent)
            if delay:
                self._crawl_delay[parsed.hostname] = float(delay)
        return self._robots[base].can_fetch(self.user_agent, url)

    def get(self, url, headers=None, timeout=60):
        """Return the body bytes, or raise FetchFailed after the retries."""
        if not self.allowed_by_robots(url):
            raise FetchFailed(f"robots.txt forbids {url}")
        waits = [0] + self.retry_waits
        last_error = status = None
        for attempt, wait in enumerate(waits):
            if wait:
                self.sleep(wait)
            try:
                return self._raw(url, headers=headers, timeout=timeout)
            except GuardError:
                raise
            except urllib.error.HTTPError as exc:
                last_error, status = f"HTTP {exc.code}", exc.code
                if exc.code not in RETRY_STATUS:
                    break  # 404 and the like will not get better by waiting
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last_error, status = str(exc), None
        raise FetchFailed(f"{url}: {last_error} after {attempt + 1} attempts", status)
