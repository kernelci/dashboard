from http import HTTPStatus
from typing import Optional

from rest_framework.response import Response

from kernelCI_app.constants.localization import ClientStrings
from kernelCI_app.queries.hardware import hardware_retained
from kernelCI_app.queries.issues import issue_absence
from kernelCI_app.queries.tree import get_tree_not_found


def create_api_error_response(
    *, error_message: str, status_code: HTTPStatus = HTTPStatus.BAD_REQUEST
) -> Response:
    return Response({"error": error_message}, status=status_code.value)


NOT_FOUND_SINCE = 2


def version_number(version) -> Optional[int]:
    if isinstance(version, str) and version.startswith("v") and version[1:].isdecimal():
        return int(version[1:])
    return None


def version_at_least(request, minimum: int = NOT_FOUND_SINCE) -> bool:
    number = version_number(getattr(request, "version", None))
    return number is not None and number >= minimum


def missing_resource(request, data: dict, *, resource=None) -> Response:
    if version_at_least(request):
        body = dict(data)
        if callable(resource):
            resource = resource()
        if resource is not None:
            body.setdefault("resource", resource)
        return Response(body, status=HTTPStatus.NOT_FOUND)
    return Response(data, status=HTTPStatus.OK)


def empty_instead_of_error(request, *, error_message: str, empty) -> Response:
    if version_at_least(request):
        return Response(empty, status=HTTPStatus.OK)
    return Response({"error": error_message}, status=HTTPStatus.OK)


def empty_or_missing(
    request,
    *,
    missing,
    missing_message: str,
    empty_message: str,
    empty,
) -> Response:
    if version_at_least(request):
        resource = missing() if callable(missing) else missing
        if resource:
            return missing_resource(
                request, {"error": missing_message}, resource=resource
            )
    return empty_instead_of_error(request, error_message=empty_message, empty=empty)


def missing_tree(
    request,
    *,
    origin: str,
    tree_name: Optional[str],
    git_branch: Optional[str],
    commit_hash: Optional[str],
    git_url: Optional[str] = None,
) -> Optional[Response]:
    not_found = get_tree_not_found(
        origin=origin,
        tree_name=tree_name,
        git_branch=git_branch,
        commit_hash=commit_hash,
        git_url=git_url,
    )
    if not_found is None:
        return None
    return missing_resource(request, not_found.model_dump())


def missing_tree_current(request, **identity) -> Optional[Response]:
    if not version_at_least(request):
        return None
    return missing_tree(request, **identity)


def missing_issue_current(request, *, issue_id: str, version) -> Optional[Response]:
    if not version_at_least(request):
        return None
    resource = issue_absence(issue_id, version)
    if not resource:
        return None
    return missing_resource(
        request, {"error": ClientStrings.ISSUE_NOT_FOUND}, resource=resource
    )


def hardware_missing(request, hardware_id: str) -> Optional[Response]:
    if version_at_least(request) and not hardware_retained(hardware_id):
        return missing_resource(
            request,
            {"error": ClientStrings.HARDWARE_NOT_FOUND},
            resource="hardware",
        )
    return None


def hardware_absence_response(request, hardware_id: str, message: str):
    if not version_at_least(request):
        return create_api_error_response(
            error_message=message, status_code=HTTPStatus.OK
        )
    return hardware_missing(request, hardware_id)
