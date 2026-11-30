from http import HTTPStatus

from django.http import HttpRequest
from drf_spectacular.utils import extend_schema
from pydantic import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.errorHandling import (
    create_api_error_response,
    missing_resource,
    version_at_least,
)
from kernelCI_app.queries.test import get_test_status_history
from kernelCI_app.typeModels.databases import FAIL_STATUS, PASS_STATUS
from kernelCI_app.typeModels.testDetails import (
    PossibleRegressionType,
    TestStatusHistoryRequest,
    TestStatusHistoryResponse,
)


class TestStatusHistory(APIView):
    has_missing_resource = True

    # TODO: create unit tests for this method
    def process_test_status_history(
        self, *, status_history: list[dict]
    ) -> PossibleRegressionType:
        history_task: PossibleRegressionType
        first_test_flag = True
        status_changed = False

        for test in status_history:
            test_status = test["status"]
            if first_test_flag:
                if test_status == PASS_STATUS:
                    history_task = "pass"
                    starting_status = PASS_STATUS
                    opposite_status = FAIL_STATUS
                elif test_status == FAIL_STATUS:
                    history_task = "fail"
                    starting_status = FAIL_STATUS
                    opposite_status = PASS_STATUS
                else:
                    return "unstable"
                first_test_flag = False
                continue

            is_inconclusive = test_status != PASS_STATUS and test_status != FAIL_STATUS

            if test_status == opposite_status:
                status_changed = True
                if history_task == "pass":
                    history_task = "fixed"
                elif history_task == "fail":
                    history_task = "regression"
            if (status_changed and test_status == starting_status) or is_inconclusive:
                return "unstable"

        return history_task

    @extend_schema(
        parameters=[TestStatusHistoryRequest],
        request=TestStatusHistoryRequest,
        responses=TestStatusHistoryResponse,
    )
    def get(self, request: HttpRequest) -> Response:
        try:
            params = TestStatusHistoryRequest.model_validate(request.GET.dict())
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.BAD_REQUEST)

        status_history_response = get_test_status_history(
            path=params.path,
            origin=params.origin,
            git_repository_url=params.git_repository_url,
            git_repository_branch=params.git_repository_branch,
            platform=params.platform,
            test_start_time=params.current_test_start_time,
            config_name=params.config_name,
            field_timestamp=params.field_timestamp,
            group_size=params.group_size,
        )

        if len(status_history_response) == 0:
            # An empty history means no test matched. v1 keeps that as a bad request.
            if version_at_least(request):
                return missing_resource(
                    request,
                    {"error": ClientStrings.TEST_STATUS_HISTORY_NOT_FOUND},
                    resource="test",
                )
            return create_api_error_response(
                error_message=ClientStrings.TEST_STATUS_HISTORY_NOT_FOUND
            )

        regression_type = self.process_test_status_history(
            status_history=status_history_response
        )

        try:
            valid_response = TestStatusHistoryResponse(
                status_history=status_history_response,
                regression_type=regression_type,
            )
        except ValidationError as e:
            return Response(data=e.json(), status=HTTPStatus.INTERNAL_SERVER_ERROR)

        return Response(valid_response.model_dump())
