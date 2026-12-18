from typing import Optional

from django.conf import settings
from django.db import connection, transaction

from kernelCI_app.cache import get_query_cache, set_query_cache
from kernelCI_app.helpers.database import dict_fetchall
from kernelCI_app.typeModels.databases import (
    Origin,
    Test__StartTime,
    Timestamp,
)


def get_test_details_data(*, test_id: str) -> list[dict]:
    params = {"test_id": test_id}

    if settings.USE_FACT_TEST_DETAILS:
        dimensions = """
            (SELECT value FROM lookup_compiler WHERE id = b.compiler_id) AS compiler,
            (SELECT value FROM lookup_architecture WHERE id = b.architecture_id) AS architecture,
            (SELECT value FROM lookup_config_name WHERE id = b.config_name_id) AS config_name
        """
        # Keep the test when its build is missing or only a stub.
        joins = """
            LEFT JOIN fact_builds b ON b.kci_id = t.build_id AND b.origin_id IS NOT NULL
            LEFT JOIN fact_checkouts fc ON fc.id = b.checkout_id
            LEFT JOIN checkouts c ON c.id = fc.kci_id
        """
    else:
        dimensions = "B.COMPILER, B.ARCHITECTURE, B.CONFIG_NAME"
        joins = """
            LEFT JOIN BUILDS B ON T.BUILD_ID = B.ID
            LEFT JOIN CHECKOUTS C ON B.CHECKOUT_ID = C.ID
        """

    query = f"""
    SELECT
        T._TIMESTAMP,
        T.ID,
        T.BUILD_ID,
        T.STATUS,
        T.PATH,
        T.LOG_EXCERPT,
        T.LOG_URL,
        T.MISC,
        T.ENVIRONMENT_MISC,
        T.START_TIME,
        T.ENVIRONMENT_COMPATIBLE,
        T.OUTPUT_FILES,
        T.INPUT_FILES,
        T.ORIGIN AS TEST_ORIGIN,
        {dimensions},
        C.GIT_COMMIT_HASH,
        C.GIT_REPOSITORY_BRANCH,
        C.GIT_REPOSITORY_URL,
        C.GIT_COMMIT_TAGS,
        C.TREE_NAME,
        C.ORIGIN
    FROM
        TESTS T
        {joins}
    WHERE
        T.ID = %(test_id)s
    """

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        return dict_fetchall(cursor)


def get_test_status_history(
    *,
    path: str,
    origin: Origin,
    git_repository_url: str,
    git_repository_branch: str,
    platform: Optional[str],
    test_start_time: Test__StartTime,
    config_name: str,
    field_timestamp: Timestamp,
    group_size: int,
):
    use_facts = settings.USE_FACT_TEST_STATUS_HISTORY
    cache_key = "TestStatusHistory-facts" if use_facts else "TestStatusHistory"
    params = {
        "path": path,
        "origin": origin,
        "git_repository_url": git_repository_url,
        "git_repository_branch": git_repository_branch,
        "config_name": config_name,
        "group_size": group_size,
        "field_timestamp": field_timestamp,
        "platform": platform,
        "test_start_time": test_start_time,
    }

    if rows := get_query_cache(key=cache_key, params=params):
        return rows

    if platform is None:
        platform_clause = "AND T.ENVIRONMENT_MISC ->> 'platform' IS NULL"
    else:
        platform_clause = "AND T.ENVIRONMENT_MISC ->> 'platform' = %(platform)s"

    if test_start_time is None:
        if field_timestamp is None:
            time_clause = "AND T.START_TIME IS NULL AND T._TIMESTAMP IS NULL"
            order_clause = "ORDER BY T._TIMESTAMP DESC"
        else:
            time_clause = "AND T._TIMESTAMP <= %(field_timestamp)s"
            order_clause = "ORDER BY T._TIMESTAMP DESC"
    else:
        time_clause = "AND T.START_TIME <= %(test_start_time)s"
        order_clause = "ORDER BY T.START_TIME DESC"

    if use_facts:
        joins = """
            JOIN fact_builds b ON b.kci_id = t.build_id AND b.origin_id IS NOT NULL
            JOIN fact_checkouts fc ON fc.id = b.checkout_id
            JOIN checkouts c ON c.id = fc.kci_id
        """
        config_clause = """
            b.config_name_id = (
                SELECT id FROM lookup_config_name WHERE value = %(config_name)s
            )
        """
    else:
        joins = """
            INNER JOIN BUILDS B ON T.BUILD_ID = B.ID
            INNER JOIN CHECKOUTS C ON B.CHECKOUT_ID = C.ID
        """
        config_clause = "B.CONFIG_NAME = %(config_name)s"

    # Equal timestamps must produce the same regression window for both readers.
    query = f"""
        SELECT
            T.START_TIME,
            T.ID,
            COALESCE(T.STATUS, 'NULL') AS status,
            C.GIT_COMMIT_HASH AS build__checkout__git_commit_hash
        FROM
            TESTS T
        {joins}
        WHERE
            T.PATH = %(path)s
            AND C.ORIGIN = %(origin)s
            AND C.GIT_REPOSITORY_URL = %(git_repository_url)s
            AND C.GIT_REPOSITORY_BRANCH = %(git_repository_branch)s
            AND {config_clause}
            {platform_clause}
            {time_clause}
        {order_clause}, T.ID
        LIMIT %(group_size)s;
    """

    with transaction.atomic():
        with connection.cursor() as cursor:
            # do not let postgres planner use a slow nested loop in the query
            # a hashed approach should always be faster here
            cursor.execute("SET LOCAL enable_nestloop = off")
            cursor.execute(query, params)
            rows = dict_fetchall(cursor)
            set_query_cache(key=cache_key, params=params, rows=rows)
            return rows
