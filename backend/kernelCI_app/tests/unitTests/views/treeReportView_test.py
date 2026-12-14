from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory

from kernelCI_app.views.treeReportView import TreeReport


class TestTreeReportNullHash(SimpleTestCase):
    @patch(
        "kernelCI_app.views.treeReportView.get_checkout_summary_data", return_value=[]
    )
    @patch("kernelCI_app.queries.tree.Checkouts")
    def test_null_hash_outside_the_window_is_a_missing_checkout(
        self, mock_checkouts, _summary
    ):
        rows = MagicMock()
        rows.filter.return_value = rows
        rows.exists.return_value = True
        rows.values_list.return_value.first.return_value = None
        mock_checkouts.objects.filter.return_value = rows

        request = APIRequestFactory().get(
            "/api/tree-report/",
            {
                "origin": "maestro",
                "git_branch": "for-next",
                "git_url": "https://example.org/linux.git",
            },
        )

        response = TreeReport.as_view()(request)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["resource"], "checkout")
