import json
from typing import Optional

from django.conf import settings
from django.db import connections
from querybuilder.query import Query

from kernelCI_app.helpers.database import dict_fetchall
from kernelCI_app.models import Builds


def _get_fact_build_details(build_id: str) -> list[dict]:
    # The hourly sync can lag behind ingestion and pruning. Check the source
    # version and read checkout metadata live, even for a checkout stub.
    # For a single build, scalar lookups keep PostgreSQL from planning a large join.
    sql = """
        SELECT
            b.kci_id AS id, b._timestamp, fc.kci_id AS checkout_id,
            origin.value AS build_origin,
            b.start_time, b.duration,
            (SELECT value FROM lookup_comment WHERE id = b.comment_id) AS comment,
            (SELECT value FROM lookup_log_excerpt WHERE id = b.log_excerpt_id) AS log_excerpt,
            (SELECT value FROM lookup_architecture WHERE id = b.architecture_id) AS architecture,
            (SELECT value FROM lookup_command WHERE id = b.command_id) AS command,
            (SELECT value FROM lookup_compiler WHERE id = b.compiler_id) AS compiler,
            (SELECT value FROM lookup_config_name WHERE id = b.config_name_id) AS config_name,
            d.config_url, d.log_url,
            (SELECT value FROM lookup_status WHERE id = b.status_id) AS status,
            (SELECT value FROM lookup_misc WHERE id = b.misc_id) AS misc,
            d.input_files, d.output_files,
            c.tree_name, c.git_repository_branch, c.git_commit_name,
            c.git_repository_url, c.git_commit_hash, c.git_commit_tags, c.origin
        FROM fact_builds b
        JOIN build_details d ON d.build_id = b.id
        JOIN fact_checkouts fc ON fc.id = b.checkout_id
        JOIN builds source ON source.id = b.kci_id
            AND source._timestamp = b._timestamp
            AND source.checkout_id = fc.kci_id
        LEFT JOIN checkouts c ON c.id = fc.kci_id
        JOIN lookup_origin origin ON origin.id = b.origin_id
        WHERE b.kci_id = %s
    """
    return Query().select(sql=sql, sql_args=[build_id])


def get_build_details(build_id: str) -> Optional[list[dict]]:
    if settings.USE_FACT_BUILD_DETAILS:
        rows = _get_fact_build_details(build_id)
        if rows:
            return rows

    build_fields = [
        "id",
        "_timestamp",
        "checkout_id",
        "origin as build_origin",
        "comment",
        "start_time",
        "log_excerpt",
        "duration",
        "architecture",
        "command",
        "compiler",
        "config_name",
        "config_url",
        "log_url",
        "status",
        "misc",
        "input_files",
        "output_files",
    ]

    query = Query().from_table(Builds, build_fields)
    query.join(
        "checkouts",
        join_type="LEFT JOIN",
        fields=[
            "tree_name",
            "git_repository_branch",
            "git_commit_name",
            "git_repository_url",
            "git_commit_hash",
            "git_commit_tags",
            "origin",
        ],
        condition="checkouts.id = builds.checkout_id",
    )
    query.where(**{"builds.id__eq": build_id})

    return query.select()


def get_build_tests(build_id: str) -> Optional[list[dict]]:
    query = """
        SELECT
            tests.id,
            tests.duration,
            tests.status,
            tests.path,
            tests.start_time,
            tests.environment_compatible,
            tests.environment_misc,
            builds.status AS build__status,
            -- TODO remove misc->>'runtime' fallback after lab backfill
            COALESCE(labs.name, tests.misc->>'runtime') AS lab
        FROM tests
        INNER JOIN builds ON tests.build_id = builds.id
        LEFT JOIN labs ON tests.lab_id = labs.id
        WHERE tests.build_id = %s
    """
    with connections["default"].cursor() as cursor:
        cursor.execute(query, [build_id])
        rows = dict_fetchall(cursor)

    for row in rows:
        if isinstance(row["environment_misc"], str):
            row["environment_misc"] = json.loads(row["environment_misc"])
    return rows
