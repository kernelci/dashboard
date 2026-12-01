import json
from http import HTTPStatus
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.views.hardwareDetailsSummaryView import HardwareDetailsSummary

SUMMARY_ROW = {
    "status": "PASS",
    "count": 1,
    "incidents_count": 0,
    "known_issues": [],
    "environment_compatible": ["test_hardware"],
    "config_name": "defconfig",
    "origin": "maestro",
    "lab": "lab1",
    "platform": "plat",
    "is_build": True,
    "is_test": False,
    "is_boot": False,
    "compiler_arch": ["gcc", "x86_64"],
    "tree_name": "mainline",
    "git_repository_url": "https://git.kernel.org",
    "git_repository_branch": "master",
    "git_commit_name": "v6.0",
    "git_commit_hash": "abc123",
    "git_commit_tags": ["v6.0"],
}

BODY = {
    "origin": "maestro",
    "startTimestampInSeconds": 1737487800,
    "endTimestampInSeconds": 1737574200,
    "selectedCommits": {},
}

QUERY_PATCH = (
    "kernelCI_app.views.hardwareDetailsSummaryView.get_hardware_details_summary"
)
HEADS_PATCH = (
    "kernelCI_app.views.hardwareDetailsSummaryView.get_hardware_trees_head_commits"
)
REGISTRY_PATCH = "kernelCI_app.views.hardwareDetailsSummaryView.is_hardware_in_registry"


