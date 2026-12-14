from prometheus_client import CollectorRegistry, generate_latest, values
from prometheus_client.multiprocess import MultiProcessCollector

from utils.prometheus_aggregator import DashboardCollector


def test_collects_same_pid_across_containers(tmp_path, monkeypatch):
    api = tmp_path / "api"
    cron = tmp_path / "cron"
    registry = CollectorRegistry()
    registry.register(DashboardCollector(str(api), str(cron)))

    for directory, count in [(api, 2), (cron, 3)]:
        directory.mkdir()
        monkeypatch.setenv("PROMETHEUS_MULTIPROC_DIR", str(directory))
        value = values.MultiProcessValue(process_identifier=lambda: 42)
        value("counter", "requests", "requests_total", (), (), "Requests").inc(count)

    samples = [
        line
        for line in generate_latest(registry).splitlines()
        if not line.startswith(b"#")
    ]
    assert samples == [b"requests_total 5.0"]

    api_registry = CollectorRegistry()
    api_registry.register(DashboardCollector(str(api)))
    assert api_registry.get_sample_value("requests_total") == 2

    # A cron restart can remove a file after the aggregator listed it.
    merge = MultiProcessCollector.merge

    def restart_then_merge(files, accumulate):
        (cron / "counter_42.db").unlink(missing_ok=True)
        return merge(files, accumulate=accumulate)

    monkeypatch.setattr(MultiProcessCollector, "merge", restart_then_merge)
    assert registry.get_sample_value("requests_total") == 2
