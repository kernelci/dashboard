import os
import time
from pathlib import Path

from prometheus_client import REGISTRY, start_http_server
from prometheus_client.multiprocess import MultiProcessCollector

# publish_visitor_requests is the only cron counter the API scrape should expose.
VISITOR_METRIC = "dashboard_visitors_by_request_count"


class DashboardCollector:
    def __init__(self, metrics_dir: str, cron_dir: str | None = None):
        self.directories = [Path(metrics_dir)]
        if cron_dir:
            self.directories.append(Path(cron_dir))

    def collect(self):
        try:
            return self._merge()
        except FileNotFoundError:
            # Cron can restart and clear its files between listing and reading.
            return self._merge()

    def _merge(self):
        api_files = self._files(self.directories[0])
        cron_files = [
            path
            for directory in self.directories[1:]
            for path in self._files(directory)
        ]
        families = [
            family for family in self._read(api_files) if family.name != VISITOR_METRIC
        ]
        families.extend(
            family
            for family in self._read(api_files + cron_files)
            if family.name == VISITOR_METRIC
        )
        return families

    def _files(self, directory: Path) -> list[str]:
        return [str(path) for path in directory.glob("*.db")]

    def _read(self, files: list[str]):
        if not files:
            return []
        return list(MultiProcessCollector.merge(files, accumulate=True))


if __name__ == "__main__":
    metrics_dir = os.environ.get(
        "PROMETHEUS_MULTIPROC_DIR", "/tmp/prometheus_multiproc_dir"
    )
    os.makedirs(metrics_dir, exist_ok=True)
    REGISTRY.register(
        DashboardCollector(metrics_dir, os.getenv("PROMETHEUS_CRON_MULTIPROC_DIR"))
    )
    start_http_server(int(os.environ.get("PROMETHEUS_METRICS_PORT", 8001)))

    while True:
        time.sleep(1)
