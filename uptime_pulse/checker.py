"""Single HTTP check, standard library only."""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class CheckResult:
    name: str
    url: str
    ok: bool
    status_code: int | None
    latency_ms: float | None
    error: str | None
    checked_at: str  # ISO-8601 UTC

    def line(self) -> str:
        mark = "UP  " if self.ok else "DOWN"
        code = self.status_code if self.status_code is not None else "-"
        latency = f"{self.latency_ms:.0f} ms" if self.latency_ms is not None else "-"
        extra = f"  ({self.error})" if self.error else ""
        return f"[{mark}] {self.name}  {self.url}  status={code}  {latency}{extra}"


def check_url(
    url: str,
    name: str | None = None,
    timeout: float = 10.0,
    expected_status: tuple[int, ...] | None = None,
) -> CheckResult:
    """GET *url* once. Any 2xx/3xx is UP unless *expected_status* is given.

    Network failures are reported as a DOWN result, never raised, so a
    monitoring run over many targets always finishes.
    """
    label = name or url
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    request = urllib.request.Request(
        url, headers={"User-Agent": "uptime-pulse/1.0"}, method="GET"
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            # Read a little so a stalled body still counts against latency,
            # but do not download whole pages.
            response.read(1024)
            status = response.status
        latency = (time.perf_counter() - start) * 1000
        ok = status in expected_status if expected_status else 200 <= status < 400
        return CheckResult(label, url, ok, status, latency, None if ok else "unexpected status", checked_at)
    except urllib.error.HTTPError as exc:
        # The server answered; it just answered with an error status.
        latency = (time.perf_counter() - start) * 1000
        ok = bool(expected_status) and exc.code in expected_status
        return CheckResult(label, url, ok, exc.code, latency, None if ok else f"HTTP {exc.code}", checked_at)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        latency = (time.perf_counter() - start) * 1000
        reason = getattr(exc, "reason", exc)
        return CheckResult(label, url, False, None, latency, str(reason), checked_at)
