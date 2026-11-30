from http import HTTPStatus
from typing import Optional

from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.errorHandling import missing_resource
from kernelCI_app.helpers.issueExtras import (
    assign_issue_per_tree,
    process_issues_extra_details,
)
from kernelCI_app.helpers.regzbot import regzbot_url_for_issue
from kernelCI_app.queries.issues import (
    get_issue_details,
    get_latest_issue_version,
    issue_absence,
)
from kernelCI_app.typeModels.commonOpenApiParameters import ISSUE_ID_PATH_PARAM
from kernelCI_app.typeModels.issueDetails import (
    IssueDetailsPathParameters,
    IssueDetailsQueryParameters,
    IssueDetailsResponse,
)


class IssueDetails(APIView):
    has_missing_resource = True

    def __init__(self):
        self.processed_issue_extras = {}

    @extend_schema(
        parameters=[
            ISSUE_ID_PATH_PARAM,
            IssueDetailsQueryParameters,
        ],
        responses=IssueDetailsResponse,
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

        if query_params.version is None:
            version_row = get_latest_issue_version(issue_id=path_params.issue_id)
            if version_row is None:
                return missing_resource(
                    _request,
                    {"error": ClientStrings.ISSUE_NOT_FOUND},
                    resource="issue",
                )
            query_params.version = version_row["version"]

        issue_data = get_issue_details(
            issue_id=path_params.issue_id, version=query_params.version
        )

        if not issue_data:
            return missing_resource(
                _request,
                {"error": ClientStrings.ISSUE_NOT_FOUND},
                resource=lambda: (
                    issue_absence(path_params.issue_id, query_params.version) or "issue"
                ),
            )

        process_issues_extra_details(
            issue_key_list=[(issue_id, query_params.version)],
            processed_issues_table=self.processed_issue_extras,
        )
        assign_issue_per_tree(
            issue_key_list=[(issue_id, query_params.version)],
            processed_issues_table=self.processed_issue_extras,
        )

        try:
            valid_response = IssueDetailsResponse(
                **issue_data,
                extra=self.processed_issue_extras,
                regzbot_url=regzbot_url_for_issue(path_params.issue_id),
            )
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(data=valid_response.model_dump())
