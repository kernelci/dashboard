from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient, APIRequestFactory

from kernelCI_app.constants.localization import ClientStrings


@override_settings(
    CACHES={
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    }
)
class TestMissingResourceContract(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    @patch("kernelCI_app.views.buildDetailsView.get_build_details", return_value=[])
    def test_missing_build_is_404(self, _mock):
        response = self.client.get("/api/build/missing-build")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["resource"], "build")
        self.assertEqual(response.data["error"], ClientStrings.BUILD_DETAILS_NOT_FOUND)

    @patch("kernelCI_app.views.buildTestsView.get_build_tests", return_value=[])
    @patch("kernelCI_app.views.buildTestsView.Builds.objects")
    def test_build_without_tests_is_empty_200(self, objects, _tests):
        objects.filter.return_value.exists.return_value = True

        response = self.client.get("/api/build/known-build/tests")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    @patch(
        "kernelCI_app.views.treeView.get_tree_listing_data_denormalized",
        return_value=[],
    )
    def test_empty_tree_listing_is_empty_list(self, _mock):
        response = self.client.get("/api/tree/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])


def _missing_hash_b(**kwargs):
    from kernelCI_app.typeModels.treeDetails import TreeNotFoundResponse

    if kwargs.get("commit_hash") == "b" * 40:
        return TreeNotFoundResponse(error="Commit not found", resource="commit")
    return None


class TestOneSidedParents(SimpleTestCase):
    """A missing parent is 404 before the diff, even when the other side has rows."""

    def setUp(self):
        self.factory = APIRequestFactory()

    def _get(self):
        return self.factory.get(
            "/compare",
            {"hash_a": "a" * 40, "hash_b": "b" * 40, "origin": "maestro"},
        )

    @patch(
        "kernelCI_app.views.treeCompareView.get_commit_hash",
        side_effect=lambda **kwargs: (
            None if kwargs["commit"] == "b" * 40 else kwargs["commit"]
        ),
    )
    @patch(
        "kernelCI_app.helpers.errorHandling.get_tree_not_found",
        side_effect=_missing_hash_b,
    )
    def test_compare_checks_both_commits_before_the_diff(self, missing, _hash):
        from kernelCI_app.views.treeCompareBuildsView import TreeCompareBuildsView
        from kernelCI_app.views.treeCompareView import TreeCompareView
        from kernelCI_app.views.treeDetailsCompareView import TreeDetailsBootsCompare

        row = {
            "config_name": "defconfig",
            "architecture": "arm64",
            "compiler": "gcc",
            "status_a": "PASS",
            "status_b": None,
            "path": "boot",
            "platform": "qemu",
        }
        cases = (
            (
                TreeCompareBuildsView,
                "kernelCI_app.views.treeCompareBuildsView.get_tree_compare_builds_diff",
            ),
            (
                TreeDetailsBootsCompare,
                "kernelCI_app.views.treeDetailsCompareView.get_tree_compare_boots_tests_diff",
            ),
            (
                TreeCompareView,
                "kernelCI_app.views.treeCompareView.get_tree_compare_builds",
            ),
        )
        for view_cls, query in cases:
            with self.subTest(view_cls.__name__), patch(query) as diff:
                diff.return_value = [row]
                gone = view_cls().get(
                    self._get(), tree_name="linux", git_branch="master"
                )
                self.assertEqual(gone.status_code, 404)
                self.assertEqual(gone.data["hash"], "hash_b")
                diff.assert_not_called()

    def test_issue_rows_without_a_parent(self):
        from kernelCI_app.views.issueDetailsBuildsView import IssueDetailsBuilds
        from kernelCI_app.views.issueDetailsTestsView import IssueDetailsTests

        cases = (
            (IssueDetailsBuilds, "issue"),
            (IssueDetailsTests, "version"),
        )
        for view_cls, resource in cases:
            with self.subTest(view_cls.__name__):
                request = self.factory.get("/issue/missing")
                with (
                    patch(
                        "kernelCI_app.views.issueDetailsBuildsView.get_issue_builds",
                        return_value=[],
                    ),
                    patch(
                        "kernelCI_app.views.issueDetailsTestsView.get_issue_tests",
                        return_value=[],
                    ),
                    patch(
                        "kernelCI_app.helpers.errorHandling.issue_absence",
                        return_value=resource,
                    ) as parent,
                ):
                    missing = view_cls().get(request, issue_id="missing")
                parent.assert_called_once()
                self.assertEqual(missing.status_code, 404)
                self.assertEqual(missing.data["resource"], resource)
