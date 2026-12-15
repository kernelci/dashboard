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


def missing_resource(data: dict, *, resource=None) -> Response:
    body = dict(data)
    if callable(resource):
        resource = resource()
    if resource is not None:
        body.setdefault("resource", resource)
    return Response(body, status=HTTPStatus.NOT_FOUND)


def empty_or_missing(*, missing, missing_message: str, empty) -> Response:
    resource = missing() if callable(missing) else missing
    if resource:
        return missing_resource({"error": missing_message}, resource=resource)
    return Response(empty, status=HTTPStatus.OK)


def missing_tree(
    *,
    origin: str,
    tree_name: Optional[str],
    git_branch: Optional[str],
    commit_hash: Optional[str],
    git_url: Optional[str] = None,
    apply_git_url: bool = False,
    blank_is_null: bool = True,
) -> Optional[Response]:
    not_found = get_tree_not_found(
        origin=origin,
        tree_name=tree_name,
        git_branch=git_branch,
        commit_hash=commit_hash,
        git_url=git_url,
        apply_git_url=apply_git_url,
        blank_is_null=blank_is_null,
    )
    if not_found is None:
        return None
    return missing_resource(not_found.model_dump())


def missing_issue(*, issue_id: str, version) -> Optional[Response]:
    resource = issue_absence(issue_id, version)
    if not resource:
        return None
    return missing_resource({"error": ClientStrings.ISSUE_NOT_FOUND}, resource=resource)


def hardware_missing(hardware_id: str) -> Optional[Response]:
    if hardware_retained(hardware_id):
        return None
    return missing_resource(
        {"error": ClientStrings.HARDWARE_NOT_FOUND},
        resource="hardware",
    )
