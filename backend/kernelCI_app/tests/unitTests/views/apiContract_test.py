from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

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
