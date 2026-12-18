from prometheus_client import CollectorRegistry, values
from prometheus_client.multiprocess import MultiProcessCollector

from utils.prometheus_aggregator import DashboardCollector

VISITOR = "dashboard_visitors_by_request_count"
VISITOR_SAMPLE = "dashboard_visitors_by_request_count_total"


def _inc(monkeypatch, directory, metric, sample, count):
    directory.mkdir(exist_ok=True)
    monkeypatch.setenv("PROMETHEUS_MULTIPROC_DIR", str(directory))
    values.MultiProcessValue(process_identifier=lambda: 42)(
        "counter", metric, sample, (), (), "Help"
    ).inc(count)


def test_adds_visitor_counter_without_other_cron_metrics(tmp_path, monkeypatch):
    api = tmp_path / "api"
    cron = tmp_path / "cron"
    registry = CollectorRegistry()
    registry.register(DashboardCollector(str(api), str(cron)))

    _inc(monkeypatch, api, "requests", "requests_total", 2)
    _inc(monkeypatch, api, VISITOR, VISITOR_SAMPLE, 4)
    _inc(monkeypatch, cron, "requests", "requests_total", 3)
    _inc(monkeypatch, cron, VISITOR, VISITOR_SAMPLE, 1)

    assert registry.get_sample_value("requests_total") == 2
    assert registry.get_sample_value(VISITOR_SAMPLE) == 5

    # A cron restart can remove a file after the aggregator listed it.
    merge = MultiProcessCollector.merge

    def restart_then_merge(files, accumulate):
        (cron / "counter_42.db").unlink(missing_ok=True)
        return merge(files, accumulate=accumulate)

    monkeypatch.setattr(MultiProcessCollector, "merge", restart_then_merge)
    assert registry.get_sample_value("requests_total") == 2
    assert registry.get_sample_value(VISITOR_SAMPLE) == 4
