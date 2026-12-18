import json
from http import HTTPStatus

from pydantic import ValidationError
from rest_framework.response import Response

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.helpers.errorHandling import (
    create_api_error_response,
    create_post_body_error_response,
)


class TestCreateApiErrorResponse:
    def test_create_api_error_response_with_default_status(self):
        """Test create_api_error_response with default status code."""
        error_message = "Test error message"
        result = create_api_error_response(error_message=error_message)

        assert isinstance(result, Response)
        assert result.data == {"error": error_message}
        assert result.status_code == HTTPStatus.BAD_REQUEST.value

    def test_create_api_error_response_with_custom_status(self):
        """Test create_api_error_response with custom status code."""
        error_message = "Not found error"
        result = create_api_error_response(
            error_message=error_message, status_code=HTTPStatus.NOT_FOUND
        )

        assert isinstance(result, Response)
        assert result.data == {"error": error_message}
        assert result.status_code == HTTPStatus.NOT_FOUND.value


class TestCreatePostBodyErrorResponse:
    @staticmethod
    def _validation_error() -> ValidationError:
        return ValidationError.from_exception_data(
            "TestModel", [{"type": "string_type", "loc": ("field",), "input": 123}]
        )

    def test_validation_error_returns_the_pydantic_report(self):
        error = self._validation_error()

        result = create_post_body_error_response(error)

        assert result.status_code == HTTPStatus.BAD_REQUEST.value
        assert result.data == error.json()

    def test_json_decode_error(self):
        result = create_post_body_error_response(json.JSONDecodeError("msg", "", 0))

        assert result.status_code == HTTPStatus.BAD_REQUEST.value
        assert result.data == {"error": ClientStrings.INVALID_JSON_BODY}

    def test_value_error(self):
        result = create_post_body_error_response(ValueError("bad timestamp"))

        assert result.status_code == HTTPStatus.BAD_REQUEST.value
        assert result.data == {"error": ClientStrings.INVALID_TIMESTAMP}

    def test_type_error(self):
        result = create_post_body_error_response(TypeError("bad timestamp"))

        assert result.status_code == HTTPStatus.BAD_REQUEST.value
        assert result.data == {"error": ClientStrings.INVALID_TIMESTAMP}

    def test_exception_detail_is_opt_in(self):
        result = create_post_body_error_response(
            ValueError("bad timestamp"), include_exception_detail=True
        )

        assert result.status_code == HTTPStatus.BAD_REQUEST.value
        assert result.data == {
            "error": ClientStrings.INVALID_TIMESTAMP,
            "exception": "bad timestamp",
        }