class TestHardwareDetailsSummarySkipTwinQuery(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.hardware_id = "test_hardware"
        self.heads = [
            ("0", "mainline", "https://git.kernel.org", "master", "abc123", "maestro"),
            ("1", "next", "https://git.kernel.org", "master", "def456", "maestro"),
        ]

    def _post(self, body, *, in_registry=False, version=None):
        request = self.factory.post(
            "/hardware/test_hardware/summary",
            data=json.dumps(body),
            content_type="application/json",
        )
        if version is not None:
            request.version = version
        with (
            patch(REGISTRY_PATCH, return_value=in_registry),
            patch(
                "kernelCI_app.views.hardwareDetailsSummaryView.get_first_hardware_registry",
                return_value=None,
            ),
        ):
            return HardwareDetailsSummary().post(request, hardware_id=self.hardware_id)

    def _body(self, **overrides):
        body = dict(BODY)
        body.update(overrides)
        return body

    def _assert_query_count(self, body, n):
        with (
            patch(HEADS_PATCH) as mock_heads,
            patch(QUERY_PATCH) as mock_query,
        ):
            mock_heads.return_value = self.heads
            mock_query.return_value = [SUMMARY_ROW]
            response = self._post(body)
            self.assertEqual(response.status_code, HTTPStatus.OK)
            self.assertEqual(mock_query.call_count, n)

    def test_reuses_when_sql_matches_heads(self):
        cases = {
            "default": self._body(),
            "python_filter": self._body(filter={"filter_boot.status": "FAIL"}),
            "head_tokens": self._body(selectedCommits={"0": "head", "1": "head"}),
            "head_tokens_extra_key": self._body(
                selectedCommits={"0": "head", "1": "head", "99": "ignored"}
            ),
            "raw_hashes": self._body(selectedCommits={"0": "abc123", "1": "def456"}),
        }
        for name, body in cases.items():
            with self.subTest(name):
                self._assert_query_count(body, 1)

    def test_same_commit_on_two_origins_stays_two_trees(self):
        other_origin = {**SUMMARY_ROW, "origin": "broonie"}

        trees, _ = HardwareDetailsSummary().aggregate_common(
            [SUMMARY_ROW, other_origin], self.hardware_id
        )

        self.assertEqual(len(trees), 2)
        self.assertEqual(len({tree.index for tree in trees}), 2)
        for tree in trees:
            self.assertEqual(tree.selected_commit_status["builds"].PASS, 1)

    def test_tree_status_is_head_only_while_summary_counts_window(self):
        older = {
            **SUMMARY_ROW,
            "status": "FAIL",
            "config_name": "kselftest",
            "git_commit_name": "v5.9",
            "git_commit_hash": "old999",
        }
        with patch(HEADS_PATCH) as mock_heads, patch(QUERY_PATCH) as mock_query:
            mock_heads.return_value = self.heads
            mock_query.return_value = [older, SUMMARY_ROW]
            response = self._post(self._body())

        builds = response.data["summary"]["builds"]["status"]
        self.assertEqual((builds["PASS"], builds["FAIL"]), (1, 1))
        [tree] = response.data["common"]["trees"]
        self.assertEqual(tree["head_git_commit_name"], "v6.0")
        tree_builds = tree["selected_commit_status"]["builds"]
        self.assertEqual((tree_builds["PASS"], tree_builds["FAIL"]), (1, 0))
        self.assertIn("kselftest", response.data["filters"]["all"]["configs"])

    def test_empty_selected_summary_keeps_head_trees(self):
        with patch(HEADS_PATCH) as mock_heads, patch(QUERY_PATCH) as mock_query:
            mock_heads.return_value = self.heads
            mock_query.side_effect = [[], [SUMMARY_ROW]]
            response = self._post(self._body(selectedCommits={"0": "deadbeef"}))

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertNotIn("error", response.data)
        self.assertEqual(mock_query.call_count, 2)
        self.assertEqual(response.data["summary"]["builds"]["status"]["PASS"], 0)
        self.assertEqual(len(response.data["common"]["trees"]), 1)
        self.assertFalse(response.data["common"]["in_registry"])

    def test_reports_registry_membership(self):
        with patch(HEADS_PATCH) as mock_heads, patch(QUERY_PATCH) as mock_query:
            mock_heads.return_value = self.heads
            mock_query.return_value = [SUMMARY_ROW]
            response = self._post(self._body(), in_registry=True)

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.data["common"]["in_registry"])

    def test_empty_heads_keeps_legacy_error(self):
        with (
            patch(HEADS_PATCH, return_value=[]),
            patch(QUERY_PATCH) as mock_query,
            patch(
                "kernelCI_app.helpers.errorHandling.hardware_retained"
            ) as mock_retained,
        ):
            response = self._post(self._body())

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.data, {"error": ClientStrings.HARDWARE_NO_COMMITS})
        mock_query.assert_not_called()
        mock_retained.assert_not_called()

    def test_v2_unknown_hardware_is_404(self):
        with (
            patch(HEADS_PATCH, return_value=[]),
            patch(QUERY_PATCH) as mock_query,
            patch(
                "kernelCI_app.helpers.errorHandling.hardware_retained",
                return_value=False,
            ),
        ):
            response = self._post(self._body(), version="v2")

        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)
        self.assertEqual(response.data["resource"], "hardware")
        self.assertEqual(response.data["error"], ClientStrings.HARDWARE_NOT_FOUND)
        mock_query.assert_not_called()

    def test_v2_empty_head_summary_keeps_selected_counts(self):
        with (
            patch(HEADS_PATCH, return_value=self.heads),
            patch(QUERY_PATCH) as mock_query,
            patch(
                "kernelCI_app.helpers.errorHandling.hardware_retained",
                return_value=True,
            ),
        ):
            mock_query.side_effect = [[SUMMARY_ROW], []]
            response = self._post(
                self._body(selectedCommits={"0": "deadbeef"}),
                version="v2",
            )

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.data["summary"]["builds"]["status"]["PASS"], 1)
        self.assertEqual(response.data["common"]["trees"], [])
        self.assertEqual(mock_query.call_count, 2)

    def test_legacy_empty_head_summary_stays_error(self):
        with (
            patch(HEADS_PATCH, return_value=self.heads),
            patch(QUERY_PATCH) as mock_query,
        ):
            mock_query.side_effect = [[SUMMARY_ROW], []]
            response = self._post(self._body(selectedCommits={"0": "deadbeef"}))

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.data, {"error": ClientStrings.HARDWARE_NOT_FOUND})

    def test_v2_known_hardware_with_no_heads_is_empty_summary(self):
        with (
            patch(HEADS_PATCH, return_value=[]),
            patch(QUERY_PATCH) as mock_query,
            patch(
                "kernelCI_app.helpers.errorHandling.hardware_retained",
                return_value=True,
            ),
        ):
            response = self._post(self._body(), version="v2")

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertNotIn("error", response.data)
        self.assertEqual(response.data["summary"]["builds"]["status"]["PASS"], 0)
        self.assertEqual(response.data["common"]["trees"], [])
        mock_query.assert_not_called()

    def test_second_query_when_sql_differs(self):
        window = [
            ("mainline", "https://git.kernel.org", "master", None, "maestro"),
            ("next", "https://git.kernel.org", "master", None, "maestro"),
        ]
        heads = [
            ("mainline", "https://git.kernel.org", "master", "abc123", "maestro"),
            ("next", "https://git.kernel.org", "master", "def456", "maestro"),
        ]
        cases = {
            "non_head": (
                self._body(selectedCommits={"0": "deadbeef", "1": "head"}),
                heads,
            ),
            "partial_trees": (self._body(selectedCommits={"0": "head"}), heads),
            "duration": (
                self._body(filter={"filter_boot.duration_[lte]": ["100"]}),
                window,
            ),
        }
        for name, (body, second_checkouts) in cases.items():
            with self.subTest(name):
                with (
                    patch(HEADS_PATCH) as mock_heads,
                    patch(QUERY_PATCH) as mock_query,
                ):
                    mock_heads.return_value = self.heads
                    mock_query.return_value = [SUMMARY_ROW]
                    response = self._post(body)
                    self.assertEqual(response.status_code, HTTPStatus.OK)
                    self.assertEqual(mock_query.call_count, 2)
                    self.assertEqual(
                        mock_query.call_args_list[1].kwargs["checkouts"],
                        second_checkouts,
                    )
