from datetime import datetime, timezone
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory

from kernelCI_app.constants.general import UNKNOWN_STRING
from kernelCI_app.typeModels.databases import NULL_STATUS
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


def _rollup_row(commit_hash, **counts):
    return {
        "git_commit_hash": commit_hash,
        "git_commit_name": "v6.1",
        "git_commit_tags": [],
        "start_time": datetime(2026, 2, 1, tzinfo=timezone.utc),
        "compiler_arch": ["gcc", "x86_64"],
        "config_name": "defconfig",
        "lab": None,
        "known_issues": None,
        "is_build": False,
        "is_test": True,
        "is_boot": False,
        "pass_tests": 0,
        "fail_tests": 0,
        "skip_tests": 0,
        "error_tests": 0,
        "miss_tests": 0,
        "done_tests": 0,
        "null_tests": 0,
        **counts,
    }


class TestTreeCommitsHistoryList(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = TreeCommitsHistoryList()
        self.url = "/api/tree/commits"
        patcher = patch(
            "kernelCI_app.views.treeCommitsHistory.get_tree_commits_history_rollup",
            side_effect=lambda commit_hashes, **_: [
                row
                for commit_hash in commit_hashes
                for row in (
                    _rollup_row(commit_hash),
                    _rollup_row(commit_hash, is_boot=True, is_test=False),
                )
            ],
        )
        self.mock_rollup = patcher.start()
        self.addCleanup(patcher.stop)

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_success(self, mock_get_aggregated):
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
                "commit_hashes": "abc123,def456",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["git_commit_hash"], "abc123")
        self.assertEqual(response.data[0]["builds"]["PASS"], 5)
        mock_get_aggregated.assert_called_once()

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_with_types_filter(self, mock_aggregated):
        self.mock_rollup.side_effect = None
        self.mock_rollup.return_value = [
            _rollup_row("abc123", fail_tests=10, skip_tests=2, null_tests=1),
            _rollup_row("abc123", is_boot=True, is_test=False, pass_tests=4),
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
        tests = response.data[0]["tests"]
        self.assertEqual((tests["fail"], tests["skip"], tests["null"]), (10, 2, 1))
        self.assertEqual(response.data[0]["boots"]["pass"], 0)
        mock_aggregated.assert_not_called()

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_null_status_and_unknown_config_match_with_or_without_boots(
        self, mock_aggregated
    ):
        self.mock_rollup.side_effect = None
        self.mock_rollup.return_value = [
            _rollup_row("abc123", config_name=UNKNOWN_STRING, null_tests=1)
        ]
        mock_aggregated.return_value = [
            {
                **_rollup_row("abc123", config_name=None),
                "count": 1,
                "status": None,
            }
        ]
        params = {
            "origin": "maestro",
            "commit_hashes": "abc123",
            "filter_test.status": NULL_STATUS,
            "filter_config_name": UNKNOWN_STRING,
        }

        tests_only = self.view.get(
            self.factory.get(self.url, {**params, "types": "tests"})
        )
        with_boots = self.view.get(
            self.factory.get(self.url, {**params, "types": "tests,boots"})
        )

        self.assertEqual(tests_only.data[0]["tests"]["null"], 1)
        self.assertEqual(with_boots.data[0]["tests"]["null"], 1)

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_commit_without_rollup_uses_aggregated_query(self, mock_aggregated):
        self.mock_rollup.side_effect = None
        self.mock_rollup.return_value = [_rollup_row("abc123", pass_tests=4)]
        mock_aggregated.return_value = [
            {
                **_rollup_row("def456"),
                "count": 7,
                "status": "PASS",
            }
        ]

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "commit_hashes": "abc123,def456",
                "types": "tests",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.data[0]["tests"]["pass"], 4)
        self.assertEqual(response.data[1]["tests"]["pass"], 7)
        mock_aggregated.assert_called_once()
        self.assertEqual(mock_aggregated.call_args.kwargs["commit_hashes"], ["def456"])

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_boot_only_rollup_fetches_tests_from_aggregated_query(
        self, mock_aggregated
    ):
        self.mock_rollup.side_effect = None
        self.mock_rollup.return_value = [
            _rollup_row("abc123", is_boot=True, is_test=False, pass_tests=4)
        ]
        mock_aggregated.return_value = [
            {**_rollup_row("abc123"), "count": 9, "status": "PASS"}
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

        self.assertEqual(response.data[0]["tests"]["pass"], 9)
        self.assertEqual(response.data[0]["boots"]["pass"], 0)
        mock_aggregated.assert_called_once()
        self.assertEqual(mock_aggregated.call_args.kwargs["commit_hashes"], ["abc123"])
        self.assertEqual(mock_aggregated.call_args.kwargs["include_types"], ["tests"])

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_partial_rollup_rereads_boots_and_tests_together(self, mock_aggregated):
        self.mock_rollup.side_effect = None
        self.mock_rollup.return_value = [
            _rollup_row("abc123", is_boot=True, is_test=False, pass_tests=4)
        ]

        def aggregated(**kwargs):
            if "builds" in kwargs["include_types"]:
                return []
            return [
                {
                    **_rollup_row("abc123", is_boot=True, is_test=False),
                    "count": 1,
                    "status": "PASS",
                },
                {**_rollup_row("abc123"), "count": 9, "status": "PASS"},
            ]

        mock_aggregated.side_effect = aggregated

        request = self.factory.get(
            self.url,
            {"origin": "maestro", "commit_hashes": "abc123"},
        )

        response = self.view.get(request)

        self.assertEqual(response.data[0]["boots"]["pass"], 1)
        self.assertEqual(response.data[0]["tests"]["pass"], 9)
        self.assertEqual(
            [call.kwargs["include_types"] for call in mock_aggregated.call_args_list],
            [["boots", "tests"], ["builds"]],
        )

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_repeated_test_type_is_counted_once(self, mock_aggregated):
        self.mock_rollup.side_effect = None
        self.mock_rollup.return_value = []
        mock_aggregated.return_value = [
            {**_rollup_row("abc123"), "count": 3, "status": "PASS"}
        ]

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "commit_hashes": "abc123",
                "types": "tests,tests",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.data[0]["tests"]["pass"], 3)
        mock_aggregated.assert_called_once()

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_rollup_unsupported_filter_uses_aggregated_query(self, mock_aggregated):
        mock_aggregated.return_value = []

        for name, value in (
            ("filter_test.duration_[gte]", "1"),
            ("filter_test.hardware", "fsl,imx8mp-evk"),
            ("filter_test.issue", "redhat:issue_2504,1774431662"),
            ("filter_boot.issue", "Uncategorized"),
        ):
            with self.subTest(filter=name):
                mock_aggregated.reset_mock()
                request = self.factory.get(
                    self.url,
                    {
                        "origin": "maestro",
                        "commit_hashes": "abc123",
                        "types": "tests",
                        name: value,
                    },
                )

                response = self.view.get(request)

                self.assertEqual(response.status_code, 200)
                self.mock_rollup.assert_not_called()
                mock_aggregated.assert_called_once()

        mock_aggregated.reset_mock()
        self.mock_rollup.reset_mock()
        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "commit_hashes": "abc123",
                "types": "tests",
                "filter_build.issue": "redhat:issue_1,1",
            },
        )
        response = self.view.get(request)
        self.assertEqual(response.status_code, 200)
        self.mock_rollup.assert_called_once()
        mock_aggregated.assert_not_called()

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

    @patch(
        "kernelCI_app.views.treeCommitsHistory.get_tree_commit_history_hashes_aggregated"
    )
    def test_tree_commits_history_list_empty_results(self, mock_aggregated):
        mock_aggregated.return_value = []

        request = self.factory.get(
            self.url,
            {
                "origin": "maestro",
                "commit_hashes": "nonexistent_hash",
            },
        )

        response = self.view.get(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["git_commit_hash"], "nonexistent_hash")
        self.assertEqual(response.data[0]["builds"]["PASS"], 0)
        self.assertEqual(response.data[0]["boots"]["pass"], 0)
        self.assertEqual(response.data[0]["tests"]["pass"], 0)
        mock_aggregated.assert_called_once()
