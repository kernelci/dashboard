import json
from typing import Optional

from django.conf import settings
from django.db import connections
from querybuilder.query import Query

from kernelCI_app.helpers.database import dict_fetchall
from kernelCI_app.models import Builds


def _get_fact_build_details(build_id: str) -> list[dict]:
    # Read checkout metadata live, even when fact_checkouts is still a stub.
    # For a single build, scalar lookups keep PostgreSQL from planning a large join.
    sql = """
        SELECT
            b.kci_id AS id, b._timestamp, fc.kci_id AS checkout_id,
            (SELECT value FROM lookup_origin WHERE id = b.origin_id) AS build_origin,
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
        LEFT JOIN build_details d ON d.build_id = b.id
        JOIN fact_checkouts fc ON fc.id = b.checkout_id
        LEFT JOIN checkouts c ON c.id = fc.kci_id
        WHERE b.kci_id = %s AND b.origin_id IS NOT NULL
    """
    return Query().select(sql=sql, sql_args=[build_id])


def get_build_details(build_id: str) -> Optional[list[dict]]:
    if settings.USE_FACT_BUILD_DETAILS:
        return _get_fact_build_details(build_id)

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


def build_status_source(*, use_facts: bool) -> str:
    if not use_facts:
        return "builds"

    # A build without an origin is a stub. A null status is valid.
    return """(
        SELECT b.kci_id AS id, s.value AS status
        FROM fact_builds b
        LEFT JOIN lookup_status s ON s.id = b.status_id
        WHERE b.origin_id IS NOT NULL
    )"""


def get_build_tests(build_id: str) -> Optional[list[dict]]:
    source = build_status_source(use_facts=settings.USE_FACT_BUILD_TESTS)
    query = f"""
        SELECT
            tests.id,
            tests.duration,
            tests.status,
            tests.path,
            tests.start_time,
            tests.environment_compatible,
            tests.environment_misc,
            b.status AS build__status,
            -- TODO remove misc->>'runtime' fallback after lab backfill
            COALESCE(labs.name, tests.misc->>'runtime') AS lab
        FROM tests
        INNER JOIN {source} b ON tests.build_id = b.id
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
