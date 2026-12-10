"""
Management command to prune old builds, tests and checkouts.

Removes checkouts, builds and tests older than a given age. To keep referential
integrity, deletion cascades manually (models use DO_NOTHING): a removed
checkout drags its builds, and a removed build drags its tests, even when those
children are newer than the cutoff.

Rows linked to an incident (an issue) are kept by default, together with their
ancestors so nothing is orphaned; pass --skip-issue-protection to prune them too.

Also prunes hardware_daily_* by checkout_day (same age). Other derived tables
(tree_tests_rollup, hardware_status, latest_checkout) are left untouched.
"""

from contextlib import ExitStack
from time import sleep

from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from kernelCI_app.helpers.system import get_running_instance
from kernelCI_app.management.commands.helpers.intervals import parse_interval

PRUNABLE_TABLES = ("checkouts", "builds", "tests")
HARDWARE_DAILY_TABLES = ("hardware_daily_builds", "hardware_daily_tests")
VALID_TABLES = PRUNABLE_TABLES + HARDWARE_DAILY_TABLES
BATCH_PAUSE_SECONDS = 0.1
LOCK_TIMEOUT_MS = 2000


def format_count_table(counts):
    w = max(map(len, counts)) + 1
    lines = [f"* {t + ':':<{w}}{n:>8}" for t, n in counts.items()]
    lines += ["-" * (w + 10), f"* {'total:':<{w}}{sum(counts.values()):>8}"]
    return "\n".join(lines)


