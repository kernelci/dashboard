from http import HTTPStatus

from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.detailsIssues import sanitize_details_issues_rows
from kernelCI_app.helpers.errorHandling import empty_or_missing
from kernelCI_app.models import Builds
from kernelCI_app.queries.issues import get_build_issues
from kernelCI_app.typeModels.commonOpenApiParameters import BUILD_ID_PATH_PARAM
from kernelCI_app.typeModels.detailsIssuesView import DetailsIssuesResponse


class BuildIssuesView(APIView):
    has_missing_resource = True

    @extend_schema(
        parameters=[BUILD_ID_PATH_PARAM],
        responses=DetailsIssuesResponse,
    )
    def get(
        self,
        _request,
        build_id: str,
    ) -> Response:
        records = get_build_issues(build_id=build_id)
        build_issues = sanitize_details_issues_rows(rows=records)

        if len(build_issues) == 0:
            return empty_or_missing(
                _request,
                missing=lambda: (
                    None if Builds.objects.filter(pk=build_id).exists() else "build"
                ),
                missing_message=ClientStrings.BUILD_DETAILS_NOT_FOUND,
                empty_message=ClientStrings.BUILD_ISSUES_NOT_FOUND,
                empty=[],
            )

        try:
            valid_build_response = DetailsIssuesResponse(build_issues)
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(valid_build_response.model_dump())
