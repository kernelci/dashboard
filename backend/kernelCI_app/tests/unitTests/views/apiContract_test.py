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
    def test_v1_missing_build_stays_200(self, _mock):
        response = self.client.get("/api/build/missing-build")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data, {"error": ClientStrings.BUILD_DETAILS_NOT_FOUND}
        )
        self.assertEqual(response["Deprecation"], "true")
        self.assertEqual(
            response["Link"],
            '</api/v2/build/missing-build>; rel="successor-version"',
        )

    @patch("kernelCI_app.views.buildDetailsView.get_build_details", return_value=[])
    def test_v2_missing_build_is_404(self, _mock):
        response = self.client.get("/api/v2/build/missing-build")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["resource"], "build")
        self.assertEqual(response.data["error"], ClientStrings.BUILD_DETAILS_NOT_FOUND)
        self.assertNotIn("Deprecation", response)

    @patch("kernelCI_app.views.buildTestsView.get_build_tests", return_value=[])
    @patch("kernelCI_app.views.buildTestsView.Builds.objects")
    def test_v2_build_without_tests_is_empty_200(self, objects, _tests):
        objects.filter.return_value.exists.return_value = True

        response = self.client.get("/api/v2/build/known-build/tests")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    @patch(
        "kernelCI_app.views.treeView.get_tree_listing_data_denormalized",
        return_value=[],
    )
    def test_v2_empty_tree_listing_is_empty_list(self, _mock):
        response = self.client.get("/api/v2/tree/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_superscript_version_stays_a_normal_404(self):
        response = self.client.get("/api/v²/build/missing-build")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response["Deprecation"], "true")

    def test_v3_path_is_not_marked_deprecated(self):
        response = self.client.get("/api/v3/build/missing-build")

        self.assertNotIn("Deprecation", response)

    def test_v3_missing_resource_is_404(self):
        from kernelCI_app.helpers.errorHandling import missing_resource

        request = type("Request", (), {"version": "v3"})()
        response = missing_resource(
            request,
            {"error": ClientStrings.BUILD_DETAILS_NOT_FOUND},
            resource="build",
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["resource"], "build")

    def test_v2_name_reverses_without_touching_v1(self):
        from django.urls import reverse

        self.assertEqual(
            reverse("treeDetailsView", kwargs={"commit_hash": "abc"}),
            "/api/tree/abc/full",
        )
        self.assertEqual(
            reverse("v2:treeDetailsView", kwargs={"commit_hash": "abc"}),
            "/api/v2/tree/abc/full",
        )

    @patch("kernelCI_app.views.buildDetailsView.get_build_details", return_value=[])
    def test_successor_link_keeps_the_query_string(self, _mock):
        response = self.client.get(
            "/api/build/missing-build?git_url=https%3A%2F%2Fexample.test&git_url=b"
        )

        self.assertEqual(
            response["Link"],
            "</api/v2/build/missing-build?git_url=https%3A%2F%2Fexample.test&git_url=b>"
            '; rel="successor-version"',
        )

    def test_successor_link_keeps_the_path_encoded(self):
        response = self.client.get("/api/%0d%0aX-Injected:%20a/")

        self.assertEqual(
            response["Link"],
            '</api/v2/%0D%0AX-Injected:%20a/>; rel="successor-version"',
        )


def _missing_hash_b(**kwargs):
    from kernelCI_app.typeModels.treeDetails import TreeNotFoundResponse

    if kwargs.get("commit_hash") == "b" * 40:
        return TreeNotFoundResponse(error="Commit not found", resource="commit")
    return None


class TestOneSidedParents(SimpleTestCase):
    """v2 404s for a missing parent that still has rows. /api/ does not look it up."""

    def setUp(self):
        self.factory = APIRequestFactory()

    def _get(self, version=None):
        request = self.factory.get(
            "/compare",
            {"hash_a": "a" * 40, "hash_b": "b" * 40, "origin": "maestro"},
        )
        if version is not None:
            request.version = version
        return request

    @patch(
        "kernelCI_app.helpers.errorHandling.get_tree_not_found",
        side_effect=_missing_hash_b,
    )
    def test_compare_checks_both_commits_before_the_diff(self, missing):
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
                    self._get("v2"), tree_name="linux", git_branch="master"
                )
                self.assertEqual(gone.status_code, 404)
                self.assertEqual(gone.data["hash"], "hash_b")
                diff.assert_not_called()

        missing.reset_mock()
        with patch(
            "kernelCI_app.views.treeCompareBuildsView.get_tree_compare_builds_diff",
            return_value=[row],
        ):
            kept = TreeCompareBuildsView().get(
                self._get(), tree_name="linux", git_branch="master"
            )
        self.assertEqual(kept.status_code, 200)
        self.assertEqual(kept.data[0]["status_a"], "PASS")
        missing.assert_not_called()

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
                request.version = "v2"
                legacy = self.factory.get("/issue/missing")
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
                    parent.reset_mock()
                    kept = view_cls().get(legacy, issue_id="missing")
                self.assertEqual(missing.status_code, 404)
                self.assertEqual(missing.data["resource"], resource)
                self.assertNotEqual(kept.status_code, 404)
                parent.assert_not_called()


class TestV2SuccessSchema(SimpleTestCase):
    def test_v2_tree_success_body_drops_the_error_variant(self):
        from copy import deepcopy

        from kernelCI_app.schema import versioned_contract

        operation = {
            "responses": {
                "200": {
                    "content": {
                        "application/json": {
                            "schema": {
                                "$ref": "#/components/schemas/TreeDetailsFullResponseOrError"
                            }
                        }
                    }
                }
            }
        }
        result = {"paths": {"/tree/{commit_hash}/full": {"get": deepcopy(operation)}}}
        legacy = {"paths": {"/tree/{commit_hash}/full": {"get": operation}}}

        class Generator:
            endpoints = ()

        Generator.api_version = "v2"
        versioned_contract(result, Generator(), None, True)
        Generator.api_version = "v1"
        versioned_contract(legacy, Generator(), None, True)

        def ref(document):
            return document["paths"]["/tree/{commit_hash}/full"]["get"]["responses"][
                "200"
            ]["content"]["application/json"]["schema"]["$ref"]

        self.assertEqual(ref(result), "#/components/schemas/TreeDetailsFullResponse")
        self.assertEqual(
            ref(legacy), "#/components/schemas/TreeDetailsFullResponseOrError"
        )