class Command(BaseCommand):
    help = "Prune checkouts, builds and tests older than a given age"

    def add_arguments(self, parser):
        parser.add_argument(
            "--older-than",
            type=str,
            required=True,
            help="Delete rows older than this age ('x days' or 'x hours' format, "
            "e.g. '30 days')",
        )
        parser.add_argument(
            "--origins",
            type=lambda s: [origin.strip() for origin in s.split(",")],
            default=[],
            help="Limit age-based pruning to specific origins (comma-separated). "
            "Raw rows match origin; hardware_daily_* match checkout_origin. "
            "Children of pruned parents are removed regardless of origin. "
            "If not provided, any origin is considered.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would be deleted without actually deleting",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Skip the confirmation prompt and delete right away",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=10000,
            help="Number of rows to delete per batch (default: 10000)",
        )
        parser.add_argument(
            "--tables",
            type=lambda s: [t.strip() for t in s.split(",")],
            default=list(VALID_TABLES),
            help="Limit pruning to specific tables (comma-separated: "
            f"{', '.join(VALID_TABLES)}). Only listed tables are deleted; a parent "
            "without its children (e.g. only 'checkouts') can leave orphans. "
            "hardware_daily_* prune by checkout_day and can be targeted alone. "
            "Default: all.",
        )
        parser.add_argument(
            "--skip-issue-protection",
            action="store_true",
            help="Prune builds and tests linked to issues (default: keep rows with "
            "an associated incident)",
        )

    def handle(self, *args, **options):
        if get_running_instance() == "staging":
            print("This command only runs on production or dev environments.")
            return

        try:
            cutoff = parse_interval(options["older_than"])
        except ValueError as e:
            raise CommandError(str(e)) from e

        if options["batch_size"] < 1:
            raise CommandError(
                f"--batch-size must be at least 1 (got {options['batch_size']}). "
                "It sets how many rows are deleted per batch, so it needs to be a "
                "positive number."
            )

        unknown_tables = [t for t in options["tables"] if t not in VALID_TABLES]
        if unknown_tables:
            raise CommandError(
                f"Unknown table(s): {', '.join(unknown_tables)}. "
                f"Valid options are: {', '.join(VALID_TABLES)}."
            )
        selected_tables = [t for t in PRUNABLE_TABLES if t in options["tables"]]
        selected_daily_tables = [
            t for t in HARDWARE_DAILY_TABLES if t in options["tables"]
        ]
        protect_incidents = not options["skip_issue_protection"]

        dry_run = options["dry_run"]
        origins = options["origins"]

        params = {"cutoff": cutoff}
        origins_condition = ""
        if origins:
            params["origins"] = origins
            origins_condition = "AND origin = ANY(%(origins)s)"

        where_clauses = self._build_where_clauses(
            origins_condition, protect_incidents, selected_tables
        )

        with connections["default"].cursor() as cursor:
            with ExitStack() as cleanup:
                # Bound lock waits while respecting a tighter operator setting.
                cursor.execute(
                    "SELECT setting::int FROM pg_settings WHERE name = 'lock_timeout'"
                )
                previous_timeout = cursor.fetchone()[0]
                if not previous_timeout or previous_timeout > LOCK_TIMEOUT_MS:
                    set_timeout = "SELECT set_config('lock_timeout', %s, false)"
                    cursor.execute(set_timeout, [f"{LOCK_TIMEOUT_MS}ms"])
                    cleanup.callback(
                        cursor.execute, set_timeout, [f"{previous_timeout}ms"]
                    )

                counts = {}
                for table in selected_tables:
                    source = f'FROM "{table}" WHERE {where_clauses[table]}'
                    if dry_run:
                        cursor.execute(f"SELECT COUNT(*) {source}", params)
                        counts[table] = cursor.fetchone()[0]
                    else:
                        # WITH HOLD keeps the candidate IDs across batch commits
                        # without holding a transaction open during confirmation.
                        cursor.execute(
                            f"DECLARE prune_{table} SCROLL CURSOR WITH HOLD FOR SELECT id {source}",
                            params,
                        )
                        cleanup.callback(cursor.execute, f"CLOSE prune_{table}")
                        cursor.execute(f"MOVE FORWARD ALL IN prune_{table}")
                        counts[table] = cursor.rowcount
                        cursor.execute(f"MOVE ABSOLUTE 0 IN prune_{table}")

                counts |= {
                    t: self._count_hardware_daily(cursor, t, cutoff.date(), origins)
                    for t in selected_daily_tables
                }
                total = sum(counts.values())

                self.stdout.write(f"Rows older than {cutoff.isoformat()}:")
                self.stdout.write(format_count_table(counts))
                if selected_tables:
                    self.stdout.write(
                        "Note: counts include children cascaded from pruned parents."
                    )
                if protect_incidents and selected_tables:
                    self.stdout.write("Note: rows linked to an incident are kept.")
                if selected_daily_tables:
                    self.stdout.write(
                        "Note: hardware daily rows are pruned by their own checkout_day."
                    )

                if total == 0:
                    self.stdout.write(self.style.SUCCESS("Nothing to prune."))
                    return

                if dry_run:
                    self.stderr.write(
                        self.style.WARNING(
                            "[DRY RUN] No rows deleted. Run without --dry-run to "
                            "execute."
                        )
                    )
                    return

                if not options["yes"]:
                    try:
                        answer = input("Delete these rows? [y/N] ").strip().lower()
                    except EOFError:
                        answer = ""
                    if answer not in ("y", "yes"):
                        self.stdout.write("Aborted.")
                        return

                deleted = 0
                for table in selected_daily_tables:
                    deleted += self._batch_delete_hardware_daily(
                        cursor, table, cutoff.date(), options["batch_size"], origins
                    )

                # Child-first: a crash must not leave orphans.
                for table in reversed(selected_tables):
                    deleted += self._batch_delete(cursor, table, options["batch_size"])

                self.stdout.write(
                    self.style.SUCCESS(f"Successfully pruned {deleted} rows.")
                )

    def _build_where_clauses(
        self, origins_condition, protect_incidents, selected_tables
    ):
        """Build the per-table WHERE clauses, chaining the cascade so each child
        matches when its selected parent is doomed, and appending incident protection
        when enabled."""
        age = f"_timestamp < %(cutoff)s {origins_condition}"

        # A row tied to an incident is protected, along with the ancestors that would
        # otherwise be orphaned: a build is protected when it (or one of its tests) has
        # an incident, and a checkout when one of its builds is protected.
        incident_tests = "SELECT test_id FROM incidents WHERE test_id IS NOT NULL"
        incident_builds = (
            "SELECT build_id FROM incidents WHERE build_id IS NOT NULL "
            f"UNION SELECT build_id FROM tests WHERE id IN ({incident_tests})"
        )
        exclusion = (
            {
                "tests": f" AND id NOT IN ({incident_tests})",
                "builds": f" AND id NOT IN ({incident_builds})",
                "checkouts": (
                    " AND id NOT IN "
                    f"(SELECT checkout_id FROM builds WHERE id IN ({incident_builds}))"
                ),
            }
            if protect_incidents
            else {}
        )

        checkout_where = age + exclusion.get("checkouts", "")

        build_terms = [f"({age})"]
        if "checkouts" in selected_tables:
            build_terms.append(
                f"checkout_id IN (SELECT id FROM checkouts WHERE {checkout_where})"
            )
        build_where = "(" + " OR ".join(build_terms) + ")" + exclusion.get("builds", "")

        test_terms = [f"({age})"]
        if "builds" in selected_tables:
            test_terms.append(
                f"build_id IN (SELECT id FROM builds WHERE {build_where})"
            )
        test_where = "(" + " OR ".join(test_terms) + ")" + exclusion.get("tests", "")

        return {
            "checkouts": checkout_where,
            "builds": build_where,
            "tests": test_where,
        }

    def _batch_delete(self, cursor, table, batch_size):
        deleted_total = 0
        while True:
            cursor.execute(f"FETCH FORWARD {batch_size} FROM prune_{table}")
            ids = [row[0] for row in cursor.fetchall()]
            if not ids:
                break
            cursor.execute(f'DELETE FROM "{table}" WHERE id = ANY(%s)', [ids])
            deleted = cursor.rowcount
            deleted_total += deleted
            self.stdout.write(f"Deleted {table}(n={deleted}) total={deleted_total}")
            sleep(BATCH_PAUSE_SECONDS)
        return deleted_total

    def _count_hardware_daily(self, cursor, table, cutoff_day, origins):
        sql = f'SELECT COUNT(*) FROM "{table}" WHERE checkout_day < %(cutoff_day)s'
        params = {"cutoff_day": cutoff_day}
        if origins:
            sql += " AND checkout_origin = ANY(%(origins)s)"
            params["origins"] = origins
        cursor.execute(sql, params)
        return cursor.fetchone()[0]

    def _batch_delete_hardware_daily(
        self, cursor, table, cutoff_day, batch_size, origins
    ):
        where = "checkout_day < %(cutoff_day)s"
        params = {"cutoff_day": cutoff_day, "batch_size": batch_size}
        if origins:
            where += " AND checkout_origin = ANY(%(origins)s)"
            params["origins"] = origins
        sql = (
            f'DELETE FROM "{table}" WHERE ctid IN ('
            f'SELECT ctid FROM "{table}" WHERE {where} '
            f"LIMIT %(batch_size)s)"
        )
        deleted_total = 0
        while True:
            cursor.execute(sql, params)
            deleted = cursor.rowcount
            if deleted == 0:
                break
            deleted_total += deleted
            self.stdout.write(f"Deleted {table}(n={deleted}) total={deleted_total}")
            sleep(BATCH_PAUSE_SECONDS)
        return deleted_total
