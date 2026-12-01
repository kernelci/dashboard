from http import HTTPStatus
from typing import Optional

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
from kernelCI_app.helpers.misc import handle_misc
from kernelCI_app.queries.issues import get_issue_builds
from kernelCI_app.typeModels.commonOpenApiParameters import ISSUE_ID_PATH_PARAM
from kernelCI_app.typeModels.issueDetails import (
    IssueBuildsResponse,
    IssueDetailsPathParameters,
    IssueDetailsQueryParameters,
)


class IssueDetailsBuilds(APIView):
    has_missing_resource = True

    @extend_schema(
        parameters=[
            ISSUE_ID_PATH_PARAM,
            IssueDetailsQueryParameters,
        ],
        responses=IssueBuildsResponse,
        methods=["GET"],
    )
    def get(self, _request, issue_id: Optional[str]) -> Response:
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
        builds_data = get_issue_builds(
            issue_id=path_params.issue_id,
            version=query_params.version,
            labs=filters.filter_issue_labs,
        )

        for build in builds_data:
            build["misc"] = handle_misc(build.get("misc"))

        if not builds_data:
            return empty_instead_of_error(
                _request,
                error_message=ClientStrings.ISSUE_BUILDS_NOT_FOUND,
                empty=[],
            )

        try:
            valid_response = IssueBuildsResponse(builds_data)
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(data=valid_response.model_dump())
