from http import HTTPStatus
from typing import Optional

from django.http import HttpRequest
from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.errorHandling import (
    empty_instead_of_error,
    missing_issue_current,
)
from kernelCI_app.helpers.filters import FilterParams
from kernelCI_app.queries.issues import get_issue_tests
from kernelCI_app.typeModels.commonOpenApiParameters import ISSUE_ID_PATH_PARAM
from kernelCI_app.typeModels.issueDetails import (
    IssueDetailsPathParameters,
    IssueDetailsQueryParameters,
    IssueTestsResponse,
)


class IssueDetailsTests(APIView):
    has_missing_resource = True

    @extend_schema(
        parameters=[
            ISSUE_ID_PATH_PARAM,
            IssueDetailsQueryParameters,
        ],
        responses=IssueTestsResponse,
        methods=["GET"],
    )
    def get(self, _request: HttpRequest, issue_id: Optional[str]) -> Response:
        try:
            path_params = IssueDetailsPathParameters(issue_id=issue_id)
            query_params = IssueDetailsQueryParameters(
                version=_request.GET.get("version")
            )
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.BAD_REQUEST)

        missing = missing_issue_current(
            _request, issue_id=path_params.issue_id, version=query_params.version
        )
        if missing is not None:
            return missing

        filters = FilterParams(_request)
        tests_data = get_issue_tests(
            issue_id=path_params.issue_id,
            version=query_params.version,
            labs=filters.filter_issue_labs,
        )

        if not tests_data or len(tests_data) == 1 and tests_data[0].get("id") is None:
            return empty_instead_of_error(
                _request,
                error_message=ClientStrings.ISSUE_TESTS_NOT_FOUND,
                empty=[],
            )

        try:
            valid_response = IssueTestsResponse(tests_data)
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(data=valid_response.model_dump())
