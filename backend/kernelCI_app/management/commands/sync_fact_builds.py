"""Copy builds into fact_builds, preserving the first non-null values."""

from kernelCI_app.management.sync_facts import SyncFactsCommand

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

_FACT = """
    INSERT INTO fact_builds (
        start_time, _timestamp, duration, misc_id, config_name_id,
        architecture_id, compiler_id, origin_id, lab_id, checkout_id,
        log_url_id, log_excerpt_id, output_files_id, input_files_id,
        config_url_id, command_id, comment_id, status_id, is_dummy, kci_id
    )
    SELECT
        b.start_time, b._timestamp, b.duration, misc.id, config_name.id,
        architecture.id, compiler.id, origin.id, b.lab_id, checkout.id,
        log_url.id, log_excerpt.id, output_files.id, input_files.id,
        config_url.id, command.id, comment.id, status.id,
        b.id LIKE 'maestro:dummy_%', b.id
    FROM _fact_batch b
    JOIN fact_checkouts checkout ON checkout.kci_id = b.checkout_id
    JOIN lookup_origin origin ON origin.value = b.origin
    LEFT JOIN lookup_status status ON status.value = b.status
    LEFT JOIN lookup_config_name config_name ON config_name.value = b.config_name
    LEFT JOIN lookup_architecture architecture ON architecture.value = b.architecture
    LEFT JOIN lookup_compiler compiler ON compiler.value = b.compiler
    LEFT JOIN lookup_log_url log_url ON md5(log_url.value) = md5(b.log_url)
    LEFT JOIN lookup_log_excerpt log_excerpt ON md5(log_excerpt.value) = md5(b.log_excerpt)
    LEFT JOIN lookup_misc misc ON md5(misc.value::text) = md5(b.misc::text)
    LEFT JOIN lookup_output_files output_files
        ON md5(output_files.value::text) = md5(b.output_files::text)
    LEFT JOIN lookup_output_files input_files
        ON md5(input_files.value::text) = md5(b.input_files::text)
    LEFT JOIN lookup_config_url config_url ON md5(config_url.value) = md5(b.config_url)
    LEFT JOIN lookup_command command ON md5(command.value) = md5(b.command)
    LEFT JOIN lookup_comment comment ON md5(comment.value) = md5(b.comment)
    ORDER BY b.id
    ON CONFLICT (kci_id) DO UPDATE SET
        start_time = COALESCE(fact_builds.start_time, EXCLUDED.start_time),
        _timestamp = GREATEST(fact_builds._timestamp, EXCLUDED._timestamp),
        duration = COALESCE(fact_builds.duration, EXCLUDED.duration),
        misc_id = COALESCE(fact_builds.misc_id, EXCLUDED.misc_id),
        config_name_id = COALESCE(fact_builds.config_name_id, EXCLUDED.config_name_id),
        architecture_id = COALESCE(fact_builds.architecture_id, EXCLUDED.architecture_id),
        compiler_id = COALESCE(fact_builds.compiler_id, EXCLUDED.compiler_id),
        origin_id = COALESCE(fact_builds.origin_id, EXCLUDED.origin_id),
        lab_id = COALESCE(fact_builds.lab_id, EXCLUDED.lab_id),
        checkout_id = COALESCE(fact_builds.checkout_id, EXCLUDED.checkout_id),
        log_url_id = COALESCE(fact_builds.log_url_id, EXCLUDED.log_url_id),
        log_excerpt_id = COALESCE(fact_builds.log_excerpt_id, EXCLUDED.log_excerpt_id),
        output_files_id = COALESCE(fact_builds.output_files_id, EXCLUDED.output_files_id),
        input_files_id = COALESCE(fact_builds.input_files_id, EXCLUDED.input_files_id),
        config_url_id = COALESCE(fact_builds.config_url_id, EXCLUDED.config_url_id),
        command_id = COALESCE(fact_builds.command_id, EXCLUDED.command_id),
        comment_id = COALESCE(fact_builds.comment_id, EXCLUDED.comment_id),
        status_id = COALESCE(fact_builds.status_id, EXCLUDED.status_id),
        is_dummy = EXCLUDED.is_dummy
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
        ("lookup_log_url", "log_url"),
        ("lookup_log_excerpt", "log_excerpt"),
        ("lookup_misc", "misc"),
        ("lookup_output_files", "output_files"),
        ("lookup_output_files", "input_files"),
        ("lookup_config_url", "config_url"),
        ("lookup_command", "command"),
        ("lookup_comment", "comment"),
    )
    statements = (_STATUSES, _CHECKOUTS, _FACT)
