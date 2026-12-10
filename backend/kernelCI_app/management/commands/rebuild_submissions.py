import json
import logging
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from jsonschema import ValidationError
from kcidb_io.schema import V5_3

from kernelCI_app.constants.ingester import AUTOMATIC_LAB_FIELD
from kernelCI_app.management.commands.helpers.intervals import parse_interval
from kernelCI_app.models import Builds, Checkouts, Incidents, Issues, Tests

logger = logging.getLogger(__name__)

NESTED_FIELDS = {
    "test": ("environment", "number"),
    "issue": ("culprit",),
}


def _serialize(instance, kind):
    properties = V5_3.json["$defs"][kind]["properties"]
    record = {}
    for name in properties.keys() - {"_timestamp", *NESTED_FIELDS.get(kind, ())}:
        value = getattr(instance, name)
        if value is not None:
            record[name] = value.isoformat() if isinstance(value, datetime) else value
    for name in NESTED_FIELDS.get(kind, ()):
        nested = {}
        for key in properties[name]["properties"]:
            value = getattr(instance, f"{name}_{key}")
            if value is not None:
                nested[key] = value
        if nested:
            record[name] = nested

    if kind in ("build", "test"):
        lab_field = "lab" if kind == "build" else "runtime"
        misc = (instance.misc or {}).copy()
        if instance.lab_id is not None:
            if instance.lab is None:
                raise CommandError(
                    f"Missing lab {instance.lab_id} for {kind} {instance.id}"
                )
            misc[lab_field] = instance.lab.name
        elif automatic_lab := misc.get(AUTOMATIC_LAB_FIELD):
            misc[lab_field] = automatic_lab
        elif misc.get(lab_field) == instance.origin:
            # Ingestion fills missing lab names with the origin in misc only.
            del misc[lab_field]
        if misc or instance.misc is not None:
            record["misc"] = misc
    return record


def _parse_bound(value):
    try:
        bound = parse_datetime(value)
    except ValueError:
        bound = None
    if bound is None:
        raise CommandError(f"Invalid date or timestamp: {value}")
    return timezone.make_aware(bound) if timezone.is_naive(bound) else bound


def _submission(checkout):
    builds = Builds.objects.filter(checkout_id=checkout.id)
    tests = Tests.objects.filter(build_id__in=builds.values("id"))
    incidents = Incidents.objects.filter(
        Q(build_id__in=builds.values("id")) | Q(test_id__in=tests.values("id"))
    )
    issues = Issues.objects.filter(
        Exists(
            incidents.filter(issue_id=OuterRef("id"), issue_version=OuterRef("version"))
        )
    )
    return {
        "version": {"major": V5_3.major, "minor": V5_3.minor},
        "checkouts": [_serialize(checkout, "checkout")],
        "builds": [
            _serialize(row, "build")
            for row in builds.select_related("lab").order_by("id")
        ],
        "tests": [
            _serialize(row, "test")
            for row in tests.select_related("lab").order_by("id")
        ],
        "issues": [
            _serialize(row, "issue") for row in issues.order_by("id", "version")
        ],
        "incidents": [_serialize(row, "incident") for row in incidents.order_by("id")],
    }


