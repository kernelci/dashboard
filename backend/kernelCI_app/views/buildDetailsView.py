from http import HTTPStatus

from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.errorHandling import missing_resource
from kernelCI_app.queries.build import get_build_details
from kernelCI_app.typeModels.buildDetails import BuildDetailsResponse
from kernelCI_app.typeModels.commonOpenApiParameters import BUILD_ID_PATH_PARAM


class BuildDetails(APIView):
    has_missing_resource = True

    @extend_schema(
        parameters=[BUILD_ID_PATH_PARAM],
        responses=BuildDetailsResponse,
    )
    def get(self, _request, build_id: str) -> Response:
        records = get_build_details(build_id)

        if not records:
            return missing_resource(
                _request,
                {"error": ClientStrings.BUILD_DETAILS_NOT_FOUND},
                resource="build",
            )

        try:
            valid_response = BuildDetailsResponse(**records[0])
        except ValidationError as e:
            return Response(
                data=e.json(),
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )

        return Response(valid_response.model_dump())
