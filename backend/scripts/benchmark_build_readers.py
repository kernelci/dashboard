"""Compare build readers on a synchronized PostgreSQL snapshot. See docs/builds-readers.md."""

import argparse
import json
import math
import os
import statistics
import subprocess
import time
from collections import defaultdict
from pathlib import Path
from types import ModuleType

import django
from django.conf import settings
from django.db import connection, transaction
from django.test import override_settings

HYBRID = "19a765b9761ef1e683ad19fe16c2cee1972fb35c"
# Measured samples, warmup samples.
SAMPLES = {
    "details": (1000, 50),
    "tests": (1000, 50),
    "issues": (1000, 50),
    "test-details": (1000, 50),
    "test-status-history": (100, 2),
    "boot": (20, 2),
    "all": (10, 2),
}


def hybrid_reader(reader):
    # The old implementation is optional so shallow clones can still benchmark.
    path = f"backend/{reader.__module__.replace('.', '/')}.py"
    source = subprocess.check_output(["git", "show", f"{HYBRID}:{path}"])  # noqa: S603, S607
    module = ModuleType("hybrid")
    exec(compile(source, path, "exec"), module.__dict__)  # noqa: S102
    return getattr(module, reader.__name__)


def test_inputs(cursor, case, count):
    if case == "test-details":
        cursor.execute("SELECT id FROM tests ORDER BY md5(id) LIMIT %s", [count])
        return [{"test_id": row[0]} for row in cursor]

    # Use the same parameters as generate_test_report, including checkout origin.
    cursor.execute(
        """
        SELECT t.path, c.origin, c.git_repository_url, c.git_repository_branch,
               t.environment_misc->>'platform' AS platform, t.start_time AS test_start_time,
               b.config_name, t._timestamp AS field_timestamp, 10 AS group_size
        FROM tests t
        JOIN builds b ON b.id = t.build_id
        JOIN checkouts c ON c.id = b.checkout_id
        WHERE t.path IS NOT NULL AND b.config_name IS NOT NULL
          AND c.git_repository_url IS NOT NULL AND c.git_repository_branch IS NOT NULL
          AND c.origin IS NOT NULL
        ORDER BY md5(t.id) LIMIT %s
        """,
        [count],
    )
    columns = [field.name for field in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor]


def inputs(cursor, case, args, count):
    if case in ("test-details", "test-status-history"):
        return test_inputs(cursor, case, count)

    if case in ("boot", "all"):
        cursor.execute(
            "SELECT EXTRACT(epoch FROM now() - %s::timestamptz)", [args.since]
        )
        return [
            dict(
                origin=args.origin,
                giturl=args.repo,
                branch=args.branch,
                hash=args.commit,
                paths=["boot%"] if case == "boot" else [],
                interval=f"{cursor.fetchone()[0]} seconds",
                group_size=3,
            )
        ] * count

    condition = {
        "details": "",
        "tests": "WHERE EXISTS (SELECT FROM tests t WHERE t.build_id = b.id)",
        "issues": """WHERE EXISTS (
            SELECT FROM incidents i JOIN issues u ON u.id = i.issue_id AND u.version = i.issue_version
            WHERE i.build_id = b.id
        )""",
    }[case]
    cursor.execute(
        f"SELECT b.id FROM builds b {condition} ORDER BY md5(b.id) LIMIT %s", [count]
    )
    ids = [row[0] for row in cursor]
    if not ids:
        raise ValueError(f"No builds for {case}. Check your snapshot.")
    print(f"{case}: {len(ids)} distinct build IDs", flush=True)
    return [{"build_id": pk} for pk in ids]


def capture(reader, kwargs, name):
    queries = []

    def record(execute, sql, params, many, context):
        # Status history runs inside atomic() and sets a local planner option.
        if (
            not sql.lstrip()
            .upper()
            .startswith(("SAVEPOINT ", "RELEASE SAVEPOINT ", "SET LOCAL "))
        ):
            queries.append((sql, params))
        return execute(sql, params, many, context)

    with connection.execute_wrapper(record):
        start = time.perf_counter_ns()
        rows = reader(**kwargs)
        elapsed = (time.perf_counter_ns() - start) / 1e6
    if len(queries) != 1:
        raise ValueError(
            f"Expected one SQL query, got {len(queries)}. Check sync and fallback."
        )
    sql = queries[0][0]
    if ("fact_builds" in sql.lower()) != (name != "legacy"):
        raise ValueError(f"Unexpected build table for {name}. Check reader flags.")
    return rows, elapsed, queries[0]


