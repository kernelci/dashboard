from http import HTTPStatus

from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.errorHandling import missing_resource
from kernelCI_app.helpers.hardwareRegistry import get_first_hardware_registry
from kernelCI_app.queries.test import get_test_details_data
from kernelCI_app.typeModels.commonOpenApiParameters import TEST_ID_PATH_PARAM
from kernelCI_app.typeModels.testDetails import (
    TestDetailsResponse,
)


class TestDetails(APIView):
    has_missing_resource = True

    @extend_schema(
        parameters=[TEST_ID_PATH_PARAM],
        responses=TestDetailsResponse,
    )
    def get(self, _request, test_id: str) -> Response:
        response = get_test_details_data(test_id=test_id)

        if not response:
            return missing_resource(
                _request,
                {"error": ClientStrings.TEST_NOT_FOUND},
                resource="test",
            )

        try:
            draft = TestDetailsResponse(**response[0])
            environment_misc = draft.environment_misc or {}
            valid_response = draft.model_copy(
                update={
                    "registry": get_first_hardware_registry(
                        [
                            environment_misc.get("platform"),
                            *(draft.environment_compatible or []),
                        ]
                    )
                }
            )
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(valid_response.model_dump())