class Command(BaseCommand):
    help = "Rebuild KCIDB 5.3 submissions, one file per checkout."

    def add_arguments(self, parser):
        parser.add_argument("--output-dir", required=True, type=Path)
        parser.add_argument(
            "--skip-validation",
            action="store_true",
            help="Skip KCIDB schema validation",
        )
        parser.add_argument(
            "--count-checkouts",
            action="store_true",
            help="Count matching checkouts before exporting",
        )
        parser.add_argument("--checkout-id", help="Exact KCIDB checkout ID")
        origin_args = parser.add_mutually_exclusive_group()
        origin_args.add_argument("--origin", help="Checkout origin")
        origin_args.add_argument("--origins", help="Comma-separated checkout origins")
        start_args = parser.add_mutually_exclusive_group()
        start_args.add_argument(
            "--since", type=_parse_bound, help="Inclusive ingestion time"
        )
        start_args.add_argument(
            "--start-interval", help="Inclusive start relative to now (e.g. '7 days')"
        )
        end_args = parser.add_mutually_exclusive_group()
        end_args.add_argument(
            "--until", type=_parse_bound, help="Exclusive ingestion time"
        )
        end_args.add_argument(
            "--end-interval", help="Exclusive end relative to now (e.g. '0 hours')"
        )

    def _progress(self, message):
        self.stderr.write(message)
        self.stderr.flush()

    def handle(
        self,
        *args,
        output_dir,
        checkout_id,
        origin,
        origins,
        since,
        until,
        start_interval,
        end_interval,
        count_checkouts,
        skip_validation,
        verbosity,
        **options,
    ):
        now = timezone.now()
        try:
            if start_interval is not None:
                since = parse_interval(start_interval, now=now)
                if until is None:
                    until = now
            if end_interval is not None:
                until = parse_interval(end_interval, now=now)
        except (ValueError, OverflowError) as exc:
            raise CommandError(f"Invalid export interval: {exc}") from exc

        if since is not None and until is not None and since >= until:
            raise CommandError(
                "The start of the export window must be earlier than its end"
            )

        filters = {}
        if origins is not None:
            selected_origins = [item.strip() for item in origins.split(",")]
            if not all(selected_origins):
                raise CommandError(
                    "--origins requires a comma-separated list of non-empty origins"
                )
            filters["origin__in"] = selected_origins
        elif origin is not None:
            filters["origin"] = origin
        if since is not None:
            filters["field_timestamp__gte"] = since
        if until is not None:
            filters["field_timestamp__lt"] = until

        matching_checkouts = Checkouts.objects.filter(**filters)
        if count_checkouts:
            counted_checkouts = matching_checkouts
            if checkout_id is not None:
                counted_checkouts = counted_checkouts.filter(pk=checkout_id)
            self._progress(
                f"Checkouts selected for export: {counted_checkouts.count()}"
            )

        if checkout_id is None:
            if verbosity:
                self._progress("Checking for tests with missing builds...")
            checkout_ids = (
                matching_checkouts.order_by("id")
                .values_list("id", flat=True)
                .iterator()
            )
            orphans = Tests.objects.filter(
                ~Exists(Builds.objects.filter(id=OuterRef("build_id"))), **filters
            )
            for test_id, build_id in orphans.values_list("id", "build_id").iterator():
                logger.warning(
                    "Skipping test %s: build %s does not exist", test_id, build_id
                )
        else:
            checkout_ids = (checkout_id,)

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        exported = 0
        if verbosity:
            self._progress(f"Exporting submissions to {output_dir}...")
        for candidate_id in checkout_ids:
            if verbosity:
                self._progress(f"[{exported + 1}] Reading checkout {candidate_id}...")
            with transaction.atomic(durable=True):
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                    )
                checkout = matching_checkouts.filter(pk=candidate_id).first()
                if checkout is None:
                    if checkout_id is not None:
                        raise CommandError(
                            f"Checkout {checkout_id} does not match the export filters"
                        )
                    continue
                submission = _submission(checkout)

            if not skip_validation:
                if verbosity:
                    self._progress(
                        f"[{exported + 1}] Validating checkout {candidate_id}..."
                    )
                try:
                    V5_3.validate_exactly(submission)
                except ValidationError as exc:
                    raise CommandError(
                        f"Invalid submission for {checkout.id}: {exc.message}"
                    ) from exc

            filename = sha256(checkout.id.encode()).hexdigest() + ".json"
            if verbosity:
                self._progress(f"[{exported + 1}] Writing checkout {candidate_id}...")
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=output_dir, delete_on_close=False
            ) as file:
                json.dump(submission, file, indent=2, sort_keys=True, allow_nan=False)
                file.write("\n")
                file.close()
                Path(file.name).replace(output_dir / filename)
            exported += 1

        if verbosity:
            self._progress(f"Export complete. Wrote {exported} submission file(s).")
