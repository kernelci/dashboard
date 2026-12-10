import re
from datetime import datetime
from unittest.mock import MagicMock, patch

from kernelCI_app.queries.hardware import (
    _and_origin_clause,
    _generate_query_params,
    _origin_clause,
    get_hardware_commit_history,
    get_hardware_details_data,
    get_hardware_details_summary,
    get_hardware_trees_data,
    query_build_records,
    query_records,
)
from kernelCI_app.tests.unitTests.queries.conftest import (
    TEST_TREE,
    setup_mock_cursor,
)
from kernelCI_app.typeModels.hardwareDetails import CommitHead

START_DATE = datetime(2025, 11, 11)
END_DATE = datetime(2025, 11, 12)


class TestGetHardwareDetailsData:
    @patch("kernelCI_app.queries.hardware.get_query_cache")
    def test_get_hardware_details_data_from_cache(self, mock_get_cache):
        cached_data = [{"id": "test", "status": "PASS"}]
        mock_get_cache.return_value = cached_data

        result = get_hardware_details_data(
            hardware_id="hardware",
            trees_with_selected_commits=[TEST_TREE],
            start_datetime=START_DATE,
            end_datetime=END_DATE,
        )

        assert result == cached_data

    @patch("kernelCI_app.queries.hardware.get_query_cache")
    @patch("kernelCI_app.queries.hardware.set_query_cache")
    @patch("kernelCI_app.queries.hardware.query_records")
    def test_get_hardware_details_data_from_database(
        self, mock_query_records, mock_set_cache, mock_get_cache
    ):
        expected_data = [{"id": "test", "status": "PASS"}]
        mock_get_cache.return_value = None
        mock_query_records.return_value = expected_data

        result = get_hardware_details_data(
            hardware_id="hardware",
            trees_with_selected_commits=[TEST_TREE],
            start_datetime=START_DATE,
            end_datetime=END_DATE,
        )

        assert result == expected_data
        mock_query_records.assert_called_once()
        mock_set_cache.assert_called_once()


class TestGetHardwareTreesData:
    @patch("kernelCI_app.queries.hardware.get_query_cache")
    def test_get_hardware_trees_data_from_cache(self, mock_get_cache):
        cached_trees = [TEST_TREE]
        mock_get_cache.return_value = cached_trees

        result = get_hardware_trees_data(
            hardware_id="hardware",
            start_datetime=START_DATE,
            end_datetime=END_DATE,
        )

        assert result == cached_trees

    @patch("kernelCI_app.queries.hardware.get_query_cache")
    @patch("kernelCI_app.queries.hardware.set_query_cache")
    @patch("kernelCI_app.queries.hardware.dict_fetchall")
    @patch("kernelCI_app.queries.hardware.connections")
    def test_get_hardware_trees_data_from_database(
        self, mock_connections, mock_dict_fetchall, mock_set_cache, mock_get_cache
    ):
        tree_records = [
            {
                "tree_name": "mainline",
                "origin": "maestro",
                "git_repository_branch": "master",
                "git_repository_url": "https://my_url.com",
                "git_commit_name": "v6.1",
                "git_commit_hash": "abc123",
                "git_commit_tags": None,
            }
        ]
        mock_get_cache.return_value = None
        mock_dict_fetchall.return_value = tree_records
        mock_cursor = setup_mock_cursor(mock_connections.__getitem__.return_value)

        result = get_hardware_trees_data(
            hardware_id="hardware",
            start_datetime=START_DATE,
            end_datetime=END_DATE,
        )

        assert len(result) == 1
        assert result[0].tree_name == "mainline"
        executed_query = mock_cursor.execute.call_args[0][0]
        assert "HS.test_origin" not in executed_query
        mock_set_cache.assert_called_once()
        mock_connections.__getitem__.assert_called_with("default")


