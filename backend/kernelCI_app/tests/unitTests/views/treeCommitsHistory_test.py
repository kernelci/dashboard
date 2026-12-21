from datetime import datetime, timezone
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory

from kernelCI_app.views.treeCommitsHistory import (
    TreeCommitsHistory,
    TreeCommitsHistoryDirect,
    TreeCommitsHistoryList,
)


class TestTreeCommitsHistory(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = TreeCommitsHistory()
        self.direct_view = TreeCommitsHistoryDirect()
        self.commit_hash = "1f44358e5057873ced21617aca6443b8b9e9c191"
        self.url = f"/api/tree/{self.commit_hash}/commits"

    @patch("kernelCI_app.views.treeCommitsHistory.get_tree_commit_history")
    def test_builds_with_hardware_filter_returns_non_empty_response(
        self, mock_get_tree_commit_history
    ):
        mock_get_tree_commit_history.return_value = [
            (
                self.commit_hash,
                "commit-name",
                ["v1"],
                datetime(2026, 2, 1, tzinfo=timezone.utc),
                120,
                "x86_64",
                "gcc",
                "defconfig",
                "PASS",
                "maestro",
                "build-1",
                {"platform": "acer-cp514-2h-1160g7-volteer", "lab": "lab-a"},
                "boot",
                "PASS",
                30,
                ["acer-cp514-2h-1160g7-volteer"],
                {"runtime": {"platform": "acer-cp514-2h-1160g7-volteer"}},
                "maestro",
                "lab-a",
                "test-1",
                None,
                None,
                None,
                "lab-a",
            )
        ]

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "git_url": "https://chromium.googlesource.com/chromiumos/third_party/kernel.git",
                "git_branch": "chromeos-5.4",
                "start_timestamp_in_seconds": "1769779800",
                "end_timestamp_in_seconds": "1771507800",
                "types": "builds",
                "builds_related_to_filtered_tests_only": "true",
                "filter_test.hardware": "acer-cp514-2h-1160g7-volteer",
            },
        )

        response = self.view.get(request, commit_hash=self.commit_hash)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["git_commit_hash"], self.commit_hash)
        self.assertEqual(response.data[0]["builds"]["PASS"], 1)
        self.assertEqual(sum(response.data[0]["boots"].values()), 0)
        self.assertEqual(sum(response.data[0]["tests"].values()), 0)

        mock_get_tree_commit_history.assert_called_once_with(
            commit_hash=self.commit_hash,
            origin="maestro",
            git_url="https://chromium.googlesource.com/chromiumos/third_party/kernel.git",
            git_branch="chromeos-5.4",
            tree_name=None,
            include_types=["builds", "boots", "tests"],
            build_labs=set(),
            boot_labs=set(),
            test_labs=set(),
        )

    @patch("kernelCI_app.views.treeCommitsHistory.get_tree_commit_history")
    def test_builds_default_scope_does_not_expand_include_types(
        self, mock_get_tree_commit_history
    ):
        mock_get_tree_commit_history.return_value = [
            (
                self.commit_hash,
                "commit-name",
                ["v1"],
                datetime(2026, 2, 1, tzinfo=timezone.utc),
                120,
                "x86_64",
                "gcc",
                "defconfig",
                "PASS",
                "maestro",
                "build-1",
                {"platform": "acer-cp514-2h-1160g7-volteer", "lab": "lab-a"},
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                "lab-a",
            )
        ]

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "git_url": "https://chromium.googlesource.com/chromiumos/third_party/kernel.git",
                "git_branch": "chromeos-5.4",
                "types": "builds",
            },
        )

        response = self.view.get(request, commit_hash=self.commit_hash)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["builds"]["PASS"], 1)

        mock_get_tree_commit_history.assert_called_once_with(
            commit_hash=self.commit_hash,
            origin="maestro",
            git_url="https://chromium.googlesource.com/chromiumos/third_party/kernel.git",
            git_branch="chromeos-5.4",
            tree_name=None,
            include_types=["builds"],
            build_labs=set(),
            boot_labs=set(),
            test_labs=set(),
        )

    @patch("kernelCI_app.views.treeCommitsHistory.get_tree_commit_history")
    def test_builds_relation_scope_counts_only_builds_linked_to_filtered_tests(
        self, mock_get_tree_commit_history
    ):
        target_hardware = "acer-cp514-2h-1160g7-volteer"

        mock_get_tree_commit_history.return_value = [
            (
                self.commit_hash,
                "commit-name",
                ["v1"],
                datetime(2026, 2, 1, tzinfo=timezone.utc),
                120,
                "x86_64",
                "gcc",
                "defconfig",
                "PASS",
                "maestro",
                "build-unrelated",
                {"platform": target_hardware, "lab": "lab-a"},
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                "lab-a",
            ),
            (
                self.commit_hash,
                "commit-name",
                ["v1"],
                datetime(2026, 2, 1, tzinfo=timezone.utc),
                180,
                "x86_64",
                "gcc",
                "defconfig",
                "PASS",
                "maestro",
                "build-related",
                {"platform": "some-other-platform", "lab": "lab-a"},
                "boot",
                "PASS",
                30,
                [target_hardware],
                {"runtime": {"platform": target_hardware}},
                "maestro",
                "lab-a",
                "test-related",
                None,
                None,
                None,
                "lab-a",
            ),
        ]

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "git_url": "https://chromium.googlesource.com/chromiumos/third_party/kernel.git",
                "git_branch": "chromeos-5.4",
                "types": "builds",
                "builds_related_to_filtered_tests_only": "true",
                "filter_test.hardware": target_hardware,
            },
        )

        response = self.view.get(request, commit_hash=self.commit_hash)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["builds"]["PASS"], 1)
        self.assertEqual(sum(response.data[0]["boots"].values()), 0)
        self.assertEqual(sum(response.data[0]["tests"].values()), 0)

    @patch("kernelCI_app.views.treeCommitsHistory.get_tree_commit_history")
    def test_direct_tree_details_builds_with_hardware_filter_is_not_empty(
        self, mock_get_tree_commit_history
    ):
        commit_hash = "6bd9ed02871f22beb0e50690b0c3caf457104f7c"
        hardware = "fsl,imx8mp-evk"
        direct_url = f"/api/tree/mainline/master/{commit_hash}/commits"

        mock_get_tree_commit_history.return_value = [
            (
                commit_hash,
                "commit-name",
                ["v1"],
                datetime(2026, 2, 1, tzinfo=timezone.utc),
                120,
                "arm64",
                "gcc",
                "defconfig",
                "PASS",
                "maestro",
                "build-1",
                {"platform": hardware, "lab": "lab-a"},
                None,
                None,
                None,
                None,
                {"platform": "unknown"},
                None,
                "lab-a",
                None,
                None,
                None,
                None,
                "lab-a",
            )
        ]

        request = self.factory.get(
            direct_url,
            {
                "origin": "maestro",
                "git_url": "",
                "git_branch": "master",
                "types": "builds",
                "filter_test.hardware": hardware,
            },
        )

        response = self.direct_view.get(
            request,
            commit_hash=commit_hash,
            tree_name="mainline",
            git_branch="master",
        )

        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.data), 0)
        self.assertEqual(response.data[0]["builds"]["PASS"], 1)