def report(case, timings, output):
    for name, samples in timings.items():
        p95 = sorted(samples)[math.ceil(len(samples) * 0.95) - 1]
        print(
            f"{case} {name} n={len(samples)} median={statistics.median(samples):.4f} ms p95={p95:.4f} ms",
            flush=True,
        )
    if output:
        (output / f"{case}.json").write_text(json.dumps(timings))


def compare(case, name, index, rows, expected):
    if not rows:
        raise ValueError(
            f"{case} {name} returned no rows. Check snapshot, filters and sync."
        )
    if case in ("issues", "tests"):
        rows.sort(key=lambda row: (row["id"], row.get("version")))
    if expected is not None and expected != rows:
        raise ValueError(f"{case} mismatch at sample {index} for {name}")
    if index == 0:
        print(f"{case} {name}: {len(rows)} rows in first sample", flush=True)
    return rows


def explain(cursor, query):
    sql, params = query
    cursor.execute("EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) " + sql, params)
    plan = cursor.fetchone()[0]
    if isinstance(plan, str):
        plan = json.loads(plan)
    return plan[0]


def benchmark(cursor, case, reader, flag, args):
    history = case in ("boot", "all")
    readers = {"legacy": reader}
    if args.hybrid and (history or case == "details"):
        readers["hybrid"] = hybrid_reader(reader)
    readers["facts"] = reader
    runs, warmup = SAMPLES[case]
    samples = inputs(cursor, case, args, (args.runs or runs) + warmup)
    if not samples:
        raise ValueError(f"No samples for {case}. Check your snapshot.")
    if len(samples) <= warmup:
        warmup = len(samples) // 2
    timings = defaultdict(list)
    queries = {}
    order = list(readers)
    for index, kwargs in enumerate(samples):
        order = order[1:] + order[:1]
        expected = None
        for name in order:
            setattr(settings, flag, name != "legacy")
            # History has fixed parameters and potentially very large results.
            if not history or index == 0:
                rows, client_ms, queries[name] = capture(readers[name], kwargs, name)
                expected = compare(case, name, index, rows, expected)
                if index >= warmup:
                    timings[name + "-client"].append(client_ms)

            plan = explain(cursor, queries[name])
            if index == 0 and args.output:
                (args.output / f"{case}-{name}.json").write_text(
                    json.dumps(plan, indent=2)
                )
            if index >= warmup:
                timings[name].append(plan["Planning Time"] + plan["Execution Time"])
    report(case, timings, args.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "cases",
        nargs="+",
        choices=SAMPLES,
        help="all means history without a path filter",
    )
    parser.add_argument(
        "--hybrid",
        action="store_true",
        help="also run the historical readers from 19a765b9",
    )
    parser.add_argument("--runs", type=int, help="override sample count per case")
    parser.add_argument(
        "--output", type=Path, help="directory for timings and first plans"
    )
    parser.add_argument("--origin", default="maestro")
    parser.add_argument(
        "--repo",
        default="https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git",
    )
    parser.add_argument("--branch", default="master")
    parser.add_argument("--commit", default="c03c1a14507dfaf8b856c2608f9ac216021fc222")
    parser.add_argument("--since", default="2026-10-12 20:00:00+00")
    args = parser.parse_args()
    if args.runs is not None and args.runs < 1:
        parser.error("--runs must be positive")
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kernelCI.settings")
    django.setup()
    from kernelCI_app.queries import build, issues, notifications, test

    readers = {
        "details": (build.get_build_details, "USE_FACT_BUILD_DETAILS"),
        "tests": (build.get_build_tests, "USE_FACT_BUILD_TESTS"),
        "issues": (issues.get_build_issues, "USE_FACT_BUILD_ISSUES"),
        "test-details": (test.get_test_details_data, "USE_FACT_TEST_DETAILS"),
        "test-status-history": (
            test.get_test_status_history,
            "USE_FACT_TEST_STATUS_HISTORY",
        ),
        "boot": (notifications.kcidb_tests_results, "USE_FACT_BUILD_HISTORY"),
        "all": (notifications.kcidb_tests_results, "USE_FACT_BUILD_HISTORY"),
    }
    # Never read or populate a shared Redis cache during the benchmark.
    with override_settings(
        CACHES={"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}
    ):
        for case in args.cases:
            # Keep SET LOCAL changes inside the case that requested them.
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(
                    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
                )
                cursor.execute(
                    "SELECT version(), current_setting('jit'), current_setting('work_mem')"
                )
                print(cursor.fetchone(), flush=True)
                benchmark(cursor, case, *readers[case], args)


if __name__ == "__main__":
    main()