class TestGetHardwareDetailsSummary:
    @patch("kernelCI_app.queries.hardware.get_query_cache", return_value=None)
    @patch("kernelCI_app.queries.hardware.set_query_cache")
    @patch("kernelCI_app.queries.hardware.dict_fetchall", return_value=[])
    @patch("kernelCI_app.queries.hardware.connection")
    def test_filters_by_checkout_identity(
        self, mock_connection, mock_dict_fetchall, mock_set_cache, mock_get_cache
    ):
        mock_cursor = setup_mock_cursor(mock_connection)

        get_hardware_details_summary(
            hardware_id="hardware",
            checkouts=[
                ("mainline", "https://git.kernel.org", "master", "abc123", "maestro"),
                ("mainline", "https://git.kernel.org", "for-next", "abc123", "broonie"),
            ],
            start_datetime=START_DATE,
            end_datetime=END_DATE,
        )

        executed_query, params = mock_cursor.execute.call_args[0]

        assert "checkouts.tree_name" in executed_query
        assert "checkouts.git_repository_branch" in executed_query
        assert "checkouts.git_commit_hash" in executed_query
        assert "checkouts.origin" in executed_query
        assert "ANY(%(commits)s)" not in executed_query
        assert params["tree_name0"] == "mainline"
        assert params["git_repository_branch0"] == "master"
        assert params["commit_hash0"] == "abc123"
        assert params["checkout_origin0"] == "maestro"
        assert params["git_repository_branch1"] == "for-next"
        assert params["checkout_origin1"] == "broonie"
        assert "tests.origin" not in executed_query
        assert "builds.origin" not in executed_query
        # An OR across both platform columns falls back to a tests.start_time scan.
        assert "OR tests.environment_compatible" not in executed_query

    @patch("kernelCI_app.queries.hardware.get_query_cache", return_value=None)
    @patch("kernelCI_app.queries.hardware.set_query_cache")
    @patch("kernelCI_app.queries.hardware.dict_fetchall", return_value=[])
    @patch("kernelCI_app.queries.hardware.connection")
    def test_one_selected_origin_stays_an_equality(
        self, mock_connection, mock_dict_fetchall, mock_set_cache, mock_get_cache
    ):
        mock_cursor = setup_mock_cursor(mock_connection)

        get_hardware_details_summary(
            hardware_id="hardware",
            test_origins=["ti"],
            build_origins=["maestro"],
            checkouts=[
                ("mainline", "https://git.kernel.org", "master", "abc123", "maestro"),
            ],
            start_datetime=START_DATE,
            end_datetime=END_DATE,
        )

        executed_query, params = mock_cursor.execute.call_args[0]
        assert "tests.origin = %(test_origins)s" in executed_query
        assert "builds.origin = %(build_origins)s" in executed_query
        assert "ANY" not in executed_query
        assert params["test_origins"] == "ti"
        assert params["build_origins"] == "maestro"

    def test_absent_origin_adds_no_predicate(self):
        clause, params = _and_origin_clause("C.origin", None, "checkout_origins")
        assert clause == ""
        assert params == {}

        clause, params = _and_origin_clause(
            "C.origin", ["linaro_pull_labs"], "checkout_origins"
        )
        assert clause == "AND C.origin = %(checkout_origins)s"
        assert params == {"checkout_origins": "linaro_pull_labs"}

    def test_origin_clause_uses_any_for_several_values(self):
        clause, params = _origin_clause(
            "tests.origin", ["maestro", "ti"], "test_origins"
        )
        assert clause == "tests.origin = ANY(%(test_origins)s)"
        assert params == {"test_origins": ["maestro", "ti"]}

    @patch("kernelCI_app.queries.hardware.connection")
    def test_skips_query_without_checkouts(self, mock_connection):
        result = get_hardware_details_summary(
            hardware_id="hardware",
            checkouts=[],
            start_datetime=START_DATE,
            end_datetime=END_DATE,
        )

        assert result == []
        mock_connection.cursor.assert_not_called()


class TestGenerateQueryParams:
    def test_generate_query_params_single_commit(self):
        commit_heads = [
            CommitHead(
                treeName="mainline",
                repositoryUrl="https://my_url.com",
                branch="master",
                commitHash="abc123",
            )
        ]

        result = _generate_query_params(commit_heads, default_origin="maestro")

        assert "tuple_str" in result
        assert "query_params" in result
        assert result["query_params"]["tree_name0"] == "mainline"
        assert result["query_params"]["git_commit_hash0"] == "abc123"
        assert result["query_params"]["checkout_origin0"] == "maestro"

    def test_generate_query_params_multiple_commits(self):
        commit_heads = [
            CommitHead(
                treeName="mainline",
                repositoryUrl="https://my_url.com",
                branch="master",
                commitHash="abc123",
            ),
            CommitHead(
                treeName="next",
                repositoryUrl="https://my_url.com",
                branch="master",
                commitHash="def456",
            ),
        ]

        result = _generate_query_params(commit_heads, default_origin="maestro")

        assert len(result["query_params"]) == 10
        assert "tree_name0" in result["query_params"]
        assert "tree_name1" in result["query_params"]


