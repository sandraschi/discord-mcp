import logging
import threading
import time
from typing import Any

from .storage import store

logger = logging.getLogger("discord-mcp.analytics")


class AnalyticsTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.api_calls_count = 0
        self.errors_count = 0
        self.rate_limits = 0
        self.latencies: list[float] = []
        self.message_counts: dict[str, int] = {}  # Hour string -> message count
        self._hydrated = False

    def _hydrate_once(self) -> None:
        if self._hydrated:
            return
        self._hydrated = True
        try:
            saved = store.load_analytics()
            counters = saved.get("counters", {})
            self.api_calls_count = max(self.api_calls_count, int(counters.get("api_calls_count", 0)))
            self.errors_count = max(self.errors_count, int(counters.get("errors_count", 0)))
            self.rate_limits = max(self.rate_limits, int(counters.get("rate_limits", 0)))
            for bucket, count in saved.get("hourly", {}).items():
                self.message_counts[bucket] = max(self.message_counts.get(bucket, 0), int(count))
        except Exception as exc:
            logger.debug("Analytics SQLite hydrate skipped: %s", exc)

    def record_call(self, latency_ms: float) -> None:
        with self._lock:
            self._hydrate_once()
            self.api_calls_count += 1
            self.latencies.append(latency_ms)
            if len(self.latencies) > 100:
                self.latencies.pop(0)
        try:
            store.increment_counter("api_calls_count", 1.0)
        except Exception as exc:
            logger.debug("Analytics persist failed: %s", exc)

    def record_error(self) -> None:
        with self._lock:
            self._hydrate_once()
            self.errors_count += 1
        try:
            store.increment_counter("errors_count", 1.0)
        except Exception as exc:
            logger.debug("Analytics persist failed: %s", exc)

    def record_rate_limit(self) -> None:
        with self._lock:
            self._hydrate_once()
            self.rate_limits += 1
        try:
            store.increment_counter("rate_limits", 1.0)
        except Exception as exc:
            logger.debug("Analytics persist failed: %s", exc)

    def record_message(self) -> None:
        hour_str = time.strftime("%H:00")
        with self._lock:
            self._hydrate_once()
            self.message_counts[hour_str] = self.message_counts.get(hour_str, 0) + 1
        try:
            store.increment_hourly_messages(hour_str, 1)
        except Exception as exc:
            logger.debug("Analytics hourly persist failed: %s", exc)

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            self._hydrate_once()
            avg_latency = sum(self.latencies) / len(self.latencies) if self.latencies else 0.0

            # Format message volume for charts
            volume_list = []
            # Fill last 6 hours if empty
            current_hour = int(time.strftime("%H"))
            for i in range(-5, 1):
                h = (current_hour + i) % 24
                h_str = f"{h:02d}:00"
                volume_list.append({"time": h_str, "messages": self.message_counts.get(h_str, 0)})

            return {
                "api_calls_count": self.api_calls_count,
                "errors_count": self.errors_count,
                "rate_limits": self.rate_limits,
                "avg_latency_ms": round(avg_latency, 2),
                "message_volume": volume_list,
                "persisted": True,
            }


tracker = AnalyticsTracker()
