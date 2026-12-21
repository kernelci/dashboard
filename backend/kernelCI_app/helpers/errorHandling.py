import json
from http import HTTPStatus

from pydantic import ValidationError
from rest_framework.response import Response

from kernelCI_app.constants.localization import ClientStrings

# ValidationError and JSONDecodeError subclass ValueError; the full list documents
# which exceptions a POST body parser may raise.
POST_BODY_ERRORS = (ValidationError, json.JSONDecodeError, ValueError, TypeError)


def create_api_error_response(
    *, error_message: str, status_code: HTTPStatus = HTTPStatus.BAD_REQUEST
) -> Response:
    return Response({"error": error_message}, status=status_code.value)


def create_post_body_error_response(
    exception: Exception, *, include_exception_detail: bool = False
) -> Response:
    """Map a POST body parsing exception to the client error response."""
    if isinstance(exception, ValidationError):
        return Response(data=exception.json(), status=HTTPStatus.BAD_REQUEST)

    if isinstance(exception, json.JSONDecodeError):
        return create_api_error_response(error_message=ClientStrings.INVALID_JSON_BODY)

    data = {"error": ClientStrings.INVALID_TIMESTAMP}
    if include_exception_detail:
        data["exception"] = str(exception)
    return Response(data=data, status=HTTPStatus.BAD_REQUEST)