class TestGetHardwareCommitHistory:
    @patch("kernelCI_app.queries.hardware.connection")
    def test_get_hardware_commit_history_success(self, mock_connection):
        expected_result = [("abc123", "v6.1", None, datetime(2025, 11, 12))]
        mock_cursor = setup_mock_cursor(mock_connection)
        mock_cursor.fetchall.return_value = expected_result

        result = get_hardware_commit_history(
            origin="maestro",
            start_date=datetime(2025, 11, 11),
            end_date=datetime(2025, 11, 12),
            commit_heads=[
                CommitHead(
                    treeName="mainline",
                    repositoryUrl="https://my_url.com",
                    branch="master",
                    commitHash="abc123",
                    origin="broonie",
                )
            ],
        )

        assert result == expected_result
        executed_query, params = mock_cursor.execute.call_args[0]
        assert "c.origin = fc.origin" in executed_query
        assert "c.origin = %(origin)s" not in executed_query
        assert params["checkout_origin0"] == "broonie"

    @patch("kernelCI_app.queries.hardware.connection")
    def test_get_hardware_commit_history_empty_commits(self, mock_connection):
        result = get_hardware_commit_history(
            origin="maestro",
            start_date=datetime(2025, 11, 11),
            end_date=datetime(2025, 11, 12),
            commit_heads=[],
        )

        assert result is None
        mock_connection.cursor.assert_not_called()


@patch("kernelCI_app.queries.hardware.transaction", MagicMock())
class TestQueryRecords:
    @patch("kernelCI_app.queries.hardware.connection")
    def test_query_records_success(self, mock_connection):
        expected_result = [{"id": "test", "status": "PASS"}]
        mock_cursor = setup_mock_cursor(mock_connection)
        mock_cursor.description = [("id",), ("status",)]
        mock_cursor.__iter__.return_value = iter([("test", "PASS")])

        result = query_records(
            hardware_id="hardware",
            trees=[TEST_TREE],
            start_date=START_DATE,
            end_date=END_DATE,
        )

        assert result == expected_result
        assert mock_cursor.execute.call_args_list[0].args == (
            "SET LOCAL join_collapse_limit = 1",
        )
        executed_query, params = mock_cursor.execute.call_args[0]
        assert re.search(r"FROM\s+platform_tests\s+INNER JOIN tests", executed_query)
        assert "checkouts.tree_name" in executed_query
        assert "checkouts.git_commit_hash" in executed_query
        assert "git_commit_hash IN" not in executed_query
        assert "AND tests.origin" not in executed_query
        assert params[-5:] == [
            "mainline",
            "https://my_url.com",
            "master",
            "abc123",
            "maestro",
        ]
        assert "jsonb_build_object('error_msg', tests.misc -> 'error_msg')" in (
            executed_query
        )
        assert "jsonb_build_object('lab', builds.misc -> 'lab')" in executed_query
        assert "tests.environment_misc AS environment_misc" not in executed_query
        assert "tests.comment" not in executed_query
        assert "incidents.id" not in executed_query
        assert "git_commit_name" not in executed_query
        assert "WITH hardware_rows" not in executed_query

        query_records(
            hardware_id="hardware",
            trees=[TEST_TREE],
            start_date=START_DATE,
            end_date=END_DATE,
            full_environment_misc=True,
        )
        full_query = mock_cursor.execute.call_args[0][0]
        assert "tests.environment_misc AS environment_misc" in full_query
        assert "tests.misc AS misc" in full_query
        assert "builds.misc AS build__misc" in full_query
        assert "jsonb_build_object" not in full_query

        query_records(
            hardware_id="hardware",
            trees=[TEST_TREE],
            start_date=START_DATE,
            end_date=END_DATE,
            history_only=True,
        )
        history_query = mock_cursor.execute.call_args[0][0]
        assert "tests.misc," not in history_query
        assert "builds.misc -> 'lab'" not in history_query
        assert "jsonb_build_object" in history_query
        assert "tests.environment_misc AS environment_misc" not in history_query
        assert "incidents.issue_id AS incidents__issue__id" in history_query
        assert "incidents.test_id AS incidents__test_id" in history_query
        assert "T7.issue_id AS build__incidents__issue__id" in history_query
        assert "tests.misc->>'runtime'" in history_query

        query_records(
            hardware_id="hardware",
            trees=[TEST_TREE],
            start_date=START_DATE,
            end_date=END_DATE,
            history_only=True,
            full_environment_misc=True,
        )
        full_misc_query = mock_cursor.execute.call_args[0][0]
        assert "tests.environment_misc AS environment_misc" in full_misc_query
        assert "jsonb_build_object" not in full_misc_query

    @patch("kernelCI_app.queries.hardware.connection")
    def test_query_build_records_misc_projection(self, mock_connection):
        mock_cursor = setup_mock_cursor(mock_connection)
        mock_cursor.description = [("id",)]
        mock_cursor.__iter__.return_value = iter([])

        query_build_records(
            hardware_id="hardware",
            trees=[TEST_TREE],
            start_date=START_DATE,
            end_date=END_DATE,
            full_environment_misc=True,
        )
        full_query = mock_cursor.execute.call_args[0][0]
        assert "tests.misc AS misc" in full_query
        assert "builds.misc AS build__misc" in full_query
        assert "jsonb_build_object" not in full_query
