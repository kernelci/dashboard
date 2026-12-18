from functools import partial

import pytest
from django.core.cache import cache

from kernelCI_app.queries import issues


@pytest.fixture(autouse=True)
def recompute_runs_as_dev(monkeypatch):
    # This process is classified as staging, which no-ops these commands.
    monkeypatch.setattr(
        "kernelCI_app.management.commands.recompute_hardware_daily.get_running_instance",
        lambda: None,
    )
    monkeypatch.setattr(
        "kernelCI_app.management.commands.recompute_lab_daily.get_running_instance",
        lambda: None,
    )
    monkeypatch.setattr(
        "kernelCI_app.management.commands.prune_db.get_running_instance",
        lambda: None,
    )


@pytest.fixture
def issue_query_cache(settings, monkeypatch):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "fact-issue-readers",
        }
    }
    cache.clear()
    # DEBUG gives set_query_cache a zero timeout at import time.
    monkeypatch.setattr(
        issues, "set_query_cache", partial(issues.set_query_cache, timeout=60)
    )
