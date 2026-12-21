"""Copy builds into fact_builds, preserving the first non-null values."""

from kernelCI_app.management.sync_facts import SyncFactsCommand, merge_updates

# KCIDB statuses PASS, FAIL, SKIP, ERROR, MISS and DONE have distinct initials.
_STATUSES = """
    INSERT INTO lookup_status (id, value)
    SELECT DISTINCT left(status, 1)::"char", status
    FROM _fact_batch
    WHERE status IS NOT NULL
    ORDER BY status
    ON CONFLICT (value) DO NOTHING
"""

# sync_fact_checkouts fills these stubs in place when the checkout arrives.
_CHECKOUTS = """
    INSERT INTO fact_checkouts (kci_id)
    SELECT DISTINCT b.checkout_id
    FROM _fact_batch b
    LEFT JOIN fact_checkouts c ON c.kci_id = b.checkout_id
    WHERE c.id IS NULL
    ORDER BY b.checkout_id
    ON CONFLICT (kci_id) DO NOTHING
"""

_UPDATES = merge_updates(
    "fact_builds",
    (
        "start_time",
        "duration",
        "misc_id",
        "config_name_id",
        "architecture_id",
        "compiler_id",
        "origin_id",
        "lab_id",
        "checkout_id",
        "log_excerpt_id",
        "command_id",
        "comment_id",
        "status_id",
    ),
    _timestamp="GREATEST(fact_builds._timestamp, EXCLUDED._timestamp)",
    is_dummy="EXCLUDED.is_dummy",
)


_FACT = f"""
    INSERT INTO fact_builds (
        start_time, _timestamp, duration, misc_id, config_name_id,
        architecture_id, compiler_id, origin_id, lab_id, checkout_id,
        log_excerpt_id, command_id, comment_id, status_id, is_dummy, kci_id
    )
    SELECT
        b.start_time, b._timestamp, b.duration, misc.id, config_name.id,
        architecture.id, compiler.id, origin.id, b.lab_id, checkout.id,
        log_excerpt.id, command.id, comment.id, status.id,
        b.id LIKE 'maestro:dummy_%', b.id
    FROM _fact_batch b
    JOIN fact_checkouts checkout ON checkout.kci_id = b.checkout_id
    JOIN lookup_origin origin ON origin.value = b.origin
    LEFT JOIN lookup_status status ON status.value = b.status
    LEFT JOIN lookup_config_name config_name ON config_name.value = b.config_name
    LEFT JOIN lookup_architecture architecture ON architecture.value = b.architecture
    LEFT JOIN lookup_compiler compiler ON compiler.value = b.compiler
    LEFT JOIN lookup_log_excerpt log_excerpt ON md5(log_excerpt.value)::uuid = md5(b.log_excerpt)::uuid
    LEFT JOIN lookup_misc misc ON md5(misc.value::text)::uuid = md5(b.misc::text)::uuid
    LEFT JOIN lookup_command command ON md5(command.value)::uuid = md5(b.command)::uuid
    LEFT JOIN lookup_comment comment ON md5(comment.value)::uuid = md5(b.comment)::uuid
    ORDER BY b.id
    ON CONFLICT (kci_id) DO UPDATE {_UPDATES}
"""


_DETAIL_UPDATES = merge_updates(
    "build_details", ("input_files", "output_files", "log_url", "config_url")
)

_DETAILS = f"""
    INSERT INTO build_details (build_id, input_files, output_files, log_url, config_url)
    SELECT f.id, b.input_files, b.output_files, b.log_url, b.config_url
    FROM _fact_batch b
    JOIN fact_builds f ON f.kci_id = b.id
    ORDER BY f.id
    ON CONFLICT (build_id) DO UPDATE {_DETAIL_UPDATES}
"""


class Command(SyncFactsCommand):
    help = "Copy builds into fact_builds, newest start_time first"
    source = "builds"
    text_lookups = (
        ("lookup_origin", "origin"),
        ("lookup_config_name", "config_name"),
        ("lookup_architecture", "architecture"),
        ("lookup_compiler", "compiler"),
    )
    hashed_lookups = (
        ("lookup_log_excerpt", "log_excerpt"),
        ("lookup_misc", "misc"),
        ("lookup_command", "command"),
        ("lookup_comment", "comment"),
    )
    statements = (_STATUSES, _CHECKOUTS, _FACT, _DETAILS)
