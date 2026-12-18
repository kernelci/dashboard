from unittest.mock import patch

from kernelCI_app.queries.tree import (
    get_latest_tree,
    get_tree_details_data,
)
from kernelCI_app.tests.unitTests.queries.conftest import setup_mock_cursor


class TestGetTreeDetailsData:
    @patch("kernelCI_app.queries.tree.get_query_cache")
    def test_get_tree_details_data_from_cache(self, mock_get_cache):
        cached_data = [("row1", "row2")]
        mock_get_cache.return_value = cached_data

        result = get_tree_details_data(
            origin_param="maestro",
            git_url_param="https://my_url.com",
            git_branch_param="master",
            commit_hash="abc123",
        )

        assert result == cached_data

    @patch("kernelCI_app.queries.tree.get_query_cache")
    @patch("kernelCI_app.queries.tree.set_query_cache")
    @patch("kernelCI_app.queries.tree.connection")
    def test_get_tree_details_data_from_database(
        self,
        mock_connection,
        mock_set_cache,
        mock_get_cache,
    ):
        expected_data = [("row1", "row2")]
        mock_get_cache.return_value = None
        mock_cursor = setup_mock_cursor(mock_connection)
        mock_cursor.fetchall.return_value = expected_data

        result = get_tree_details_data(
            origin_param="maestro",
            git_url_param="https://my_url.com",
            git_branch_param="master",
            commit_hash="abc123",
        )

        assert result == expected_data
        sql = mock_cursor.execute.call_args[0][0]
        assert sql.count("fact_checkouts_read") == 1
        assert "UNION ALL" in sql
        assert "FROM checkouts" not in sql
        assert "checkouts.tree_id IN (SELECT id FROM checkout_trees WHERE" in sql
        assert (
            "git_repository_url IS NOT DISTINCT FROM NULLIF(%(git_url_param)s, '')"
            in sql
        )
        assert "tree_name IS NOT DISTINCT FROM" not in sql
        mock_set_cache.assert_called_once()


class TestGetLatestTree:
    @patch("kernelCI_app.queries.tree.dict_fetchall")
    @patch("kernelCI_app.queries.tree.connection")
    def test_get_latest_tree_success(self, mock_connection, mock_fetch):
        expected_result = {"git_commit_hash": "abc123", "tree_name": "mainline"}
        mock_fetch.return_value = [expected_result]

        result = get_latest_tree(
            tree_name="mainline",
            git_branch="master",
            origin="maestro",
            git_commit_hash="abc123",
        )

        assert result == expected_result
        sql = mock_connection.cursor.return_value.__enter__.return_value.execute.call_args[
            0
        ][0]
        assert "fact_checkouts" in sql
        assert "checkout_trees" in sql
        assert "UNION ALL" in sql

    @patch("kernelCI_app.queries.tree.dict_fetchall", return_value=[])
    @patch("kernelCI_app.queries.tree.connection")
    def test_get_latest_tree_not_found(self, mock_connection, mock_fetch):
        result = get_latest_tree(
            tree_name="nonexistent_tree",
            git_branch="master",
            origin="maestro",
            git_commit_hash=None,
        )

        assert result is None
        sql = mock_connection.cursor.return_value.__enter__.return_value.execute.call_args[
            0
        ][0]
        assert "UNION ALL" not in sql
        mock_fetch.assert_called_once()

    @patch("kernelCI_app.queries.tree.dict_fetchall", return_value=[])
    @patch("kernelCI_app.queries.tree.connection")
    def test_get_latest_tree_not_found_with_commit_hash(
        self, mock_connection, mock_fetch
    ):
        result = get_latest_tree(
            tree_name="nonexistent_tree",
            git_branch="master",
            origin="maestro",
            git_commit_hash="nonexistent_hash",
        )

        assert result is None
        sql = mock_connection.cursor.return_value.__enter__.return_value.execute.call_args[
            0
        ][0]
        assert "UNION ALL" in sql
        mock_fetch.assert_called_once()