class TestTreeCommitsHistoryList(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = TreeCommitsHistoryList()
        self.url = "/api/tree/commits"

    @patch("kernelCI_app.views.treeCommitsHistory.missing_tree")
    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_success(self, mock_get_aggregated, mock_missing):
        mock_get_aggregated.return_value = [
            {
                "count": 5,
                "git_commit_hash": "abc123",
                "git_commit_name": "v6.1",
                "git_commit_tags": ["v1"],
                "start_time": datetime(2026, 2, 1, tzinfo=timezone.utc),
                "origin": "maestro",
                "status": "PASS",
                "compiler_arch": ["gcc", "x86_64"],
                "config_name": "defconfig",
                "lab": "lab-a",
                "known_issues": ["issue-1,1"],
                "is_build": True,
                "is_boot": False,
                "is_test": False,
            }
        ]

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "commit_hashes": "abc123",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["git_commit_hash"], "abc123")
        self.assertEqual(response.data[0]["builds"]["PASS"], 5)
        mock_get_aggregated.assert_called_once()
        mock_missing.assert_not_called()

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_with_types_filter(self, mock_aggregated):
        mock_aggregated.return_value = [
            {
                "count": 10,
                "git_commit_hash": "abc123",
                "git_commit_name": "v6.1",
                "git_commit_tags": None,
                "start_time": datetime(2026, 2, 1, tzinfo=timezone.utc),
                "origin": "maestro",
                "status": "FAIL",
                "compiler_arch": ["gcc", "x86_64"],
                "config_name": "defconfig",
                "lab": "lab-a",
                "known_issues": None,
                "is_build": False,
                "is_boot": False,
                "is_test": True,
            }
        ]

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "commit_hashes": "abc123",
                "types": "tests",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 200)
        mock_aggregated.assert_called_once()

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_with_no_commit_hashes_returns_error(
        self, mock_aggregated
    ):
        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 400)
        mock_aggregated.assert_not_called()

    def _list_row(self, commit_hash):
        return {
            "count": 5,
            "git_commit_hash": commit_hash,
            "git_commit_name": "v6.1",
            "git_commit_tags": ["v1"],
            "start_time": datetime(2026, 2, 1, tzinfo=timezone.utc),
            "origin": "maestro",
            "status": "PASS",
            "compiler_arch": ["gcc", "x86_64"],
            "config_name": "defconfig",
            "lab": "lab-a",
            "known_issues": None,
            "is_build": True,
            "is_boot": False,
            "is_test": False,
        }

    @patch("kernelCI_app.views.treeCommitsHistory.missing_tree")
    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_unknown_hash_is_404(
        self, mock_aggregated, mock_missing
    ):
        mock_aggregated.return_value = []
        mock_missing.return_value = Response(
            {"error": "Commit not found.", "resource": "commit"}, status=404
        )

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "tree_name": "broonie-spi",
                "git_branch": "for-next",
                "commit_hashes": "missinghash,also-missing",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["resource"], "commit")
        mock_missing.assert_called_once()
        self.assertEqual(mock_missing.call_args.kwargs["commit_hash"], "missinghash")

    @patch("kernelCI_app.views.treeCommitsHistory.missing_tree")
    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_empty_checkout_stays_200(
        self, mock_aggregated, mock_missing
    ):
        mock_aggregated.return_value = []
        mock_missing.return_value = None

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "commit_hashes": "emptyhash",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["git_commit_hash"], "emptyhash")
        self.assertEqual(response.data[0]["builds"]["PASS"], 0)
        self.assertEqual(response.data[0]["boots"]["pass"], 0)
        self.assertEqual(response.data[0]["tests"]["pass"], 0)
        mock_missing.assert_called_once()

    @patch("kernelCI_app.views.treeCommitsHistory.missing_tree")
    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_missing_hash_404s_beside_a_hit(
        self, mock_aggregated, mock_missing
    ):
        mock_aggregated.return_value = [self._list_row("abc123")]
        mock_missing.return_value = Response(
            {"error": "Commit not found.", "resource": "commit"}, status=404
        )

        request = self.factory.get(
            self.url,
            {"origin": "maestro", "commit_hashes": "abc123,missinghash"},
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(mock_missing.call_args.kwargs["commit_hash"], "missinghash")

    @patch("kernelCI_app.views.treeCommitsHistory.missing_tree")
    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_empty_checkout_stays_beside_a_hit(
        self, mock_aggregated, mock_missing
    ):
        mock_aggregated.return_value = [self._list_row("abc123")]
        mock_missing.return_value = None

        request = self.factory.get(
            self.url,
            {"origin": "maestro", "commit_hashes": "abc123,emptyhash"},
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [row["git_commit_hash"] for row in response.data],
            ["abc123", "emptyhash"],
        )
        self.assertEqual(response.data[0]["builds"]["PASS"], 5)
        self.assertEqual(response.data[1]["builds"]["PASS"], 0)
