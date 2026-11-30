from http import HTTPStatus

from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.discordWebhook import send_discord_notification
from kernelCI_app.helpers.errorHandling import empty_or_missing
from kernelCI_app.helpers.logger import create_endpoint_notification
from kernelCI_app.models import Builds
from kernelCI_app.queries.build import get_build_tests
from kernelCI_app.typeModels.buildDetails import BuildTestsResponse
from kernelCI_app.typeModels.commonOpenApiParameters import BUILD_ID_PATH_PARAM
from kernelCI_app.typeModels.databases import FAIL_STATUS


class BuildTests(APIView):
    has_missing_resource = True

    @extend_schema(
        parameters=[BUILD_ID_PATH_PARAM],
        responses=BuildTestsResponse,
    )
    def get(self, request, build_id: str) -> Response:
        result = get_build_tests(build_id)

        if not result:
            return empty_or_missing(
                request,
                missing=lambda: (
                    None if Builds.objects.filter(pk=build_id).exists() else "build"
                ),
                missing_message=ClientStrings.BUILD_DETAILS_NOT_FOUND,
                empty_message=ClientStrings.BUILDS_TEST_NOT_FOUND,
                empty=[],
            )

        if result[0].get("build__status") == FAIL_STATUS:
            notification = create_endpoint_notification(
                message="Found tests for a failed build.",
                request=request,
            )
            send_discord_notification(content=notification)

        try:
            valid_response = BuildTestsResponse(result)
        except ValidationError as e:
            return Response(
                data=e.json(),
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )

        return Response(valid_response.model_dump())
